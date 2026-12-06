"""Stage: extract. Every fetched PDF in the manifest -> data/interim/pages/*.parquet."""

from __future__ import annotations

import json
import logging
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from atlas.extract.legacy_hindi import ExternalConverter
from atlas.extract.pages import page_rows

log = logging.getLogger(__name__)


class LowDiskError(RuntimeError):
    pass


def manifest_files(raw: Path, lok_sabhas: set[int]) -> list[dict[str, Any]]:
    """Latest successful row per bitstream for the chosen Lok Sabhas, file still on disk."""
    latest: dict[str, dict[str, Any]] = {}
    for line in (raw / "manifest.jsonl").read_text().splitlines():
        row = json.loads(line)
        ok = row.get("http_status") == 200 and Path(row["path"]).exists()
        if ok and row["item"]["lok_sabha"] in lok_sabhas:
            latest[row["bitstream"]["uuid"]] = row
    return sorted(latest.values(), key=lambda r: (r["item"]["date"], r["bitstream"]["name"]))


def file_meta(row: dict[str, Any]) -> dict[str, Any]:
    item = row["item"]
    return {
        "sitting_id": f"LS{item['lok_sabha']:02d}-{item['date']}",
        "file_id": row["bitstream"]["uuid"],
        "file_name": row["bitstream"]["name"],
        "lok_sabha": item["lok_sabha"],
        "date": item["date"],
        "session": item["session"],
        "collection": item["collection"],
        "source_url": item["url"],
    }


def load_reocr(raw: Path, file_id: str) -> dict[int, str] | None:
    """Re-OCR text per page from data/raw/reocr/ls*/<file_id>.jsonl, if a run produced it."""
    for path in raw.glob(f"reocr/ls*/{file_id}.jsonl"):
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        return {int(r["page_no"]): r["text"] for r in rows}
    return None


def check_disk(path: Path, min_free_gb: float) -> None:
    free = shutil.disk_usage(path).free / 1e9
    if free < min_free_gb:
        raise LowDiskError(f"{free:.1f} GB free is below {min_free_gb} GB")


def run_extract(
    raw: Path, interim: Path, lok_sabhas: set[int], min_free_gb: float = 3.0,
    convert_legacy: bool = False,
) -> dict[str, int]:
    """Write pages/ls{N}_{collection}.parquet; returns pages per route."""
    out_dir = interim / "pages"
    out_dir.mkdir(parents=True, exist_ok=True)
    groups: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
    convert = ExternalConverter(raw.parent / "vendor") if convert_legacy else None
    log.info("legacy Hindi converter: %s", "on" if convert else "off (pages stay legacy_font)")
    try:
        _extract_files(raw, lok_sabhas, min_free_gb, convert, groups, interim)
    finally:
        if convert is not None:
            convert.close()
    _write_groups(groups, out_dir)
    return _route_counts(groups)


def _extract_files(raw: Path, lok_sabhas: set[int], min_free_gb: float, convert: Any,
                   groups: dict[tuple[int, str], list[dict[str, Any]]], interim: Path) -> None:
    for row in manifest_files(raw, lok_sabhas):
        check_disk(interim, min_free_gb)
        meta = file_meta(row)
        try:
            pages = page_rows(Path(row["path"]), meta, convert, load_reocr(raw, meta["file_id"]))
        except Exception as exc:  # noqa: BLE001
            log.error("cannot read %s: %s", row["path"], exc)
            continue
        groups[(meta["lok_sabha"], meta["collection"])].extend(pages)
        log.info("%s %s: %d pages", meta["sitting_id"], meta["file_name"], len(pages))


def _write_groups(groups: dict[tuple[int, str], list[dict[str, Any]]], out_dir: Path) -> None:
    for (ls, collection), rows in groups.items():
        pq.write_table(pa.Table.from_pylist(rows), out_dir / f"ls{ls}_{collection}.parquet")


def _route_counts(groups: dict[tuple[int, str], list[dict[str, Any]]]) -> dict[str, int]:
    routes: dict[str, int] = defaultdict(int)
    for rows in groups.values():
        for r in rows:
            routes[r["route"]] += 1
    return dict(routes)
