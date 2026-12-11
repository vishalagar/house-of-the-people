"""Stage: aggregate. DuckDB over speeches_enriched.parquet -> data/interim/agg_*.parquet.

Every row carries the sitting ids (and speech ids where the list is short enough to ship)
it was built from. Party metrics are normalised per MP: MPs counted per party from the TCPD
seat data of that Lok Sabha.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from atlas.aggregate.logodds import counts, log_odds
from atlas.enrich.parties import canonical, load_status, side_on
from atlas.enrich.stage import PROVISIONAL_LOK_SABHAS

TOP_WORDS = 25
# Papers laid on the Table and cut motions are procedure, not debate: left out of word counts.
PROCEDURAL = r"beg to lay on the table|placed in library|be reduced by rs"
TOP_MPS = 25

PARTY_SQL = """
SELECT lok_sabha, party, count(*) AS speeches, sum(word_count)::BIGINT AS words,
       list(DISTINCT sitting_id ORDER BY sitting_id) AS sitting_ids,
       bool_or(provisional) AS provisional
FROM read_parquet($f) WHERE role IN ('member', 'minister') GROUP BY ALL
"""
SITTING_SQL = """
SELECT lok_sabha, sitting_id, date, side, count(*) AS speeches, sum(word_count)::BIGINT AS words,
       list(speech_id ORDER BY speech_id) AS speech_ids, bool_or(provisional) AS provisional
FROM read_parquet($f) WHERE side IN ('government', 'opposition') GROUP BY ALL
"""
MP_SQL = """
SELECT lok_sabha, member_key, any_value(member_name) AS name, mode(party) AS party,
       count(*) AS speeches, sum(word_count)::BIGINT AS words,
       list(speech_id ORDER BY speech_id) AS speech_ids,
       list(DISTINCT sitting_id ORDER BY sitting_id) AS sitting_ids,
       bool_or(provisional) AS provisional
FROM read_parquet($f) WHERE member_key IS NOT NULL AND role IN ('member', 'minister')
GROUP BY lok_sabha, member_key
QUALIFY row_number() OVER (PARTITION BY lok_sabha ORDER BY sum(word_count) DESC) <= $n
"""


def seats(members: Path) -> dict[tuple[int, str], int]:
    """MPs per (Lok Sabha, party) from TCPD-matched seats."""
    rows = duckdb.execute(
        "SELECT lok_sabha, party FROM read_parquet($m) WHERE source IN ('tcpd', 'sansad_roster')",
        {"m": str(members)}).fetchall()
    return Counter((ls, canonical(p)) for ls, p in rows)


def party_share(f: Path, members: Path) -> list[dict[str, Any]]:
    mps = seats(members)
    rows = duckdb.sql(PARTY_SQL, params={"f": str(f)}).to_arrow_table().to_pylist()
    totals = Counter()
    for r in rows:
        totals[r["lok_sabha"]] += r["words"]
    out = []
    for r in rows:
        n = mps.get((r["lok_sabha"], r["party"]), 0)
        out.append({**r, "mps": n, "share_of_words": round(r["words"] / totals[r["lok_sabha"]], 4),
                    "words_per_mp": round(r["words"] / n, 1) if n else None})
    return sorted(out, key=lambda x: (x["lok_sabha"], -x["words"]))


def side_mps(members: Path, status_path: Path, ls: int, day: str) -> Counter[str]:
    status = load_status(status_path)
    parties = [p for (lsx, p), n in seats(members).items() for _ in range(n) if lsx == ls]
    return Counter(side_on(status, ls, p, day)[0] for p in parties)


def gov_opp_by_sitting(f: Path, members: Path, status_path: Path) -> list[dict[str, Any]]:
    rows = duckdb.sql(SITTING_SQL, params={"f": str(f)}).to_arrow_table().to_pylist()
    by_sitting: dict[str, dict[str, Any]] = {}
    for r in rows:
        s = by_sitting.setdefault(r["sitting_id"], {
            "lok_sabha": r["lok_sabha"], "sitting_id": r["sitting_id"], "date": r["date"],
            "provisional": r["provisional"]})
        s[f"{r['side']}_words"] = r["words"]
        s[f"{r['side']}_speeches"] = r["speeches"]
        s[f"{r['side']}_speech_ids"] = r["speech_ids"]
    out = []
    for s in by_sitting.values():
        mps = side_mps(members, status_path, s["lok_sabha"], s["date"])
        g, o = s.get("government_words", 0), s.get("opposition_words", 0)
        out.append({
            **{k: s.get(k) for k in ("lok_sabha", "sitting_id", "date", "provisional")},
            "government_words": g, "opposition_words": o,
            "government_mps": mps["government"], "opposition_mps": mps["opposition"],
            "government_share": round(g / (g + o), 4) if g + o else None,
            "government_words_per_mp": round(g / mps["government"], 1) if mps["government"] else None,
            "opposition_words_per_mp": round(o / mps["opposition"], 1) if mps["opposition"] else None,
            "government_speech_ids": s.get("government_speech_ids") or [],
            "opposition_speech_ids": s.get("opposition_speech_ids") or [],
        })
    return sorted(out, key=lambda x: (x["lok_sabha"], x["date"]))


def signature_words(f: Path) -> list[dict[str, Any]]:
    """Top words per side per Lok Sabha (English speeches only), with sitting ids."""
    rows = duckdb.execute(
        "SELECT lok_sabha, side, sitting_id, lower(text), provisional FROM read_parquet($f) "
        "WHERE side IN ('government', 'opposition') AND language = 'en' "
        "AND NOT regexp_matches(text, $procedural, 'i')",
        {"f": str(f), "procedural": PROCEDURAL}).fetchall()
    out = []
    for ls in sorted({r[0] for r in rows}):
        gov = counts(r[3] for r in rows if r[0] == ls and r[1] == "government")
        opp = counts(r[3] for r in rows if r[0] == ls and r[1] == "opposition")
        z = log_odds(gov, opp, gov + opp)
        for side, sign, c in (("government", 1, gov), ("opposition", -1, opp)):
            best = sorted(z, key=lambda w: sign * z[w], reverse=True)[:TOP_WORDS]
            for rank, w in enumerate(best, 1):
                sittings = sorted({r[2] for r in rows if r[0] == ls and r[1] == side
                                   and w in r[3]})
                out.append({"lok_sabha": ls, "side": side, "rank": rank, "word": w,
                            "z": round(sign * z[w], 2), "count": c[w],
                            "sitting_ids": sittings, "provisional": ls in PROVISIONAL_LOK_SABHAS})
    return out


def top_mps(f: Path) -> list[dict[str, Any]]:
    return duckdb.sql(MP_SQL, params={"f": str(f), "n": TOP_MPS}).to_arrow_table().to_pylist()


def run_aggregate(interim: Path, status_path: Path) -> dict[str, int]:
    f, members = interim / "speeches_enriched.parquet", interim / "members_ls.parquet"
    tables = {
        "agg_party_share": party_share(f, members),
        "agg_gov_opp_sitting": gov_opp_by_sitting(f, members, status_path),
        "agg_signature_words": signature_words(f),
        "agg_top_mps": top_mps(f),
    }
    for name, rows in tables.items():
        pq.write_table(pa.Table.from_pylist(rows), interim / f"{name}.parquet")
    return {k: len(v) for k, v in tables.items()}
