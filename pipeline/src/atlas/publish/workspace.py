"""One workspace per Lok Sabha: data/interim/by_ls/ls{N}/ holds that Lok Sabha's speeches, links,
enriched speeches, aggregates and word counts. A Lok Sabha is rebuilt only when its pages, the
party status file or VERSION change, and only one is held in memory at a time."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from atlas.aggregate.logodds import word_tokens
from atlas.aggregate.stage import run_aggregate
from atlas.enrich.stage import run_enrich
from atlas.link.stage import run_link
from atlas.segment.speeches import coverage, split_sitting
from atlas.segment.stage import META_KEYS, file_stats

log = logging.getLogger(__name__)

# Raise when a stage changes what it writes, to rebuild every Lok Sabha.
VERSION = 2  # segment and link
ENRICH_VERSION = b"3"  # enrich, aggregate and word counts
COLLECTIONS = ("original", "hindi")
_LEGACY_CHAR = re.compile(r"[¡-ÿ]")
_LEGACY_RUN = re.compile(r"\S*[¡-ÿ]\S*(?:[ \t]+\S*[¡-ÿ]\S*)*")

_TEXT = ("sitting_id", "file_id", "file_name", "date", "session", "collection", "source_url",
         "speech_id", "speaker_raw", "speaker_norm", "role", "constituency", "minister_name",
         "language", "text", "debate_title")
_INT = ("lok_sabha", "seq", "word_count", "page_start", "page_end")
SPEECH_SCHEMA = pa.schema([*((k, pa.string()) for k in _TEXT), *((k, pa.int64()) for k in _INT)])
WORD_SCHEMA = pa.schema([("word", pa.string()), ("sitting_id", pa.string()),
                         ("year", pa.string()), ("n_all", pa.int32()), ("n_gov", pa.int32()),
                         ("n_opp", pa.int32())])


def workspace(interim: Path, ls: int) -> Path:
    return interim / "by_ls" / f"ls{ls}"


def page_files(interim: Path, ls: int) -> list[Path]:
    """Merged pages plus the parts of a crawl still in progress."""
    out = []
    for coll in COLLECTIONS:
        merged = interim / "pages" / f"ls{ls}_{coll}.parquet"
        out += [merged] if merged.exists() else []
        out += sorted((interim / "pages_parts" / f"ls{ls}_{coll}").glob("*.parquet"))
    return out


def loaded(interim: Path) -> list[int]:
    """Lok Sabhas with any processed pages."""
    found = [*(interim / "pages").glob("ls*.parquet"),
             *(interim / "pages_parts").glob("ls*/*.parquet")]
    names = (p.stem if p.parent.name == "pages" else p.parent.name for p in found)
    return sorted({int(re.match(r"ls(\d+)_", n)[1]) for n in names})


def signature(interim: Path, ls: int) -> str:
    """Changes when the Lok Sabha's pages (or VERSION) do."""
    h = hashlib.sha256(f"{VERSION}".encode())
    for p in page_files(interim, ls):
        try:
            st = p.stat()
        except FileNotFoundError:  # merged by the crawl just now
            continue
        h.update(f"{p.name}:{st.st_size}:{st.st_mtime_ns}".encode())
    return h.hexdigest()


def convert_legacy(text: str, convert: Callable[[str], str]) -> str:
    """Old-font Hindi in stored page text to Unicode. The font of each word is not stored, so
    words are told apart by the accented letters these fonts use for Devanagari shapes."""
    return "\n".join(_LEGACY_RUN.sub(lambda m: convert(m.group(0)), line)
                     if _LEGACY_CHAR.search(line) else line for line in text.split("\n"))


def files_of(paths: list[Path]) -> Iterator[list[dict[str, Any]]]:
    """Page rows of one PDF at a time, each PDF once."""
    cols, seen = [*META_KEYS, "page_no", "route", "text"], set()
    for path in paths:
        try:
            table = pq.read_table(path, columns=cols)
        except FileNotFoundError:
            continue
        for fid in pc.unique(table.column("file_id")).to_pylist():
            if fid not in seen:
                seen.add(fid)
                yield table.filter(pc.equal(table.column("file_id"), fid)).to_pylist()


def segment_ls(paths: list[Path], ws: Path, convert: Callable[[str], str] | None) -> None:
    stats = []
    with pq.ParquetWriter(ws / "speeches.parquet", SPEECH_SCHEMA) as out:
        for pages in files_of(paths):
            if convert is not None:
                pages = [{**p, "route": "legacy_converted",
                          "text": convert_legacy(p["text"], convert)}
                         if p["route"] == "legacy_font" else p for p in pages]
            meta = {k: pages[0][k] for k in META_KEYS}
            rows, secs = split_sitting(pages, meta)
            if rows:
                out.write_table(pa.Table.from_pylist(rows, schema=SPEECH_SCHEMA))
            stats.append(file_stats(meta, pages, len(rows), coverage(rows, secs)))
    pq.write_table(pa.Table.from_pylist(stats), ws / "segment_files.parquet")


def count_words(ws: Path) -> None:
    """Uses of each word per sitting: all MPs' and ministers' speeches, and each side's."""
    cols = ["sitting_id", "date", "role", "side", "text"]
    counts: dict[str, list[Counter[str]]] = {}
    f = pq.ParquetFile(ws / "speeches_enriched.parquet")
    with pq.ParquetWriter(ws / "words.parquet", WORD_SCHEMA) as out:
        for batch in f.iter_batches(2000, columns=cols):
            for r in batch.to_pylist():
                if r["role"] not in ("member", "minister"):
                    continue
                c = counts.setdefault(r["sitting_id"], [Counter(), Counter(), Counter()])
                toks = word_tokens(r["text"] or "")
                c[0].update(toks)
                if r["side"] in ("government", "opposition"):
                    c[1 if r["side"] == "government" else 2].update(toks)
        for sid, (a, g, o) in counts.items():
            year = sid.split("-")[1]
            out.write_table(pa.Table.from_pylist(
                [{"word": w, "sitting_id": sid, "year": year, "n_all": n, "n_gov": g[w],
                  "n_opp": o[w]} for w, n in a.items()], schema=WORD_SCHEMA))


def build(raw: Path, interim: Path, party_status: Path, ls: int) -> bool:
    """Bring one Lok Sabha's workspace up to date; False when nothing changed."""
    from atlas.extract.legacy_hindi import ConverterMissing, ExternalConverter

    ws = workspace(interim, ls)
    stamp = ws / "signature.json"
    old = json.loads(stamp.read_text()) if stamp.exists() else {}
    new = {"pages": signature(interim, ls),
           "status": hashlib.sha256(ENRICH_VERSION + party_status.read_bytes()).hexdigest()}
    if old == new:
        return False
    ws.mkdir(parents=True, exist_ok=True)
    if old.get("pages") != new["pages"]:
        try:
            convert = ExternalConverter(raw.parent / "vendor")
        except ConverterMissing as exc:
            log.warning("old-font Hindi left out: %s", exc)
            convert = None
        try:
            segment_ls(page_files(interim, ls), ws, convert)
        finally:
            if convert is not None:
                convert.close()
        log.info("LS%d segmented", ls)
        log.info("LS%d link: %s", ls, run_link(raw, ws, {ls}))
    log.info("LS%d enrich: %s", ls, run_enrich(ws, party_status))
    run_aggregate(ws, party_status)
    count_words(ws)
    stamp.write_text(json.dumps(new))
    return True
