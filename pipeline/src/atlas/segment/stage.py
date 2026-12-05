"""Stage: segment. data/interim/pages/*.parquet -> speeches.parquet + segment_files.parquet."""

from __future__ import annotations

import logging
from collections import defaultdict
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from atlas.segment.speeches import split_speeches

log = logging.getLogger(__name__)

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


def file_stats(meta: dict[str, Any], pages: list[dict[str, Any]], speeches: int, covered: int,
               usable: int) -> dict[str, Any]:
    routes = defaultdict(int)
    for p in pages:
        routes[p["route"]] += 1
    return {
        **meta,
        "pages": len(pages),
        "pages_born_digital": routes["born_digital"],
        "pages_scan_ocr": routes["scan_ocr"],
        "pages_legacy_font": routes["legacy_font"],
        "pages_other": routes["empty"] + routes["scan_no_text"],
        "speeches": speeches,
        "usable_chars": usable,
        "speech_chars": covered,
        "speech_share": round(covered / usable, 3) if usable else None,
    }


def run_segment(interim: Path, lok_sabhas: set[int]) -> tuple[int, int]:
    """Write speeches.parquet and segment_files.parquet; returns (files, speeches)."""
    speeches: list[dict[str, Any]] = []
    stats: list[dict[str, Any]] = []
    for pages in load_pages(interim, lok_sabhas).values():
        meta = {k: pages[0][k] for k in META_KEYS}
        rows, covered, usable = split_speeches(pages, meta)
        speeches.extend(rows)
        stats.append(file_stats(meta, pages, len(rows), covered, usable))
        log.info("%s %s: %d speeches", meta["sitting_id"], meta["file_name"], len(rows))
    if speeches:
        pq.write_table(pa.Table.from_pylist(speeches), interim / "speeches.parquet")
    pq.write_table(pa.Table.from_pylist(stats), interim / "segment_files.parquet")
    return len(stats), len(speeches)
