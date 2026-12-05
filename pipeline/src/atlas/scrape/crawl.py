"""Resumable crawl of Lok Sabha debate PDFs into data/raw/eparlib/ls{N}/ with a manifest."""

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from atlas.scrape.eparlib import (
    API,
    COLLECTIONS,
    SEARCH_URL,
    Bitstream,
    SittingItem,
    parse_item_bitstreams,
    parse_search_page,
    search_params,
)
from atlas.scrape.polite import PoliteClient

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CrawlStats:
    lok_sabha: int
    sittings: int
    fetched: int
    skipped: int
    failed: int
    bytes: int


def ls_dir(raw: Path, lok_sabha: int) -> Path:
    return raw / "eparlib" / f"ls{lok_sabha}"


def list_items(client: PoliteClient, lok_sabha: int, collection: str) -> list[SittingItem]:
    """All items of one Lok Sabha in a collection, deduplicated and sorted by date."""
    uuid = COLLECTIONS[collection]
    seen: dict[str, SittingItem] = {}
    page, total_pages, total = 0, 1, 0
    while page < total_pages:
        resp = client.get(SEARCH_URL, params=search_params(uuid, lok_sabha, page))
        resp.raise_for_status()
        items, total_pages, total = parse_search_page(resp.json(), collection)
        seen.update({i.uuid: i for i in items if i.lok_sabha == lok_sabha})
        page += 1
    if len(seen) != total:
        log.warning("LS%d: listed %d unique items, API reported %d", lok_sabha, len(seen), total)
    return sorted(seen.values(), key=lambda i: (i.date, i.uuid))


def load_listing(path: Path) -> list[SittingItem]:
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return [SittingItem(**{k: v for k, v in r.items() if k != "url"}) for r in rows]


def save_listing(path: Path, items: Iterable[SittingItem]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(i.to_dict(), ensure_ascii=False) + "\n" for i in items))
    tmp.replace(path)


def done_bitstreams(manifest: Path) -> frozenset[str]:
    """Bitstream uuids already fetched with status 200 whose file still exists."""
    if not manifest.exists():
        return frozenset()
    done = set()
    for line in manifest.read_text().splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            log.warning("skipping corrupt manifest line")
            continue
        if row.get("http_status") == 200 and Path(row.get("path", "")).exists():
            done.add(row["bitstream"]["uuid"])
    return frozenset(done)


def manifest_row(item: SittingItem, bs: Bitstream, path: Path, dl: Any) -> dict[str, Any]:
    return {
        "source": "elibrary.sansad.in",
        "url": bs.content_url,
        "path": str(path),
        "sha256": dl.sha256,
        "md5_ok": (dl.md5 == bs.md5) if bs.md5 and dl.status == 200 else None,
        "bytes": dl.bytes,
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "http_status": dl.status,
        "bitstream": {"uuid": bs.uuid, "name": bs.name, "size": bs.size, "md5": bs.md5},
        "item": item.to_dict(),
    }


def append_manifest(manifest: Path, row: dict[str, Any]) -> None:
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("a") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def item_bitstreams(client: PoliteClient, item: SittingItem) -> list[Bitstream]:
    resp = client.get(f"{API}/core/items/{item.uuid}", params={"embed": "bundles/bitstreams"})
    resp.raise_for_status()
    return parse_item_bitstreams(resp.json())


def fetch_item(
    client: PoliteClient, item: SittingItem, out: Path, manifest: Path, done: frozenset[str]
) -> tuple[int, int, int, int]:
    """Download one sitting's PDFs. Returns (fetched, skipped, failed, bytes)."""
    try:
        streams = item_bitstreams(client, item)
    except Exception as exc:  # noqa: BLE001 - one bad item must not stop the crawl
        log.error("LS%d %s %s: cannot list files: %s", item.lok_sabha, item.date, item.uuid, exc)
        return 0, 0, 1, 0
    fetched = skipped = failed = size = 0
    for bs in streams:
        if bs.uuid in done:
            skipped += 1
            continue
        try:
            path = out / bs.filename(item)
            if not path.resolve().is_relative_to(out.resolve()):
                raise ValueError(f"path escapes {out}: {path}")
            dl = client.download(bs.content_url, path)
        except Exception as exc:  # noqa: BLE001
            log.error("download failed %s: %s", bs.content_url, exc)
            failed += 1
            continue
        append_manifest(manifest, manifest_row(item, bs, path, dl))
        if dl.status == 200:
            fetched, size = fetched + 1, size + dl.bytes
        else:
            failed += 1
            log.error("HTTP %d for %s", dl.status, bs.content_url)
    return fetched, skipped, failed, size


def crawl(
    client: PoliteClient,
    raw: Path,
    lok_sabha: int,
    collection: str = "original",
    limit: int | None = None,
    metadata_only: bool = False,
    refresh_listing: bool = False,
    min_free_gb: float = 5.0,
) -> CrawlStats:
    out = ls_dir(raw, lok_sabha)
    listing = out / f"items_{collection}.jsonl"
    if listing.exists() and not refresh_listing:
        items = load_listing(listing)
    else:
        items = list_items(client, lok_sabha, collection)
        save_listing(listing, items)
    log.info("LS%d: %d sittings in %s", lok_sabha, len(items), collection)
    if metadata_only:
        return CrawlStats(lok_sabha, len(items), 0, 0, 0, 0)
    manifest = raw / "manifest.jsonl"
    done = done_bitstreams(manifest)
    totals = [0, 0, 0, 0]
    for n, item in enumerate(items[:limit] if limit else items, 1):
        free_gb = shutil.disk_usage(raw).free / 1e9
        if free_gb < min_free_gb:
            log.error("LS%d: stopping, %.1f GB free is below %.1f GB", lok_sabha, free_gb,
                      min_free_gb)
            break
        result = fetch_item(client, item, out, manifest, done)
        totals = [a + b for a, b in zip(totals, result, strict=True)]
        if n % 25 == 0:
            log.info("LS%d: %d/%d sittings, %d files", lok_sabha, n, len(items), totals[0])
    return CrawlStats(lok_sabha, len(items), *totals)
