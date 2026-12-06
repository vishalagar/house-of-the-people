"""Stage: segment. data/interim/pages/*.parquet -> speeches.parquet, sections.parquet and
segment_files.parquet (per-file counts and character shares)."""

from __future__ import annotations

import logging
from collections import defaultdict
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from atlas.segment.sections import SECTION_HEADS
from atlas.segment.speeches import coverage, split_sitting

log = logging.getLogger(__name__)

# Every kind gets a column, so the Parquet schema does not depend on the first file.
SECTION_KINDS = (*(k for k, _ in SECTION_HEADS), "table", "unattributed")
META_KEYS = ("sitting_id", "file_id", "file_name", "lok_sabha", "date", "session", "collection",
             "source_url")


def load_pages(interim: Path, lok_sabhas: set[int]) -> dict[str, list[dict[str, Any]]]:
    """Page rows grouped by file_id."""
    by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in sorted((interim / "pages").glob("ls*_*.parquet")):
        cols = [*META_KEYS, "page_no", "route", "text"]
        for row in pq.read_table(path, columns=cols).to_pylist():
            if row["lok_sabha"] in lok_sabhas:
                by_file[row["file_id"]].append(row)
    return by_file


def file_stats(meta: dict[str, Any], pages: list[dict[str, Any]], speeches: int,
               chars: dict[str, int]) -> dict[str, Any]:
    routes: dict[str, int] = defaultdict(int)
    for p in pages:
        routes[p["route"]] += 1
    total = sum(chars.values())
    return {
        **meta,
        "pages": len(pages),
        "pages_born_digital": routes["born_digital"],
        "pages_scan_ocr": routes["scan_ocr"],
        "pages_scan_reocr": routes["scan_reocr"],
        "pages_legacy_font": routes["legacy_font"],
        "pages_legacy_converted": routes["legacy_converted"],
        "pages_other": routes["empty"] + routes["scan_no_text"],
        "speeches": speeches,
        "usable_chars": total,
        "speech_chars": chars.get("speech", 0),
        "speech_share": round(chars.get("speech", 0) / total, 3) if total else None,
        **{f"chars_{k}": chars.get(k, 0) for k in SECTION_KINDS},
    }


def run_segment(interim: Path, lok_sabhas: set[int]) -> tuple[int, int, int]:
    """Write speeches, sections and per-file stats; returns (files, speeches, sections)."""
    speeches: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    stats: list[dict[str, Any]] = []
    for pages in load_pages(interim, lok_sabhas).values():
        meta = {k: pages[0][k] for k in META_KEYS}
        rows, secs = split_sitting(pages, meta)
        speeches.extend(rows)
        sections.extend(secs)
        stats.append(file_stats(meta, pages, len(rows), coverage(rows, secs)))
        log.info("%s %s: %d speeches, %d sections", meta["sitting_id"], meta["file_name"],
                 len(rows), len(secs))
    for name, rows in (("speeches", speeches), ("sections", sections), ("segment_files", stats)):
        if rows:
            pq.write_table(pa.Table.from_pylist(rows), interim / f"{name}.parquet")
    return len(stats), len(speeches), len(sections)
