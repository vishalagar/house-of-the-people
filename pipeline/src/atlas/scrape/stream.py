"""Streaming crawl: download one sitting's PDFs, extract their pages, delete the PDFs.

Keeps the disk small for whole Lok Sabhas. Each PDF's URL, sha256 and md5 stay in the
manifest so any page can be fetched again later (for re-OCR). Page rows go to
data/interim/pages_parts/ls{N}_{collection}/<file_id>.parquet and are merged into
data/interim/pages/ls{N}_{collection}.parquet when a Lok Sabha is finished.
"""

from __future__ import annotations

import json
import logging
import os
import random
import shutil
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from atlas.extract.pages import page_rows
from atlas.extract.stage import file_meta
from atlas.scrape.crawl import append_manifest, get_listing, item_bitstreams, ls_dir, manifest_row
from atlas.scrape.eparlib import SittingItem
from atlas.scrape.polite import PoliteClient

log = logging.getLogger(__name__)


class BudgetError(RuntimeError):
    """Stopping keeps the disk within the agreed budget."""


@dataclass(frozen=True)
class Budget:
    data_dir: Path
    cap_gb: float  # data/ may not grow past this
    min_free_gb: float  # hard stop below this much free disk

    def check(self, incoming_bytes: int) -> None:
        free = shutil.disk_usage(self.data_dir).free
        if (free - incoming_bytes) / 1e9 < self.min_free_gb:
            raise BudgetError(f"{free / 1e9:.1f} GB free; stopping above {self.min_free_gb} GB")
        used = dir_bytes(self.data_dir)
        if (used + incoming_bytes) / 1e9 > self.cap_gb:
            raise BudgetError(f"data/ at {used / 1e9:.2f} GB would pass the {self.cap_gb} GB cap")


def dir_bytes(root: Path) -> int:
    """Disk use under `root`, counting hard-linked files once (like du)."""
    seen: set[tuple[int, int]] = set()
    total = 0
    for base, _, files in os.walk(root):
        for name in files:
            try:
                st = os.lstat(os.path.join(base, name))
            except FileNotFoundError:
                continue
            key = (st.st_dev, st.st_ino)
            if key not in seen:
                seen.add(key)
                total += st.st_blocks * 512
    return total


def inside(base: Path, name: str) -> Path:
    """base/name, refusing any name that would land outside base."""
    path = base / name
    if not path.resolve().is_relative_to(base.resolve()):
        raise ValueError(f"path escapes {base}: {name!r}")
    return path


def parts_dir(interim: Path, ls: int, collection: str) -> Path:
    return interim / "pages_parts" / f"ls{ls}_{collection}"


def done_files(interim: Path, ls: int, collection: str) -> set[str]:
    """File ids already extracted, merged or still in parts."""
    done = {p.stem for p in parts_dir(interim, ls, collection).glob("*.parquet")}
    merged = interim / "pages" / f"ls{ls}_{collection}.parquet"
    if merged.exists():
        done |= set(pq.read_table(merged, columns=["file_id"]).column("file_id").to_pylist())
    return done


def merge_parts(interim: Path, ls: int, collection: str) -> int:
    """Fold parts into pages/ls{N}_{collection}.parquet (existing rows kept); returns files added."""
    parts = sorted(parts_dir(interim, ls, collection).glob("*.parquet"))
    if not parts:
        return 0
    merged = interim / "pages" / f"ls{ls}_{collection}.parquet"
    tables = [pq.read_table(merged)] if merged.exists() else []
    good = []
    for p in parts:
        try:
            tables.append(pq.read_table(p))
            good.append(p)
        except (pa.ArrowInvalid, OSError) as exc:  # cut short by a kill: drop it, fetch again later
            log.warning("dropping unreadable part %s: %s", p.name, exc)
            p.unlink()
    parts = good
    if not parts:
        return 0
    table = pa.concat_tables(tables, promote_options="permissive")
    merged.parent.mkdir(parents=True, exist_ok=True)
    tmp = merged.with_suffix(".tmp")
    pq.write_table(table, tmp)
    tmp.replace(merged)
    for p in parts:
        p.unlink()
    return len(parts)


@dataclass(frozen=True)
class Fetched:
    row: dict[str, Any]
    path: Path
    seconds: float


_MANIFEST_LOCK = threading.Lock()


def fetch_item(client: PoliteClient, item: SittingItem, raw: Path, budget: Budget,
               done: set[str]) -> tuple[list[Fetched], Counter[str]]:
    """Download one sitting's new PDFs (runs in a worker thread); manifest rows written here."""
    stats: Counter[str] = Counter()
    fetched: list[Fetched] = []
    out = ls_dir(raw, item.lok_sabha, item.collection)
    for bs in item_bitstreams(client, item):
        if bs.uuid in done:
            stats["skipped"] += 1
            continue
        budget.check(bs.size)
        path = inside(out, bs.filename(item))
        started = time.monotonic()
        dl = client.download(bs.content_url, path)
        row = manifest_row(item, bs, path, dl)
        with _MANIFEST_LOCK:
            append_manifest(raw / "manifest.jsonl", {**row, "streamed": True})
        if dl.status != 200:
            stats["failed"] += 1
            continue
        stats["bytes"] += dl.bytes
        fetched.append(Fetched(row, path, time.monotonic() - started))
    return fetched, stats


def extract_fetched(fetched: list[Fetched], interim: Path, convert: Any) -> Counter[str]:
    """Extract each downloaded PDF to a part file, then delete the PDF."""
    stats: Counter[str] = Counter()
    for f in fetched:
        item = f.row["item"]
        parts = parts_dir(interim, item["lok_sabha"], item["collection"])
        parts.mkdir(parents=True, exist_ok=True)
        stats["seconds"] += int(f.seconds)
        try:
            pages = page_rows(f.path, file_meta(f.row), convert, None)
            name = f"{f.row['bitstream']['uuid']}.parquet"
            target = inside(parts, name)
            tmp = target.with_suffix(".tmp")  # a kill mid-write leaves only the .tmp behind
            pq.write_table(pa.Table.from_pylist(pages), tmp)
            tmp.replace(target)
            stats["files"] += 1
            stats["pages"] += len(pages)
            stats.update(f"route_{p['route']}" for p in pages)
        except Exception as exc:  # noqa: BLE001 - one bad PDF must not stop the crawl
            log.error("cannot extract %s: %s", f.path, exc)
            stats["extract_failed"] += 1
        finally:
            f.path.unlink(missing_ok=True)
    return stats


def stratified_sample(items: list[SittingItem], n: int, seed: str) -> list[SittingItem]:
    """About n sittings spread over the years in proportion to each year's sittings (fixed seed)."""
    if n >= len(items):
        return list(items)
    by_year: dict[str, list[SittingItem]] = {}
    for i in sorted(items, key=lambda i: (i.date, i.uuid)):
        by_year.setdefault(i.date[:4], []).append(i)
    rng = random.Random(seed)
    quota = {y: n * len(v) / len(items) for y, v in by_year.items()}
    take = {y: int(q) for y, q in quota.items()}
    for y in sorted(quota, key=lambda y: quota[y] - take[y], reverse=True)[: n - sum(take.values())]:
        take[y] += 1
    return [i for y, v in by_year.items() for i in rng.sample(v, take[y])]


def _run_items(client: PoliteClient, items: list[SittingItem], raw: Path, interim: Path,
               budget: Budget, done: set[str], convert: Any, workers: int,
               total: Counter[str]) -> None:
    """Up to `workers` sittings download at once; the main thread extracts in date order."""
    ahead = workers + 1  # sittings queued beyond the one being extracted
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fetch_item, client, i, raw, budget, done) for i in items[:ahead]]
        for n, item in enumerate(items, 1):
            if n - 1 + ahead < len(items):
                futures.append(pool.submit(fetch_item, client, items[n - 1 + ahead], raw, budget, done))
            try:
                fetched, stats = futures[n - 1].result()
            except BudgetError:
                for f in futures[n:]:
                    f.cancel()
                raise
            except Exception as exc:  # noqa: BLE001
                log.error("LS%d %s: %s", item.lok_sabha, item.date, exc)
                total["failed"] += 1
                continue
            total += stats
            total += extract_fetched(fetched, interim, convert)
            if n % 10 == 0:
                log.info("LS%d %s: %d/%d sittings, %s", item.lok_sabha, item.collection, n,
                         len(items), dict(total))


def stream_ls(client: PoliteClient, raw: Path, interim: Path, ls: int, collection: str,
              from_date: str, budget: Budget, convert: Any, workers: int = 2,
              sample: int | None = None) -> dict[str, Any]:
    if not 1 <= workers <= 2:
        raise ValueError("at most 2 parallel downloads (crawl policy)")
    items = [i for i in get_listing(client, raw, ls, collection) if i.date >= from_date]
    if sample:
        items = stratified_sample(items, sample, seed=f"{ls}-{collection}")
    items.sort(key=lambda i: i.date, reverse=True)  # newest first
    merge_parts(interim, ls, collection)  # fold leftovers first; unreadable parts get fetched again
    done = done_files(interim, ls, collection)
    total: Counter[str] = Counter()
    try:
        _run_items(client, items, raw, interim, budget, done, convert, workers, total)
    finally:
        merged = merge_parts(interim, ls, collection)
    report = {"lok_sabha": ls, "collection": collection, "sittings": len(items),
              "merged_files": merged, "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
              **total}
    with (raw / "stream_runs.jsonl").open("a") as fh:
        fh.write(json.dumps(report) + "\n")
    return report
