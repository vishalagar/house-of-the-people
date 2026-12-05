"""Summarise the extract + segment pilot from data/interim.

Usage (from pipeline/): uv run python scripts/pilot_report.py
"""
import random
import re
import statistics
from collections import Counter, defaultdict

import pyarrow.parquet as pq

from atlas.paths import INTERIM
from atlas.segment.speakers import find_turns

WORD = re.compile(r"[A-Za-z]{3,}")
# Loose nets for label-like text: an honorific or title, up to 110 chars, then a colon.
LOOSE_INLINE = re.compile(
    r"(?<![\w])((?:Shri|Sari|Shrimati|Dr|Mr|Me|The|An|Some|Pandit|Sardar|Raja|Shrl|Sbri|Kumari"
    r"|Acharya|Swami|Maharani)\b[^:?!]{1,110}):")
LOOSE_LINE = re.compile(
    r"^[ \t]*((?:SHRI|SHRIMATI|DR|PROF|HON|THE|SOME|AN|KUNWAR|ADV|SADHVI|YOGI|KUMARI|श्री|डॉ"
    r"|माननीय|श्रीमती)\b[^:\n]{1,110}):", re.MULTILINE)


def load_pages():
    rows = []
    for path in sorted((INTERIM / "pages").glob("*.parquet")):
        rows += pq.read_table(path, columns=["lok_sabha", "collection", "file_id", "route",
                                             "quality", "text"]).to_pylist()
    return rows


def routes(pages):
    out = defaultdict(Counter)
    for p in pages:
        out[(p["lok_sabha"], p["collection"])][p["route"]] += 1
    return out


def lexicon_scores(pages):
    """Share of 3+ letter words found in a vocabulary from half the LS16 born-digital files."""
    ls16 = sorted({p["file_id"] for p in pages if p["lok_sabha"] == 16})
    train = set(ls16[::2])
    vocab = Counter(w.lower() for p in pages if p["file_id"] in train
                    and p["route"] == "born_digital" for w in WORD.findall(p["text"]))
    lex = {w for w, c in vocab.items() if c >= 2}
    scores = defaultdict(list)
    for p in pages:
        if p["route"] not in ("born_digital", "scan_ocr") or p["file_id"] in train:
            continue
        words = [w.lower() for w in WORD.findall(p["text"])]
        if len(words) >= 50:
            scores[(p["lok_sabha"], p["route"])].append(sum(w in lex for w in words) / len(words))
    return len(lex), {k: round(statistics.median(v), 3) for k, v in scores.items()}


def missed_labels(pages, limit=5, seed=7):
    """Label-like strings the parser does not read as a label, re-checked in local context."""
    found = defaultdict(list)
    for p in pages:
        if p["route"] not in ("born_digital", "scan_ocr"):
            continue
        inline = p["route"] == "scan_ocr"
        text = p["text"]
        for m in (LOOSE_INLINE if inline else LOOSE_LINE).finditer(text):
            if len(m.group(1).split()) > 9:
                continue
            start = max(0, m.start(1) - 2) if inline else text.rfind("\n", 0, m.start(1)) + 1
            window = text[start:m.end() + 1]
            if not any(window.rfind(":", 0, t.start) + start + 1 == m.end()
                       for t in find_turns(window, inline=inline)):
                found[p["lok_sabha"]].append(" ".join(m.group(1).split()))
    rng = random.Random(seed)
    return {ls: (len(v), rng.sample(v, min(limit, len(v)))) for ls, v in found.items()}


def main():
    pages = load_pages()
    for key, c in sorted(routes(pages).items()):
        print("pages", key, dict(c))
    files = pq.read_table(INTERIM / "segment_files.parquet").to_pylist()
    sp = pq.read_table(INTERIM / "speeches.parquet",
                       columns=["lok_sabha", "collection", "role", "language",
                                "word_count"]).to_pylist()
    for (ls, col) in sorted({(f["lok_sabha"], f["collection"]) for f in files}):
        fs = [f for f in files if (f["lok_sabha"], f["collection"]) == (ls, col)]
        per_sitting = defaultdict(int)
        for f in fs:
            per_sitting[f["sitting_id"]] = max(per_sitting[f["sitting_id"]], f["speeches"])
        counts = sorted(per_sitting.values())
        kinds = Counter()
        for f in fs:
            kinds["speech"] += f["speech_chars"]
            kinds.update({k[6:]: v or 0 for k, v in f.items() if k.startswith("chars_")})
        total = sum(kinds.values())
        words = [s["word_count"] for s in sp if (s["lok_sabha"], s["collection"]) == (ls, col)]
        long_share = sum(w for w in words if w > 1500) / max(1, sum(words))
        print(f"LS{ls} {col}: {len(counts)} sittings, speeches per sitting median "
              f"{statistics.median(counts)} (range {counts[0]}-{counts[-1]}), "
              f"{len(words)} speeches, words in speeches >1500 words {long_share:.0%}")
        print("   share of text:", {k: f"{v / total:.0%}" for k, v in kinds.most_common()})
    print("roles", Counter((s["lok_sabha"], s["role"]) for s in sp))
    print("language", Counter((s["lok_sabha"], s["language"]) for s in sp))
    n, scores = lexicon_scores(pages)
    print(f"lexicon ({n} words) hit rate, median per page:", scores)
    for ls, (n, lines) in missed_labels(pages, limit=12).items():
        print(f"label-like strings not parsed, LS{ls}: {n}; sample:", lines)


if __name__ == "__main__":
    main()
