"""Size the whole Lok Sabha debate archive from metadata, without downloading PDFs.

For each Lok Sabha (1-18) and collection (original, hindi) it lists every item (cached in
data/raw/eparlib/ls{N}/items_<collection>.jsonl, the same listing the crawler uses), then for a
fixed-seed sample of items reads the bitstream sizes and the first 64 KB of one PDF. Linearized
PDFs state their page count there; bytes per page and the image filters seen tell scans from
born-digital files. Totals are the sample mean times the item count.

Usage: uv run python scripts/inventory_archive.py [--sample 8] [--out ../docs/pilot/full-crawl-plan]
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import statistics
import sys
from pathlib import Path

from atlas.scrape.crawl import get_listing, item_bitstreams
from atlas.scrape.polite import PoliteClient

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
HEAD_BYTES = 65536
SCAN_BYTES_PER_PAGE = 40_000  # born-digital pages run ~10 KB, scans 140-390 KB
SEED = 1952
_PAGES = re.compile(rb"/Linearized[^>]*?/N (\d+)")
_IMAGE = re.compile(rb"/(DCTDecode|JBIG2Decode|CCITTFaxDecode|JPXDecode)")


def head_probe(client: PoliteClient, url: str, size: int) -> dict:
    data = client.head_bytes(url, HEAD_BYTES)
    pages = _PAGES.search(data)
    return {"pages": int(pages.group(1)) if pages else None, "image": bool(_IMAGE.search(data)),
            "bytes": size}


def sample_ls(client: PoliteClient, ls: int, collection: str, k: int) -> dict:
    items = get_listing(client, RAW, ls, collection)
    if not items:
        return {"lok_sabha": ls, "collection": collection, "items": 0}
    sample = random.Random(f"{SEED}-{ls}-{collection}").sample(items, min(k, len(items)))
    item_bytes, probes = [], []
    for item in sample:
        try:
            streams = item_bitstreams(client, item)
        except Exception as exc:  # noqa: BLE001 - a bad item must not stop the inventory
            print(f"LS{ls} {item.date}: {exc}", file=sys.stderr)
            continue
        item_bytes.append(sum(b.size for b in streams))
        if streams:
            big = max(streams, key=lambda b: b.size)
            probes.append(head_probe(client, big.content_url, big.size))
    known = [p for p in probes if p["pages"]]
    bpp = statistics.median(p["bytes"] / p["pages"] for p in known) if known else None
    scanned = sum(1 for p in probes if p["image"] or (p["pages"] and p["bytes"] / p["pages"] > SCAN_BYTES_PER_PAGE))
    mean_bytes = statistics.mean(item_bytes) if item_bytes else 0
    years = sorted({i.date[:4] for i in items})
    return {
        "lok_sabha": ls, "collection": collection, "items": len(items),
        "sittings": len({i.date for i in items}), "years": f"{years[0]}-{years[-1]}",
        "sampled": len(item_bytes), "mean_item_mb": round(mean_bytes / 1e6, 2),
        "est_total_gb": round(mean_bytes * len(items) / 1e9, 2),
        "probed": len(probes), "probed_scanned": scanned,
        "median_kb_per_page": round(bpp / 1e3, 1) if bpp else None,
        "median_pages": statistics.median(p["pages"] for p in known) if known else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=8)
    ap.add_argument("--lok-sabha", type=int, nargs="*", default=list(range(1, 19)))
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "pilot" / "full-crawl-plan")
    args = ap.parse_args()
    client = PoliteClient()
    rows = []
    try:
        for ls in args.lok_sabha:
            for collection in ("original", "hindi"):
                row = sample_ls(client, ls, collection, args.sample)
                print(json.dumps(row), flush=True)
                rows.append(row)
    finally:
        client.close()
    args.out.mkdir(parents=True, exist_ok=True)
    fields = ["lok_sabha", "collection", "items", "sittings", "years", "sampled", "mean_item_mb",
              "est_total_gb", "probed", "probed_scanned", "median_kb_per_page", "median_pages"]
    with (args.out / "inventory.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
