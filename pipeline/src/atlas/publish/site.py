"""Workspaces -> web/public/data/site/*.json. Numbers come only from DuckDB and the counts here;
no speech text is written. Speeches are cited compactly: {sitting id: "3-8,10"} is speeches 3 to
8 and 10 of that sitting; the full speech id is <sitting id>-<file prefix>-<4-digit number>, with
the file prefix in ls{N}/sittings.json."""

from __future__ import annotations

import base64
import json
import statistics
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from atlas.enrich.parties import load_status
from atlas.enrich.stage import PROVISIONAL_LOK_SABHAS
from atlas.link.cabinet import CABINET_FILE, CABINET_YEARS, Post, active, load_cabinet
from atlas.publish import story
from atlas.publish.workspace import loaded, workspace

LOK_SABHAS = range(1, 19)
TERMS = {1: (1952, 1957), 2: (1957, 1962), 3: (1962, 1967), 4: (1967, 1970), 5: (1971, 1977),
         6: (1977, 1979), 7: (1980, 1984), 8: (1984, 1989), 9: (1989, 1991), 10: (1991, 1996),
         11: (1996, 1997), 12: (1998, 1999), 13: (1999, 2004), 14: (2004, 2009),
         15: (2009, 2014), 16: (2014, 2019), 17: (2019, 2024), 18: (2024, None)}
VOCAB = 3000  # words kept per script
MIN_COUNT = 15
MP_SHARDS = 16
MP_SPEECHES = 25
LEADERS = 20
TOP_WORDS = 15
LINKED_MIN = 0.5  # below this share of speeches linked, a Lok Sabha shows as "not yet linked"


def write(path: Path, data: Any) -> None:
    """Write JSON atomically, so the site never reads half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    tmp.replace(path)


def table(path: Path) -> list[dict[str, Any]]:
    """Rows of a Parquet file; none when a stage had nothing to write (no party dates yet)."""
    if not path.exists() or not pq.read_schema(path).names:
        return []
    return pq.read_table(path).to_pylist()


def rows(sql: str, **params: Any) -> list[dict[str, Any]]:
    return duckdb.sql(sql, params=params).to_arrow_table().to_pylist()


def ranges(seqs: Iterable[int]) -> str:
    out: list[list[int]] = []
    for n in sorted(set(seqs)):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def compact(speech_ids: Iterable[str]) -> dict[str, str]:
    by: dict[str, list[int]] = defaultdict(list)
    for sid in speech_ids:
        sitting, _, seq = sid.rsplit("-", 2)
        by[sitting].append(int(seq))
    return {s: ranges(v) for s, v in sorted(by.items())}


def median(values: Iterable[float | None]) -> float | None:
    v = [x for x in values if x is not None]
    return round(statistics.median(v), 4) if v else None


def listing_dates(raw: Path, ls: int, collection: str) -> set[str]:
    path = raw / "eparlib" / f"ls{ls}" / f"items_{collection}.jsonl"
    if not path.exists():
        return set()
    return {json.loads(x)["date"] for x in path.read_text().splitlines() if x.strip()}


def coverage_row(raw: Path, interim: Path, status: Path, ls: int) -> dict[str, Any]:
    """What is processed for one Lok Sabha, against what the official listing holds."""
    total, hindi_total = (len(listing_dates(raw, ls, c)) for c in ("original", "hindi"))
    start, end = TERMS[ls]
    row: dict[str, Any] = {"lok_sabha": ls, "start": start, "end": end, "total": total,
                           "hindi_total": hindi_total, "processed": 0, "hindi_processed": 0}
    ws = workspace(interim, ls)
    if not (ws / "signature.json").exists():
        return {**row, "status": "not_loaded"}
    files = rows("SELECT collection, count(DISTINCT date)::INT AS n, sum(pages)::BIGINT AS pages, "
                 "sum(pages_scan_ocr + pages_scan_reocr)::BIGINT AS scanned, "
                 "sum(pages_scan_reocr)::BIGINT AS reread "
                 "FROM read_parquet($f) GROUP BY 1", f=str(ws / "segment_files.parquet"))
    by = {f["collection"]: f for f in files}
    o = by.get("original", {"n": 0, "pages": 0, "scanned": 0, "reread": 0})
    # Per sitting: only speeches by MPs and ministers, one edition of each sitting.
    day = rows("SELECT sitting_id, count(*)::INT AS speeches, sum(word_count)::BIGINT AS words, "
               "sum((member_key IS NOT NULL)::INT)::BIGINT AS linked, "
               "min(date) AS date FROM read_parquet($f) "
               "WHERE role IN ('member', 'minister') GROUP BY 1",
               f=str(ws / "speeches_enriched.parquet"))
    # Printed questions and answers, whether in their own section or between speeches.
    printed = rows("SELECT sum(f.usable_chars)::BIGINT AS chars, "
                   "(sum(f.chars_written_answers) + sum(coalesce(q.n, 0)))::BIGINT AS written "
                   "FROM read_parquet($f) f JOIN (SELECT file_id, sum(length(replace(text, ' ', ''))) "
                   "FILTER (role IN ('question', 'answer')) AS n FROM read_parquet($e) GROUP BY 1) q "
                   "USING (file_id)", f=str(ws / "segment_files.parquet"),
                   e=str(ws / "speeches_enriched.parquet"))[0]
    share = table(ws / "agg_gov_opp_sitting.parquet")
    speeches = sum(d["speeches"] for d in day)
    has_status = any(s.lok_sabha == ls for s in load_status(status))
    linked = round(sum(d["linked"] for d in day) / speeches, 4) if speeches else 0.0
    ready = linked >= LINKED_MIN
    scanned = o["pages"] > 0 and o["scanned"] / o["pages"] > 0.5
    return {
        **row, "status": "complete" if o["n"] >= total else "partial", "processed": o["n"],
        "hindi_processed": by.get("hindi", {"n": 0})["n"],
        "from": min((d["date"] for d in day), default=None),
        "to": max((d["date"] for d in day), default=None),
        "text": ("re-read scans" if scanned and o["reread"] else "scans" if scanned else "digital"),
        "provisional": ls in PROVISIONAL_LOK_SABHAS, "speeches": speeches,
        "words": sum(d["words"] for d in day), "linked": linked, "linked_ready": ready,
        "sides_ready": ready and has_status,
        "speeches_per_sitting": median(d["speeches"] for d in day),
        "words_per_sitting": median(d["words"] for d in day),
        "written_share": round(printed["written"] / printed["chars"], 4) if printed["chars"] else None,
        "government_share": median(s["government_share"] for s in share) if ready and has_status else None,
        "needs_review": sum(s.lok_sabha == ls and s.status == "needs_review" for s in load_status(status)),
        "sitting_ids": sorted(d["sitting_id"] for d in day),
    }


def sittings(ws: Path) -> dict[str, dict[str, str]]:
    return {r["s"]: {"date": r["d"], "url": r["u"], "file": r["f"][:8]} for r in rows(
        "SELECT sitting_id AS s, any_value(date) AS d, any_value(source_url) AS u, "
        "any_value(file_id) AS f FROM read_parquet($f) GROUP BY 1 ORDER BY 1",
        f=str(ws / "speeches_enriched.parquet"))}


def gov_opp(ws: Path) -> dict[str, Any]:
    keep = ("sitting_id", "date", "government_share", "government_words", "opposition_words",
            "government_mps", "opposition_mps")
    sit = [{**{k: r[k] for k in keep},
            "government_seqs": ranges(int(x[-4:]) for x in r["government_speech_ids"]),
            "opposition_seqs": ranges(int(x[-4:]) for x in r["opposition_speech_ids"])}
           for r in table(ws / "agg_gov_opp_sitting.parquet")]
    sig = [{k: r[k] for k in ("side", "rank", "word", "z", "count", "sitting_ids")}
           for r in table(ws / "agg_signature_words.parquet")
           if r["rank"] <= TOP_WORDS]
    party = [{k: r[k] for k in ("party", "mps", "speeches", "words", "share_of_words",
                                "words_per_mp", "sitting_ids")}
             for r in table(ws / "agg_party_share.parquet")]
    return {"sittings": sit, "signature_words": sig, "party_share": party}


LEADER_SQL = r"""
WITH obs AS (
  SELECT e.member_key, bool_or(m.title ILIKE '%the prime minister%') AS pm,
         mode(m.cabinet_name::VARCHAR) AS cabinet_name, min(e.date) AS first, max(e.date) AS last,
         mode(coalesce(m.portfolios::VARCHAR, m.title)) AS office
  FROM read_parquet($m) m JOIN read_parquet($e) e USING (speech_id)
  WHERE e.member_key IS NOT NULL GROUP BY ALL)
SELECT o.member_key AS key, o.pm, o.cabinet_name, o.first, o.last, left(coalesce(o.office, ''), 90) AS office,
       mode(regexp_replace(e.member_name, '^(Shri|Smt|Shrimati|Dr|Prof)\\.? ', '')) AS name, mode(e.party) AS party,
       list({'id': e.speech_id, 'date': e.date, 'words': e.word_count}) AS speeches
FROM obs o JOIN read_parquet($e) e ON e.member_key = o.member_key AND e.role IN ('member', 'minister')
GROUP BY ALL
"""


def in_office(row: dict[str, Any], day: str, held: dict[str, list[Post]]) -> bool:
    """Was this person a minister that day? By the TCPD appointment dates where they reach;
    otherwise between the first and last day the record gives them a minister's title."""
    if CABINET_YEARS[0] <= int(day[:4]) <= CABINET_YEARS[1] and row["cabinet_name"] in held:
        return bool(active(held[row["cabinet_name"]], day))
    return row["first"] <= day <= row["last"]


def leaders(ws: Path, raw: Path, ls: int) -> list[dict[str, Any]]:
    """Ministers by every word they spoke while in office, whatever label the record printed."""
    held: dict[str, list[Post]] = defaultdict(list)
    path = raw / "tcpd" / CABINET_FILE
    for post in load_cabinet(path, {ls}) if path.exists() else []:
        held[post.name].append(post)
    out = []
    for r in rows(LEADER_SQL, m=str(ws / "ministers_observed.parquet"), e=str(ws / "speeches_enriched.parquet")):
        mine = [s for s in r["speeches"] if in_office(r, s["date"], held)]
        out.append({**{k: r[k] for k in ("key", "name", "party", "pm", "office")},
                    "words": sum(s["words"] for s in mine), "speeches": len(mine),
                    "speeches_by_sitting": compact(s["id"] for s in mine)})
    return sorted(out, key=lambda r: -r["words"])[:LEADERS]


MP_SQL = r"""
SELECT e.member_key AS key, mode(regexp_replace(e.member_name, '^(Shri|Smt|Shrimati|Dr|Prof)\.? ', '')) AS name, mode(e.party) AS party,
       any_value(m.constituency) AS constituency, any_value(m.state) AS state,
       sum(e.word_count)::BIGINT AS words, count(*)::INT AS speeches,
       count(DISTINCT e.sitting_id)::INT AS sittings, list(e.speech_id) AS ids,
       list({'id': e.speech_id, 'title': e.debate_title, 'words': e.word_count}
            ORDER BY e.word_count DESC)[1:$n] AS longest,
       list({'year': e.date[1:4], 'words': e.word_count}) AS by_year
FROM read_parquet($e) e LEFT JOIN read_parquet($m) m
  ON e.member_key = 'LS:' || m.member_id
WHERE e.member_key IS NOT NULL AND e.role IN ('member', 'minister') GROUP BY 1
"""


def shard(key: str) -> int:
    return sum(key.encode()) % MP_SHARDS


def mp_topics(ws: Path) -> dict[str, list[dict[str, Any]]]:
    """Words each MP spoke per subject topic, largest first."""
    path, names = ws / "speech_topics.parquet", story.subject_topics(ws.parent.parent)
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if path.exists() and names:
        for r in rows("WITH m AS (SELECT e.member_key AS key, t.topic, sum(e.word_count)::BIGINT AS words, "
                      "list(e.speech_id) AS ids "
                      "FROM read_parquet($t) t JOIN read_parquet($e) e USING (speech_id) "
                      "WHERE e.member_key IS NOT NULL AND list_contains($k, t.topic) GROUP BY 1, 2) "
                      "SELECT * FROM m QUALIFY row_number() OVER (PARTITION BY key ORDER BY words DESC) <= 6 "
                      "ORDER BY words DESC", k=list(names), t=str(path),
                      e=str(ws / "speeches_enriched.parquet")):
            out[r["key"]].append({"words": names[r["topic"]][:6], **story.label(r["topic"], names), "n": r["words"],
                                  "speeches_by_sitting": compact(r["ids"])})
    return out


def mps(ws: Path, ls: int) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    """(search index rows, full profiles by shard)."""
    index, shards = [], defaultdict(dict)
    signature, topic = story.signatures(ws), mp_topics(ws)
    for r in rows(MP_SQL, e=str(ws / "speeches_enriched.parquet"),
                  m=str(ws / "members_ls.parquet"), n=MP_SPEECHES):
        years: dict[str, int] = defaultdict(int)
        for y in r["by_year"]:
            years[y["year"]] += y["words"]
        index.append({"key": r["key"], "ls": ls, "words": r["words"], "name": r["name"],
                      "party": r["party"], "seat": r["constituency"]})
        shards[shard(r["key"])][r["key"]] = {
            **{k: r[k] for k in ("key", "name", "party", "constituency", "state", "words",
                                 "speeches", "sittings")},
            "by_year": dict(sorted(years.items())), "speeches_by_sitting": compact(r["ids"]),
            "longest": r["longest"], "signature": signature.get(r["key"], []),
            "topics": topic.get(r["key"], [])}
    return index, dict(shards)


def topics(ws: Path) -> list[dict[str, Any]] | None:
    """Per topic: size and each side's share of its own words (needs `atlas topics`)."""
    path, words = ws / "speech_topics.parquet", story.subject_topics(ws.parent.parent)
    if not (path.exists() and words):
        return None
    data = rows("SELECT t.topic, count(*)::INT AS size, list(e.speech_id) AS ids, "
                "coalesce(sum(e.word_count) FILTER (e.side = 'government'), 0)::BIGINT AS g, "
                "coalesce(sum(e.word_count) FILTER (e.side = 'opposition'), 0)::BIGINT AS o "
                "FROM read_parquet($t) t JOIN read_parquet($e) e USING (speech_id) "
                "WHERE list_contains($k, t.topic) GROUP BY 1 ORDER BY size DESC",
                k=list(words), t=str(path), e=str(ws / "speeches_enriched.parquet"))
    g, o = sum(r["g"] for r in data), sum(r["o"] for r in data)
    return [{"topic": r["topic"], "size": r["size"], "words": words[r["topic"]], **story.label(r["topic"], words),
             "government_share": round(r["g"] / g, 4) if g else None,
             "opposition_share": round(r["o"] / o, 4) if o else None,
             "speeches_by_sitting": compact(r["ids"])} for r in data]


def words(interim: Path, cover: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Counts per year for the most used words of every era, and the sittings using each."""
    by_ls = {c["lok_sabha"]: c for c in cover if c["status"] != "not_loaded"}
    files = [str(workspace(interim, ls) / "words.parquet") for ls in by_ls]
    con = duckdb.connect(config={"memory_limit": "1500MB", "threads": 3})
    con.read_parquet(files).create_view("w")
    # English and Hindi words are each counted against text in their own language: until 2009 the
    # record prints Hindi speeches in English translation, afterwards as spoken.
    size = ", ".join(f"coalesce(sum({c}) FILTER ({t} regexp_matches(word, '^[ -~]+$')), 0)::BIGINT"
                     for t in ("", "NOT") for c in ("n_all", "n_gov", "n_opp"))
    years = con.execute(f"SELECT year, {size}, list(DISTINCT sitting_id[3:4]::INT) "
                        "FROM w GROUP BY 1 ORDER BY 1").fetchall()
    # Each Lok Sabha weighs the same in the choice of words, however much of it is processed.
    ranked = con.execute("""
        WITH c AS (SELECT word, sitting_id[3:4] AS ls, sum(n_all) AS n FROM w GROUP BY ALL),
             t AS (SELECT ls, sum(n) AS n FROM c GROUP BY 1)
        SELECT word, sum(c.n / t.n) AS r FROM c JOIN t USING (ls)
        GROUP BY word HAVING sum(c.n) >= $m ORDER BY r DESC, word""", {"m": MIN_COUNT}).fetchall()
    eng = [w for w, _ in ranked if w.isascii()][:VOCAB]
    vocab = eng + [w for w, _ in ranked if not w.isascii()][:VOCAB]
    con.register("v", pa.table({"word": vocab}))
    sid = [s for (s,) in con.execute("SELECT DISTINCT sitting_id FROM w ORDER BY sitting_id[6:]").fetchall()]
    pos, col = {s: i for i, s in enumerate(sid)}, {y[0]: i for i, y in enumerate(years)}
    n = {w: [[0, 0, 0] for _ in years] for w in vocab}
    for w, y, *c in con.execute("SELECT word, year, sum(n_all)::INT, sum(n_gov)::INT, sum(n_opp)::INT "
                                "FROM w JOIN v USING (word) GROUP BY ALL").fetchall():
        n[w][col[y]] = c
    bits = {w: bytearray((len(sid) + 7) // 8) for w in vocab}
    cur = con.execute("SELECT word, sitting_id FROM w JOIN v USING (word)")
    while chunk := cur.fetchmany(50_000):
        for w, s in chunk:
            bits[w][pos[s] >> 3] |= 1 << (pos[s] & 7)
    con.close()
    head = {"years": [{"year": int(y), "english": en, "hindi": hi, "lok_sabhas": sorted(ls),
                       "provisional": any(i in PROVISIONAL_LOK_SABHAS for i in ls),
                       "partial": any(by_ls[i]["status"] == "partial" for i in ls)}
                      for y, en, hi, ls in ((r[0], r[1:4], r[4:7], r[7]) for r in years)],
            "words": [{"w": w, "n": n[w]} for w in vocab]}
    return head, {"sitting_ids": sid, "bits": {w: base64.b64encode(b).decode() for w, b in bits.items()}}


def publish_ls(interim: Path, out: Path, ls: int) -> None:
    ws, d = workspace(interim, ls), out / f"ls{ls}"
    write(d / "sittings.json", sittings(ws))
    write(d / "gov_opp.json", gov_opp(ws))
    write(d / "leaders.json", leaders(ws, interim.parent / "raw", ls))
    write(d / "topics.json", topics(ws))
    index, shards = mps(ws, ls)
    for k in range(MP_SHARDS):
        write(d / f"mp-{k}.json", shards.get(k, {}))
    write(ws / "mp_index.json", index)


def publish_shared(raw: Path, interim: Path, status: Path, out: Path) -> None:
    """Files that span Lok Sabhas: coverage, MP search and words."""
    cover = [coverage_row(raw, interim, status, ls) for ls in LOK_SABHAS]
    ready = [c["lok_sabha"] for c in cover if c["status"] != "not_loaded"]
    index = [m for ls in ready for m in json.loads((workspace(interim, ls) / "mp_index.json").read_text())]
    write(out / "mps.json", {"shards": MP_SHARDS, "mps": index})
    topic_names = story.subject_topics(interim)
    data = story.topic_words(interim, ready, topic_names)
    flow = story.river(data, topic_names)
    drawn = {t["topic"] for t in flow["topics"]} if flow else set()
    write(out / "story.json", {"years": story.trends(interim, ready), "river": flow,
                               "chapters": story.chapters(interim, ready, data, topic_names, drawn)})
    head, where = words(interim, cover)
    write(out / "words.json", head)
    write(out / "word_sittings.json", where)
    write(out / "coverage.json", {"updated": datetime.now(UTC).isoformat(timespec="seconds"),
                                  "lok_sabhas": cover})


def stale(interim: Path, out: Path, ls: int) -> bool:
    """True when a Lok Sabha's speeches or topics are newer than its published files."""
    ws, page = workspace(interim, ls), out / f"ls{ls}" / f"mp-{MP_SHARDS - 1}.json"
    if not (ws / "signature.json").exists():
        return False
    newest = max(p.stat().st_mtime for p in (ws / "signature.json", ws / "speech_topics.parquet")
                 if p.exists())
    return not page.exists() or newest > page.stat().st_mtime


__all__ = ["loaded", "publish_ls", "publish_shared", "stale"]
