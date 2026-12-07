"""Write the pilot's static JSON for the site: web/public/data/pilot/*.json.

Numbers come only from the aggregate Parquet files and DuckDB queries here. No speech text
is written: speeches are listed by date, debate title and word count with a link to the
official item page. Every datum carries the sitting or speech ids it was built from.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import duckdb
import pyarrow.parquet as pq

from atlas.aggregate import pages

NOTE = ("Pilot sample: 55 sittings of the 3rd Lok Sabha (1962-66) and 73 of the 16th "
        "(2014-19). 3rd Lok Sabha text is provisional OCR. 16th Lok Sabha Hindi set in a "
        "legacy font is not yet included.")

SPEECH_LIST = 40  # longest speeches shown per MP; all ids still ship in speech_ids

TOPIC_SIDE_SQL = """
SELECT t.topic, e.side, sum(e.word_count)::BIGINT AS words,
       list(e.speech_id ORDER BY e.speech_id) AS speech_ids
FROM read_parquet($topics) t JOIN read_parquet($enriched) e USING (speech_id)
WHERE e.side IN ('government', 'opposition') AND t.topic >= 0
GROUP BY ALL
"""
SPEECH_SQL = """
SELECT e.speech_id, e.sitting_id, e.date, e.debate_title, e.word_count, e.source_url,
       e.member_key, e.lok_sabha, t.topic
FROM read_parquet($enriched) e LEFT JOIN read_parquet($topics) t USING (speech_id)
WHERE e.member_key IN (SELECT unnest($keys))
ORDER BY e.date, e.speech_id
"""


def rows(path: Path) -> list[dict[str, Any]]:
    return pq.read_table(path).to_pylist()


def sittings(interim: Path) -> dict[str, dict[str, Any]]:
    out = duckdb.sql("SELECT sitting_id, any_value(date) AS date, any_value(source_url) AS url, "
                     "any_value(lok_sabha) AS lok_sabha FROM read_parquet($f) GROUP BY 1",
                     params={"f": str(interim / "speeches_enriched.parquet")}).fetchall()
    return {s: {"date": d, "url": u, "lok_sabha": ls} for s, d, u, ls in out}


def topic_gap(interim: Path) -> list[dict[str, Any]]:
    """Per LS16 topic: share of each side's own words, and the gap in points."""
    data = duckdb.sql(TOPIC_SIDE_SQL, params={
        "topics": str(interim / "speech_topics.parquet"),
        "enriched": str(interim / "speeches_enriched.parquet")}).fetchall()
    words = {r["topic"]: r["top_words"] for r in rows(interim / "topics.parquet")}
    total: dict[str, int] = defaultdict(int)
    cell: dict[int, dict[str, Any]] = defaultdict(dict)
    for topic, side, w, ids in data:
        total[side] += w
        cell[topic][side] = (w, ids)
    out = []
    for topic, sides in cell.items():
        g, gids = sides.get("government", (0, []))
        o, oids = sides.get("opposition", (0, []))
        gs, os_ = g / total["government"], o / total["opposition"]
        out.append({"topic": topic, "words": words.get(topic, [])[:5],
                    "government_share": round(gs, 4), "opposition_share": round(os_, 4),
                    "gap_points": round((os_ - gs) * 100, 2),
                    "government_speech_ids": gids, "opposition_speech_ids": oids})
    return sorted(out, key=lambda r: r["gap_points"])


def gov_opp(interim: Path) -> dict[str, Any]:
    by_ls: dict[int, dict[str, Any]] = {}
    for ls in (3, 16):
        sit = [r for r in rows(interim / "agg_gov_opp_sitting.parquet") if r["lok_sabha"] == ls]
        sig = [r for r in rows(interim / "agg_signature_words.parquet") if r["lok_sabha"] == ls]
        share = [r for r in rows(interim / "agg_party_share.parquet") if r["lok_sabha"] == ls]
        by_ls[ls] = {
            "provisional": ls == 3,
            "sittings": [{k: r[k] for k in (
                "sitting_id", "date", "government_share", "government_words",
                "opposition_words", "government_mps", "opposition_mps",
                "government_words_per_mp", "opposition_words_per_mp",
                "government_speech_ids", "opposition_speech_ids")} for r in sit],
            "signature_words": [{k: r[k] for k in ("side", "rank", "word", "z", "count",
                                                    "sitting_ids")} for r in sig],
            "party_share": [{k: r[k] for k in ("party", "mps", "speeches", "words",
                                                "share_of_words", "words_per_mp",
                                                "sitting_ids")} for r in share],
            "topic_gap": topic_gap(interim) if ls == 16 else [],
        }
    return {"note": NOTE, "lok_sabhas": by_ls, "sittings": sittings(interim)}


def mps(interim: Path) -> dict[str, Any]:
    top = rows(interim / "agg_top_mps.parquet")
    members = {(r["member_id"], r["lok_sabha"]): r for r in rows(interim / "members_ls.parquet")}
    topic_words = {r["topic"]: r["top_words"][:3] for r in rows(interim / "topics.parquet")}
    speeches = duckdb.sql(SPEECH_SQL, params={
        "enriched": str(interim / "speeches_enriched.parquet"),
        "topics": str(interim / "speech_topics.parquet"),
        "keys": [m["member_key"] for m in top]}).fetchall()
    by_key: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for sid, sit, date, title, wc, url, key, ls, topic in speeches:
        by_key[(key, ls)].append({"speech_id": sid, "sitting_id": sit, "date": date,
                                  "title": title, "words": wc, "url": url,
                                  "topic": topic if topic is not None and topic >= 0 else None})
    out = []
    for m in sorted(top, key=lambda r: (r["lok_sabha"], -r["words"])):
        ls, key = m["lok_sabha"], m["member_key"]
        seat = members.get((int(key[3:]), ls), {}) if key.startswith("LS:") else {}
        own = by_key[(key, ls)]
        topics: dict[int, int] = defaultdict(int)
        for s in own:
            if s["topic"] is not None:
                topics[s["topic"]] += s["words"]
        out.append({
            "key": key, "lok_sabha": ls, "name": m["name"], "party": m["party"],
            "constituency": seat.get("constituency"), "state": seat.get("state"),
            "words": m["words"], "speeches": m["speeches"], "sittings": len(m["sitting_ids"]),
            "provisional": m["provisional"],
            "speech_ids": [s["speech_id"] for s in own],  # every speech the totals count
            "speech_list": sorted(own, key=lambda s: -s["words"])[:SPEECH_LIST],
            "topics": [{"topic": t, "words": w, "label_words": topic_words.get(t, [])}
                       for t, w in sorted(topics.items(), key=lambda x: -x[1])[:6]],
        })
    return {"note": NOTE, "mps": out}


def run_export(interim: Path, out_dir: Path) -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    sizes = {}
    gov = gov_opp(interim)
    topics = pages.topics_page(interim, topic_gap(interim))
    leaders = pages.leaders_page(interim)
    home = pages.home_page(gov, topics, leaders)
    files = {"gov_opp": gov, "mps": mps(interim), "topics": topics,
             "words": pages.words_page(interim), "leaders": leaders, "home": home,
             "sittings": {"sittings": sittings(interim)}}
    for name, data in files.items():
        data = {"note": NOTE, **data}
        path = out_dir / f"{name}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        sizes[name] = path.stat().st_size
    return sizes
