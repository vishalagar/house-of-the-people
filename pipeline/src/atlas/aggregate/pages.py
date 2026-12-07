"""Static JSON for the Topics, Words, Leaders and Home pages of the pilot site.

Numbers come only from the interim Parquet files through DuckDB and the counts here. No speech
text is written. Every datum carries the sitting or speech ids it was built from.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import duckdb
import pyarrow.parquet as pq

from atlas.aggregate.logodds import tokens

SIDES = ("government", "opposition")
VOCAB = 3000  # words kept per script for the word-curve explorer
MIN_COUNT = 15
LEADERS = 15  # per Lok Sabha
DEVANAGARI = re.compile(r"[ऀ-ॣ०-ॿ]{2,}")
HINDI_STOP = frozenset("""
के का की को में है हैं से और पर भी यह वह इस उस एक कि जो तो था थी थे ने हो कर लिए नहीं
ही या गया गई किया करने करते रहे रहा होता होती होगा अपने अपनी साथ बात बहुत आप हम मैं जी
श्री माननीय सदस्य मंत्री अध्यक्ष महोदय महोदया सभापति सरकार सदन
""".split())  # noqa: SIM905


def _rows(path: Path) -> list[dict[str, Any]]:
    return pq.read_table(path).to_pylist()


def word_tokens(text: str) -> list[str]:
    """English tokens (shared stop list) plus Devanagari words outside a short stop list."""
    return tokens(text) + [w for w in DEVANAGARI.findall(text) if w not in HINDI_STOP]


def topics_page(interim: Path, gap: list[dict[str, Any]]) -> dict[str, Any]:
    """LS16 topics: size, top words, each side's share of its own words, and the sittings."""
    by_topic = {g["topic"]: g for g in gap}
    out = []
    for t in _rows(interim / "topics.parquet"):
        if t["topic"] < 0 or t["lok_sabha"] != 16:
            continue
        g = by_topic.get(t["topic"], {})
        out.append({
            "topic": t["topic"], "size": t["size"], "words": t["top_words"][:10],
            "government_share": g.get("government_share"),
            "opposition_share": g.get("opposition_share"), "gap_points": g.get("gap_points"),
            "speech_ids": t["speech_ids"], "sitting_ids": sorted(set(t["sitting_ids"])),
        })
    return {"lok_sabha": 16, "topics": sorted(out, key=lambda r: -r["size"])}


def words_page(interim: Path) -> dict[str, Any]:
    """Per word, per year and side: counts, with the sittings that used the word."""
    speeches = duckdb.sql(
        "SELECT sitting_id, substr(date, 1, 4) AS year, side, text, lok_sabha "
        "FROM read_parquet($f) WHERE side IN ('government', 'opposition')",
        params={"f": str(interim / "speeches_enriched.parquet")}).fetchall()
    sitting_index: dict[str, int] = {}
    counts: dict[str, Counter[tuple[str, int]]] = defaultdict(Counter)
    where: dict[str, set[int]] = defaultdict(set)
    totals: Counter[tuple[str, int]] = Counter()
    years: dict[str, int] = {}
    for sid, year, side, text, ls in speeches:
        idx = sitting_index.setdefault(sid, len(sitting_index))
        years[year] = ls
        s = SIDES.index(side)
        toks = word_tokens(text or "")
        totals[(year, s)] += len(toks)
        for w in toks:
            counts[w][(year, s)] += 1
            where[w].add(idx)
    total = {w: sum(c.values()) for w, c in counts.items()}
    keep = [w for w in sorted(total, key=lambda w: -total[w]) if total[w] >= MIN_COUNT]
    eng = [w for w in keep if w.isascii()][:VOCAB]
    hin = [w for w in keep if not w.isascii()][:VOCAB]
    ys = sorted(years)
    return {
        "years": [{"year": y, "lok_sabha": years[y], "provisional": years[y] == 3,
                   "tokens": [totals[(y, 0)], totals[(y, 1)]]} for y in ys],
        "sitting_ids": list(sitting_index),
        "words": [{"w": w, "n": [[counts[w][(y, 0)], counts[w][(y, 1)]] for y in ys],
                   "s": sorted(where[w])} for w in eng + hin],
    }


LEADER_SQL = """
WITH obs AS (
  SELECT e.member_key, m.lok_sabha,
         bool_or(m.title ILIKE '%prime minister%') AS pm,
         mode(coalesce(m.portfolios, m.title)) AS office
  FROM read_parquet($m) m JOIN read_parquet($e) e USING (speech_id)
  WHERE e.member_key IS NOT NULL GROUP BY ALL)
SELECT o.lok_sabha, o.member_key, any_value(e.member_name) AS name, any_value(e.party) AS party,
       o.pm, o.office, sum(e.word_count)::BIGINT AS words, count(*) AS speeches,
       sum(CASE WHEN e.role = 'minister' THEN e.word_count ELSE 0 END)::BIGINT AS minister_words,
       list(e.speech_id ORDER BY e.speech_id) AS speech_ids,
       list(DISTINCT e.sitting_id ORDER BY e.sitting_id) AS sitting_ids
FROM obs o JOIN read_parquet($e) e ON e.member_key = o.member_key AND e.lok_sabha = o.lok_sabha
GROUP BY o.lok_sabha, o.member_key, o.pm, o.office
"""


def leaders_page(interim: Path) -> dict[str, Any]:
    """People seen speaking as ministers in the sample, by all words they spoke there."""
    data = duckdb.sql(LEADER_SQL, params={
        "m": str(interim / "ministers_observed.parquet"),
        "e": str(interim / "speeches_enriched.parquet")}).fetchall()
    cols = ("lok_sabha", "key", "name", "party", "pm", "office", "words", "speeches",
            "minister_words", "speech_ids", "sitting_ids")
    rows = [dict(zip(cols, r, strict=True)) for r in data]
    out: dict[str, list[dict[str, Any]]] = {}
    for ls in sorted({r["lok_sabha"] for r in rows}):
        mine = sorted((r for r in rows if r["lok_sabha"] == ls), key=lambda r: -r["words"])
        out[str(ls)] = [{**r, "office": (r["office"] or "")[:90]} for r in mine[:LEADERS]]
    return {"lok_sabhas": out}


def home_page(gov: dict[str, Any], topics: dict[str, Any], leaders: dict[str, Any]) -> dict[str, Any]:
    """Measured findings for the home page; the site writes the sentences around these numbers."""
    findings = []
    shares = {}
    for ls, block in gov["lok_sabhas"].items():
        vals = sorted(s["government_share"] for s in block["sittings"] if s["government_share"] is not None)
        if vals:
            shares[str(ls)] = (vals[len(vals) // 2], [s["sitting_id"] for s in block["sittings"]])
    if "3" in shares and "16" in shares:
        findings.append({"kind": "gov_share", "href": "/gov-opposition",
                         "values": {"ls3": shares["3"][0], "ls16": shares["16"][0]},
                         "sitting_ids": shares["3"][1] + shares["16"][1]})
    gaps = [t for t in topics["topics"] if t["gap_points"] is not None]
    if gaps:
        top = max(gaps, key=lambda t: abs(t["gap_points"]))
        findings.append({"kind": "topic_gap", "href": "/topics", "values": {
            "words": top["words"][:3], "gap_points": top["gap_points"]},
            "speech_ids": top["speech_ids"]})
    for ls in ("3", "16"):
        lead = leaders["lok_sabhas"].get(ls, [])
        if lead:
            findings.append({"kind": "leader", "href": "/leaders", "values": {
                "lok_sabha": int(ls), "name": lead[0]["name"], "words": lead[0]["words"],
                "pm": lead[0]["pm"]}, "speech_ids": lead[0]["speech_ids"]})
    return {"findings": findings}
