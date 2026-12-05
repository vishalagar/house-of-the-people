"""Text clean-up shared by every route: NFC, header/footer stripping, dehyphenation,
time markers and adjournment lines. Pure functions."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

EDGE_LINES = 4  # lines at the top and bottom of a page checked for running heads
_DIGITS = re.compile(r"\d+")
_PAGE_NO = re.compile(r"^\s*[\divxlc]{1,5}\s*$", re.IGNORECASE)
_HYPHEN_BREAK = re.compile(r"(\w)[-‐]\n\s*([a-z])")
TIME_MARKER = re.compile(
    r"\b(?P<h>[01]?\d|2[0-3])\s*[.:]\s*(?P<m>[0-5]\d)\s*(?:hrs|hours|बजे)\b\.?", re.IGNORECASE
)
ADJOURNMENT = re.compile(
    r"(?:The\s+Lok\s+Sabha\s+(?:then\s+)?(?:adjourned|re-?assembled)[^\n]*"
    r"|House\s+stands\s+adjourned[^\n]*"
    r"|लोक\s*सभा\s*(?:तत्पश्चात्|पुनः)[^\n]*)",
    re.IGNORECASE,
)


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text).replace("\u00ad", "")  # soft hyphen


def _edge_key(line: str) -> str:
    return _DIGITS.sub("#", " ".join(line.split())).lower()


def _edges(lines: list[str]) -> list[str]:
    body = [ln for ln in lines if ln.strip()]
    return body[:EDGE_LINES] + body[-EDGE_LINES:]


def running_heads(pages: Sequence[str], min_share: float = 0.3) -> frozenset[str]:
    """Edge lines (digits masked) repeated on at least `min_share` of a sitting's pages."""
    if len(pages) < 3:
        return frozenset()
    counts = Counter(k for p in pages for k in {_edge_key(ln) for ln in _edges(p.splitlines())})
    floor = max(2, int(min_share * len(pages)))
    return frozenset(k for k, c in counts.items() if c >= floor and k.strip("# "))


def strip_edges(page: str, heads: frozenset[str]) -> str:
    """Drop running heads and bare page numbers from the top and bottom lines of a page."""
    lines = page.splitlines()
    idx = [i for i, ln in enumerate(lines) if ln.strip()]
    edge = set(idx[:EDGE_LINES] + idx[-EDGE_LINES:])
    kept = [
        ln for i, ln in enumerate(lines)
        if not (i in edge and (_edge_key(ln) in heads or _PAGE_NO.match(ln)))
    ]
    return "\n".join(kept)


def dehyphenate(text: str) -> str:
    """Join words split across lines: 'recom-\\nmendation' -> 'recommendation'."""
    return _HYPHEN_BREAK.sub(r"\1\2", text)


def tidy_lines(text: str) -> str:
    """Trim trailing spaces and collapse runs of blank lines."""
    lines = [ln.rstrip() for ln in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def flatten_ocr(text: str) -> str:
    """OCR layers put one word per line; keep only the word order."""
    return " ".join(dehyphenate(text).split())


def time_markers(text: str) -> list[str]:
    return [f"{int(m['h']):02d}:{m['m']}" for m in TIME_MARKER.finditer(text)]


def adjournments(text: str) -> list[str]:
    return [" ".join(m.group(0).split())[:160] for m in ADJOURNMENT.finditer(text)]
