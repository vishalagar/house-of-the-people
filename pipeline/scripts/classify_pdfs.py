"""Classify sample PDFs as born-digital, scanned+OCR layer, or scanned without text.

Usage: uv run python scripts/classify_pdfs.py ../data/raw
"""
import collections
import json
import sys
from pathlib import Path

import pymupdf


def classify(path: Path) -> dict:
    doc = pymupdf.open(path)
    n = len(doc)
    idx = sorted({0, n // 4, n // 2, (3 * n) // 4, n - 1})
    full_img = invisible = visible_chars = 0
    for i in idx:
        page = doc[i]
        area = page.rect.width * page.rect.height
        imgs = page.get_image_info()
        if any((im["bbox"][2] - im["bbox"][0]) * (im["bbox"][3] - im["bbox"][1]) > 0.6 * area
               for im in imgs):
            full_img += 1
        for span in page.get_texttrace():
            chars = len(span.get("chars", ()))
            if span.get("type") == 3:
                invisible += chars
            else:
                visible_chars += chars
    scanned = full_img >= len(idx) / 2
    if scanned:
        kind = "scanned+ocr" if invisible > 200 else "scanned-no-text"
    else:
        kind = "born-digital" if visible_chars > 200 else "no-text"
    return {"pages": n, "kind": kind, "producer": doc.metadata.get("producer", "")[:40],
            "creator": doc.metadata.get("creator", "")[:40]}


def main(raw: Path) -> None:
    rows = [json.loads(line) for line in (raw / "manifest.jsonl").read_text().splitlines()]
    rows = [r for r in rows if r["http_status"] == 200 and Path(r["path"]).exists()]
    stats = collections.defaultdict(collections.Counter)
    producers = collections.defaultdict(collections.Counter)
    sizes = collections.defaultdict(float)
    sittings = collections.defaultdict(set)
    for r in rows:
        key = (r["item"]["lok_sabha"], r["item"]["collection"])
        sizes[key] += r["bytes"] / 1e9
        sittings[key].add(r["item"]["date"])
        try:
            c = classify(Path(r["path"]))
        except Exception as exc:  # noqa: BLE001
            c = {"kind": f"error:{type(exc).__name__}", "producer": "", "creator": "", "pages": 0}
        stats[key][c["kind"]] += 1
        producers[key][c["producer"] or c["creator"]] += 1
    for key in sorted(stats):
        yrs = collections.Counter(d[:4] for d in sittings[key])
        print(key, f"{len(sittings[key])} sittings, {sum(stats[key].values())} files, "
              f"{sizes[key]:.2f} GB")
        print("   kinds:", dict(stats[key]))
        print("   years:", dict(sorted(yrs.items())))
        print("   producers:", producers[key].most_common(4))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
