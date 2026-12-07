"""Turn docs/pilot/full-crawl-plan/inventory.csv into per-Lok Sabha disk and GPU estimates.

Scan status of the original collection: bytes per page from linearized headers (LS7-18), and for
LS1-6, whose PDFs are not linearized, the same ReportLab wrapper as the LS3 pilot, which is
scanned. Pages per sitting: sampled median, or the LS3 pilot's 117 where headers give none.
GPU hours: 3.6 s per page on a Kaggle T4 (LS3 test run). Kept data: 0.7 MB of Parquet per file.

Usage: uv run python scripts/crawl_estimate.py
"""
from __future__ import annotations

import csv
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "docs" / "pilot" / "full-crawl-plan"
SECONDS_PER_PAGE = 3.6
PILOT_PAGES_PER_SITTING = 117  # LS3 pilot: 6,428 pages over 55 sittings
SCAN_KB_PER_PAGE = 40
KEPT_MB_PER_FILE = 0.7
SUB_ORIGINAL, SUB_HINDI = 40, 8


def scanned(row: dict) -> bool:
    if row["median_kb_per_page"]:
        return float(row["median_kb_per_page"]) > SCAN_KB_PER_PAGE
    return int(row["lok_sabha"]) <= 6


def main() -> None:
    rows = list(csv.DictReader((PLAN / "inventory.csv").open()))
    by = {(int(r["lok_sabha"]), r["collection"]): r for r in rows}
    out = []
    for ls in range(1, 19):
        o, h = by[(ls, "original")], by[(ls, "hindi")]
        pages = float(o["median_pages"] or PILOT_PAGES_PER_SITTING)
        scan = scanned(o)
        n_o, n_h = int(o["items"]), int(h["items"])
        gpu = n_o * pages * SECONDS_PER_PAGE / 3600 if scan else 0.0
        sub_o = min(SUB_ORIGINAL, n_o)
        out.append({
            "lok_sabha": ls, "years": o["years"], "sittings": o["sittings"],
            "hindi_items": n_h, "original_gb": o["est_total_gb"], "hindi_gb": h["est_total_gb"],
            "original_scanned": "yes" if scan else "no",
            "pages_per_sitting": round(pages), "reocr_gpu_hours_full": round(gpu, 1),
            "kept_gb_full": round((n_o + n_h) * KEPT_MB_PER_FILE / 1e3, 2),
            "sub_original": sub_o, "sub_hindi": min(SUB_HINDI, n_h),
            "sub_download_gb": round(sub_o * float(o["mean_item_mb"]) / 1e3
                                     + min(SUB_HINDI, n_h) * float(h["mean_item_mb"]) / 1e3, 2),
            "sub_reocr_gpu_hours": round(gpu * sub_o / n_o, 1) if scan else 0.0,
        })
    with (PLAN / "estimates.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    tot = {k: round(sum(float(r[k]) for r in out), 1) for k in (
        "original_gb", "hindi_gb", "reocr_gpu_hours_full", "kept_gb_full",
        "sub_download_gb", "sub_reocr_gpu_hours")}
    print(tot, "max sub LS GB", max(r["sub_download_gb"] for r in out))


if __name__ == "__main__":
    main()
