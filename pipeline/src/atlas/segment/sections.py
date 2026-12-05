"""Find the parts of a sitting that are not speeches: written answers, papers laid, obituary
references, member lists and other front matter, annexures and tables. Pure functions."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Headings that open a non-speech section, as a heading line (born-digital) or inline (OCR).
SECTION_HEADS: tuple[tuple[str, str], ...] = (
    ("written_answers", (r"WRITTEN\s+ANSWERS?\s+TO\s+(?:STARRED\s+|UNSTARRED\s+)?QUESTIONS?"
                         r"|प्रश्नों\s+के\s+लिखित\s+उत्तर")),
    ("papers_laid", r"PAPERS\s+LAID\s+ON\s+THE\s+TABLE|सभा\s+पटल\s+पर\s+रखे\s+ग[एये]\s+पत्[रन]"),
    ("obituary", r"OBITUARY\s+REFERENCES?|निधन\s+सम्?बन्?ं?धी\s+उल्लेख"),
    ("front_matter", (r"C\s?O\s?N\s?T\s?E\s?N\s?T\s?S|ALPHABETICAL\s+LIST\s+OF\s+MEMBERS"
                      r"|OFFICERS\s+OF\s+(?:THE\s+)?LOK\s+SABHA|COUNCIL\s+OF\s+MINISTERS"
                      r"|PANEL\s+OF\s+CHAIRPERSONS|विषय[- ]?सूची|लोक\s+सभा\s+के\s+पदाधिकारी"
                      r"|सभापति\s+तालिका|मंत्रि-?परिषद")),
    ("annexure", r"ANNEXURE(?:\s*[–-]?\s*[IVX\d]+)?"),
)
# Markers after which speeches resume: a time line or a heading that opens House business.
RESUME = (
    r"\d{1,2}\s?\.\s?\d{2}\s*(?:hrs|hours)\.?"
    r"|ORAL\s+ANSWERS\s+TO\s+QUESTIONS|MATTERS?\s+UNDER\s+RULE\s+377|STATEMENTS?\s+BY\s+MINISTERS?"
    r"|SUBMISSIONS?\s+BY\s+MEMBERS?|CALLING\s+ATTENTION|ZERO\s+HOUR|DEMANDS\s+FOR\s+GRANTS"
    r"|MOTION\s+OF\s+THANKS|GOVERNMENT\s+BILLS?|PRIVATE\s+MEMBERS"
    # Hindi: "अपराह्न 12.03 बजे", oral answers, rule 377 matters, members' submissions.
    r"|(?:पूर्वाह्न|अपराह्न|मध्याह्न|मध्याहन)?\s*\d{1,2}\s?[.:]\s?\d{2}\s*बजे"
    r"|प्रश्नों\s+के\s+मौखिक\s+उत्तर|नियम\s+377\s+के\s+अधीन\s+मामले|सदस्यों\s+द्वारा\s+निवेदन"
)
_KINDS = "|".join(f"(?P<{kind}>{pattern})" for kind, pattern in SECTION_HEADS)
LINE_HEAD = re.compile(rf"^[ \t]*(?:{_KINDS}|(?P<resume>{RESUME}))[ \t.:]*$",
                       re.MULTILINE | re.IGNORECASE)
INLINE_HEAD = re.compile(rf"(?<![a-z,;] )(?:{_KINDS}|(?P<resume>{RESUME}))(?![a-z])",
                         re.IGNORECASE)
# Running heads of scanned 1960s pages say which part of the day a page belongs to.
PAGE_HEAD_WRITTEN = re.compile(r"Written\s+Answers|लिखित\s+उत्तर", re.IGNORECASE)
PAGE_HEAD_PAPERS = re.compile(r"Papers\s+laid|सभा\s+पटल\s+पर\s+रखे", re.IGNORECASE)
PAGE_HEAD_CHARS = 90

_TABLE_LINE = re.compile(r"^[\s\d.,:;%()₹/\-–*#|]*$|^.{0,40}(?:\s+[\d.,%()\-]+){2,}\s*$")
MIN_TABLE_LINES = 4


@dataclass(frozen=True)
class Boundary:
    offset: int
    kind: str  # a SECTION_HEADS kind, or "speech" where speeches resume
    heading: str


def _kind(match: re.Match[str]) -> str:
    return next((k for k, _ in SECTION_HEADS if match.group(k)), "speech")


def heading_boundaries(text: str, inline: bool) -> list[Boundary]:
    pattern = INLINE_HEAD if inline else LINE_HEAD
    return [Boundary(m.start(), _kind(m), " ".join(m.group(0).split()))
            for m in pattern.finditer(text)]


def page_boundaries(text: str, page_starts: tuple[int, ...]) -> list[Boundary]:
    """Scanned pages: the running head at the top says written answers or not."""
    out = []
    ends = (*page_starts[1:], len(text))
    for start, end in zip(page_starts, ends, strict=True):
        head = text[start:min(start + PAGE_HEAD_CHARS, end)]
        if PAGE_HEAD_WRITTEN.search(head):
            out.append(Boundary(start, "written_answers", "Written Answers (page head)"))
        elif PAGE_HEAD_PAPERS.search(head):
            out.append(Boundary(start, "papers_laid", "Papers laid (page head)"))
        else:
            out.append(Boundary(start, "speech", "page head"))
    return out


def table_spans(text: str) -> list[tuple[int, int]]:
    """Runs of at least MIN_TABLE_LINES numeric lines (born-digital layout only)."""
    spans, run_start, run_len, pos = [], None, 0, 0
    for line in text.splitlines(keepends=True):
        numeric = bool(line.strip()) and bool(_TABLE_LINE.match(line.rstrip("\n")))
        if numeric:
            run_start = pos if run_start is None else run_start
            run_len += 1
        elif line.strip():
            if run_len >= MIN_TABLE_LINES:
                spans.append((run_start, pos))
            run_start, run_len = None, 0
        pos += len(line)
    if run_len >= MIN_TABLE_LINES:
        spans.append((run_start, pos))
    return spans
