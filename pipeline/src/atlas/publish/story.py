"""Data for the home page story: yearly trends, the topic river, and one chapter per Lok Sabha with
a measured finding and one short quote. Everything is picked by rule from the workspaces."""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pyarrow.parquet as pq

from atlas.aggregate.logodds import STOP, word_tokens
from atlas.publish.workspace import workspace

RIVER = 12  # topics drawn; the rest are left out, not merged into an "other"
QUOTE_WORDS = (14, 45)  # under the 50-word limit for quotes
SIGNATURE = 8
MIN_SIGNATURE_WORDS = 3000  # words an MP must have spoken to get signature words
PRIOR = 10_000.0
# Words of motions, amendments and bills. A topic named mostly by these, or by misread scraps, is
# the paper the House works on, not what it talks about.
FORMULA = frozenset("""
substitute omit insert line lines thereto therewith incidental connected therefor reasons elect
pursuance manner suspend relevant regarding leave proceed allow mandate serve let background speak
amendment amendments application relates scope alongwith alias jungle raj xix gauge kannada sushri
irs thirs ars wars therse bex bei abe bvx sci bec sahara captain taken chaitra ordinance committee
act introduction rajya gazette notification demands supplementary batch
""".split())  # noqa: SIM905
_SENTENCE = re.compile(r"(?<=[.?!])\s+(?=[A-Z])")


NAMES = Path(__file__).resolve().parents[4] / "data" / "topics" / "topic_names.csv"


def topic_names(words: dict[int, list[str]], path: Path = NAMES) -> dict[int, dict[str, Any]]:
    """{topic: {"name", "ai"}} from topic_names.csv, kept only where the topic's first three top
    words still match (a refit renumbers topics)."""
    if not path.exists():
        return {}
    out = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            t = int(r["topic"])
            if t in words and r["top_words"].split()[:3] == words[t][:3] and r["ai_name"].strip():
                out[t] = {"name": r["ai_name"].strip(), "ai": r["reviewed"].strip().lower() != "yes"}
    return out


def label(topic: int, words: dict[int, list[str]]) -> dict[str, Any]:
    """Name fields shipped with every topic datum: AI name (if any) and the top words."""
    named = topic_names(words).get(topic)
    return {"name": named["name"] if named else None, "ai_named": bool(named and named["ai"])}


def subject_topics(interim: Path) -> dict[int, list[str]]:
    """Topics about a subject: {topic: top words}; those named by formula words are dropped."""
    path = interim / "topic_model" / "topics.json"
    if not path.exists():
        return {}
    return {t["topic"]: t["words"] for t in json.loads(path.read_text())
            if sum(w in FORMULA for w in t["words"][:6]) < 3}


def _files(interim: Path, lok_sabhas: list[int], name: str) -> list[str]:
    paths = (workspace(interim, ls) / name for ls in lok_sabhas)
    return [str(p) for p in paths if p.exists()]


def trends(interim: Path, lok_sabhas: list[int]) -> list[dict[str, Any]]:
    """Per calendar year: medians over its sittings, with the sittings."""
    shares = [f for f in _files(interim, lok_sabhas, "agg_gov_opp_sitting.parquet")
              if pq.read_schema(f).names]
    return duckdb.sql("""
        WITH d AS (SELECT sitting_id, date[1:4]::INT AS year, count(*) AS speeches,
                          sum(word_count) AS words
                   FROM read_parquet($e) WHERE role IN ('member', 'minister') GROUP BY ALL),
             g AS (SELECT sitting_id, government_share FROM read_parquet($g)
                   UNION ALL SELECT NULL, NULL)
        SELECT year, median(speeches)::DOUBLE AS speeches, median(words)::DOUBLE AS words,
               round(median(government_share), 4)::DOUBLE AS government_share,
               list(sitting_id ORDER BY sitting_id) AS sitting_ids
        FROM d LEFT JOIN g USING (sitting_id) GROUP BY 1 ORDER BY 1""", params={
            "e": _files(interim, lok_sabhas, "speeches_enriched.parquet"),
            "g": shares}).to_arrow_table().to_pylist()


def topic_words(interim: Path, lok_sabhas: list[int], topics: dict[int, list[str]]) -> list[tuple]:
    """(lok_sabha, year, topic, words, sitting ids) for subject topics."""
    files = _files(interim, lok_sabhas, "speech_topics.parquet")
    if not files or not topics:
        return []
    return duckdb.sql("""
        SELECT e.lok_sabha, e.date[1:4]::INT, t.topic, sum(e.word_count)::BIGINT,
               list(DISTINCT e.sitting_id ORDER BY e.sitting_id)
        FROM read_parquet($t) t JOIN read_parquet($e) e USING (speech_id)
        WHERE list_contains($k, t.topic) GROUP BY ALL ORDER BY ALL""", params={
            "t": files, "e": _files(interim, lok_sabhas, "speeches_enriched.parquet"),
            "k": list(topics)}).fetchall()


def river(data: list[tuple], topics: dict[int, list[str]]) -> dict[str, Any] | None:
    """Share of each year's words on a subject topic, for the topics largest in their best year."""
    if not data:
        return None
    total: dict[int, int] = defaultdict(int)
    cell: dict[tuple[int, int], list[Any]] = {}
    for _, year, topic, n, ids in data:
        total[year] += n
        c = cell.setdefault((topic, year), [0, []])
        c[0] += n
        c[1] += ids
    years = sorted(total)
    mean = {t: sum(cell.get((t, y), [0])[0] / total[y] for y in years) / len(years) for t in topics}
    keep = sorted(mean, key=lambda t: -mean[t])[:RIVER]
    return {"years": years, "topics": [{
        "topic": t, "words": topics[t][:6], **label(t, topics),
        "share": [round(cell.get((t, y), [0])[0] / total[y], 4) for y in years],
        "sitting_ids": [cell.get((t, y), [0, []])[1] for y in years]} for t in keep]}


def spelling(interim: Path, lok_sabhas: list[int]) -> set[str]:
    """Words common in the digital-era record: a quote from a scan may use only these."""
    rows = duckdb.sql("SELECT word FROM read_parquet($f) GROUP BY 1 HAVING sum(n_all) >= 20", params={
        "f": _files(interim, [ls for ls in lok_sabhas if ls >= 15] or lok_sabhas, "words.parquet")}).fetchall()
    return {w for (w,) in rows} | STOP


def best_sentence(text: str, about: list[str], known: set[str]) -> tuple[int, str] | None:
    """The sentence using most of a topic's words, if it is short, whole and free of misreads."""
    best = None
    for s in _SENTENCE.split(" ".join(text.split())):
        words = re.findall(r"[a-z]+", s.lower())
        if not QUOTE_WORDS[0] <= len(s.split()) <= QUOTE_WORDS[1] or not re.fullmatch(
                r"[A-Z][A-Za-z ,;'’\-]+[.?!]", s):
            continue
        if any(len(w) > 2 and w not in known for w in words):
            continue
        score = len({w for w in about if w in words})
        if best is None or score > best[0]:
            best = (score, s)
    return best


def quote(interim: Path, ls: int, topic: int, about: list[str], known: set[str]) -> dict[str, Any] | None:
    ws = workspace(interim, ls)
    rows = duckdb.sql("""
        SELECT e.speech_id, e.sitting_id, e.date, e.member_name, e.text, e.source_url
        FROM read_parquet($t) t JOIN read_parquet($e) e USING (speech_id)
        WHERE t.topic = $k AND e.member_key IS NOT NULL AND e.word_count >= 80
        ORDER BY e.speech_id""", params={"t": str(ws / "speech_topics.parquet"),
                                         "e": str(ws / "speeches_enriched.parquet"), "k": topic}).fetchall()
    found = [(s, r) for r in rows if (s := best_sentence(r[4], about, known))]
    if not found:
        return None
    (_, text), r = max(found, key=lambda x: (x[0][0], -len(x[0][1])))
    return {"text": text, "speech_id": r[0], "sitting_id": r[1], "date": r[2],
            "name": re.sub(r"^(?:Shri|Smt|Shrimati|Dr|Prof)\.? ", "", r[3]), "url": r[5]}


def chapters(interim: Path, lok_sabhas: list[int], data: list[tuple], topics: dict[int, list[str]],
             drawn: set[int]) -> list[dict[str, Any]]:
    """Per Lok Sabha: the topic most above its average over all of them, and a quote on it."""
    by: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for ls, _, topic, n, _ in data:
        by[ls][topic] += n
    share = {ls: {t: by[ls][t] / sum(by[ls].values()) for t in topics} for ls in by}
    known = spelling(interim, lok_sabhas)
    out, used = [], set()
    for ls in lok_sabhas:
        if ls not in share:
            out.append({"lok_sabha": ls})
            continue
        usual = {t: sum(s[t] for s in share.values()) / len(share) for t in topics}
        ranked = sorted((t for t in topics if t in drawn and t not in used),
                        key=lambda t: usual[t] - share[ls][t])
        topic = ranked[0]
        used.add(topic)  # each chapter tells of a different topic
        out.append({"lok_sabha": ls, "topic": topic, "words": topics[topic][:6], **label(topic, topics),
                    "share": round(share[ls][topic], 4), "usual": round(usual[topic], 4),
                    "quote": quote(interim, ls, topic, topics[topic], known)})
    return out


def signatures(ws: Path) -> dict[str, list[dict[str, Any]]]:
    """Each MP's most distinctive English words against everyone else in that Lok Sabha
    (weighted log-odds with an informative Dirichlet prior, as on the Government page)."""
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    f = pq.ParquetFile(ws / "speeches_enriched.parquet")
    for batch in f.iter_batches(2000, columns=["member_key", "role", "language", "text"]):
        for r in batch.to_pylist():
            if r["member_key"] and r["role"] in ("member", "minister") and r["language"] == "en":
                c = counts[r["member_key"]]
                for w in word_tokens(r["text"]):
                    if w.isascii():
                        c[w] += 1
    total: dict[str, int] = defaultdict(int)
    users: dict[str, int] = defaultdict(int)
    for c in counts.values():
        for w, n in c.items():
            total[w] += n
            users[w] += 1
    vocab = [w for w, n in total.items() if n >= 30 and users[w] >= 8]
    if not vocab:
        return {}
    index = {w: i for i, w in enumerate(vocab)}
    everyone = np.array([total[w] for w in vocab], dtype=float)
    prior = everyone * PRIOR / everyone.sum()
    out = {}
    for key, c in counts.items():
        if sum(c.values()) < MIN_SIGNATURE_WORDS / 2:  # about half of all words are function words
            continue
        mine = np.zeros(len(vocab))
        for w, n in c.items():
            if w in index:
                mine[index[w]] = n
        rest = everyone - mine
        a, b = mine + prior, rest + prior
        odds = np.log(a / (a.sum() - a)) - np.log(b / (b.sum() - b))
        z = odds / np.sqrt(1 / a + 1 / b)
        z[mine < 5] = -np.inf
        top = np.argsort(-z)[:SIGNATURE]
        out[key] = [{"w": vocab[i], "z": round(float(z[i]), 1), "n": int(mine[i])} for i in top if z[i] > 1.96]
    return out
