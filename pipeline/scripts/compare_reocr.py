"""Compare the old OCR layer with the Kaggle re-OCR on the same LS3 pages.

Usage (from pipeline/): uv run python scripts/compare_reocr.py
Scores: share of 3+ letter words found in a vocabulary from LS16 born-digital pages (English),
and the common-Hindi-word hit rate on Devanagari text.
"""
import json
import re
import statistics
from collections import Counter

import pyarrow.parquet as pq

from atlas.extract.clean import flatten_ocr
from atlas.extract.route import hindi_hit_rate
from atlas.paths import INTERIM, RAW

WORD = re.compile(r"[A-Za-z]{3,}")


def lexicon() -> set[str]:
    rows = pq.read_table(INTERIM / "pages" / "ls16_original.parquet",
                         columns=["route", "text"]).to_pylist()
    c = Counter(w.lower() for r in rows if r["route"] == "born_digital"
                for w in WORD.findall(r["text"]))
    return {w for w, n in c.items() if n >= 2}


def hit(text: str, lex: set[str]) -> float | None:
    words = [w.lower() for w in WORD.findall(text)]
    return sum(w in lex for w in words) / len(words) if len(words) >= 50 else None


def main() -> None:
    lex = lexicon()
    old = {(r["file_id"], r["page_no"]): r["text"] for r in pq.read_table(
        INTERIM / "pages" / "ls3_original.parquet",
        columns=["file_id", "page_no", "route", "text"]).to_pylist() if r["route"] == "scan_ocr"}
    before, after, hb, ha, pages = [], [], [], [], 0
    for path in sorted((RAW / "reocr" / "ls3").glob("*.jsonl")):
        for line in path.read_text().splitlines():
            r = json.loads(line)
            key = (path.stem, int(r["page_no"]))
            if key not in old:
                continue
            pages += 1
            new = flatten_ocr(r["text"])
            b, a = hit(old[key], lex), hit(new, lex)
            if b is not None and a is not None:
                before.append(b)
                after.append(a)
            hb.append(old[key])
            ha.append(new)
    print(json.dumps({
        "pages": pages, "pages_scored": len(before),
        "english_hit_before": round(statistics.median(before), 3) if before else None,
        "english_hit_after": round(statistics.median(after), 3) if after else None,
        "hindi_hit_before": round(hindi_hit_rate(" ".join(hb)), 3),
        "hindi_hit_after": round(hindi_hit_rate(" ".join(ha)), 3),
    }))


if __name__ == "__main__":
    main()
