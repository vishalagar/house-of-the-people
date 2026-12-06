"""Split one file's pages into speeches. Pure: takes page rows, returns speech rows."""

from __future__ import annotations

import bisect
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from atlas.extract.route import devanagari_share
from atlas.segment.sections import heading_boundaries, page_boundaries, table_spans
from atlas.segment.speakers import SpeakerTurn, find_turns, normalise_name

USABLE = ("born_digital", "scan_ocr", "scan_reocr", "legacy_converted")
_HEADING = re.compile(r"^[ \t]*([A-Z][A-Z0-9 ,'’&()\-–/.:]{8,120}[A-Z0-9)’'.])[ \t]*$", re.MULTILINE)
_TIME_LINE = re.compile(
    r"^\s*(?:(?:पूर्वाह्न|अपराह्न|मध्याह्न|मध्याहन)\s*)?\d{1,2}\.\d{2}\s*(?:hrs|hours|बजे)\.?\s*$",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass(frozen=True)
class SittingText:
    text: str
    page_starts: tuple[int, ...]  # char offset where each page begins
    page_numbers: tuple[int, ...]
    inline: bool  # OCR text flattened to one line per page


def join_pages(pages: Sequence[dict[str, Any]]) -> SittingText:
    """Usable pages of one file, in order, as one string with page offsets."""
    usable = [p for p in sorted(pages, key=lambda p: p["page_no"]) if p["route"] in USABLE]
    parts, starts, numbers, pos = [], [], [], 0
    for page in usable:
        starts.append(pos)
        numbers.append(page["page_no"])
        parts.append(page["text"])
        pos += len(page["text"]) + 1
    inline = sum(p["route"] in ("scan_ocr", "scan_reocr") for p in usable) > len(usable) / 2
    return SittingText("\n".join(parts), tuple(starts), tuple(numbers), inline)


def page_at(st: SittingText, offset: int) -> int:
    i = bisect.bisect_right(st.page_starts, offset) - 1
    return st.page_numbers[max(i, 0)] if st.page_numbers else 0


def last_heading(text: str, before: int) -> str | None:
    """Closest all-caps heading line above a label (born-digital layout only)."""
    window = text[max(0, before - 4000):before]
    heads = [h for h in _HEADING.findall(window) if not _TIME_LINE.match(h) and " " in h.strip()]
    return " ".join(heads[-1].split()) if heads else None


def speech_text(text: str) -> str:
    return " ".join(_TIME_LINE.sub(" ", text).split())


def _row(meta: dict[str, Any], seq: int, turn: SpeakerTurn, body: str, st: SittingText,
         end: int) -> dict[str, Any]:
    return {
        **meta,
        "speech_id": f"{meta['sitting_id']}-{meta['file_id'][:8]}-{seq:04d}",
        "seq": seq,
        "speaker_raw": turn.speaker_raw,
        "speaker_norm": normalise_name(turn.minister_name or turn.speaker_raw),
        "role": turn.role,
        "constituency": turn.constituency,
        "minister_name": turn.minister_name,
        "language": "hi" if devanagari_share(body) > 0.5 else "en",
        "text": body,
        "word_count": len(body.split()),
        "debate_title": None if st.inline else last_heading(st.text, turn.label_start),
        "page_start": page_at(st, turn.label_start),
        "page_end": page_at(st, max(turn.label_start, end - 1)),
    }


def _section_row(meta: dict[str, Any], seq: int, kind: str, heading: str, raw: str,
                 st: SittingText, start: int, end: int) -> dict[str, Any]:
    body = speech_text(raw)
    return {
        **meta,
        "section_id": f"{meta['sitting_id']}-{meta['file_id'][:8]}-s{seq:04d}",
        "seq": seq,
        "kind": kind,
        "heading": heading,
        "text": body,
        "word_count": len(body.split()),
        "page_start": page_at(st, start),
        "page_end": page_at(st, max(start, end - 1)),
    }


def _events(st: SittingText) -> list[tuple[int, int, Any]]:
    """Speaker turns and section boundaries in text order (boundaries first on ties)."""
    events: list[tuple[int, int, Any]] = [(t.label_start, 1, t)
                                          for t in find_turns(st.text, inline=st.inline)]
    bounds = heading_boundaries(st.text, st.inline)
    if st.inline:
        bounds += page_boundaries(st.text, st.page_starts)
    events += [(b.offset, 0, b) for b in bounds]
    return sorted(events, key=lambda e: (e[0], e[1]))


def _cut_tables(raw: str, inline: bool) -> tuple[str, list[str]]:
    """Remove numeric table blocks from a born-digital speech; return (speech, tables)."""
    if inline:
        return raw, []
    spans = table_spans(raw)
    kept, last = [], 0
    for a, b in spans:
        kept.append(raw[last:a])
        last = b
    kept.append(raw[last:])
    return "".join(kept), [raw[a:b] for a, b in spans]


@dataclass
class _Cursor:
    kind: str = "front_matter"  # current mode: "speech" or a section kind
    heading: str = "before first speaker"
    start: int = 0
    turn: SpeakerTurn | None = None


def split_sitting(
    pages: Sequence[dict[str, Any]], meta: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Speech rows and non-speech section rows for one file."""
    st = join_pages(pages)
    speeches: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    cur = _Cursor()

    def close(end: int) -> None:
        if cur.kind == "speech" and cur.turn is not None:
            body, tables = _cut_tables(st.text[cur.turn.start:end], st.inline)
            speeches.append(_row(meta, len(speeches) + 1, cur.turn, speech_text(body), st, end))
            for table in tables:
                sections.append(_section_row(meta, len(sections) + 1, "table", "table in speech",
                                             table, st, cur.start, end))
        elif speech_text(st.text[cur.start:end]):  # skip blocks that are only a time line
            kind = "unattributed" if cur.kind == "speech" else cur.kind
            sections.append(_section_row(meta, len(sections) + 1, kind, cur.heading,
                                         st.text[cur.start:end], st, cur.start, end))

    for offset, _, event in _events(st):
        if isinstance(event, SpeakerTurn):
            if cur.kind == "speech" or cur.kind == "front_matter":
                close(offset)
                cur.kind, cur.start, cur.turn = "speech", offset, event
        elif event.kind != "speech" and event.kind != cur.kind:
            close(offset)
            cur.kind, cur.heading, cur.start, cur.turn = event.kind, event.heading, offset, None
        elif event.kind == "speech" and cur.kind not in ("speech",):
            close(offset)
            cur.kind, cur.heading, cur.start, cur.turn = "speech", event.heading, offset, None
    close(len(st.text))
    return speeches, sections


def coverage(speeches: Sequence[dict[str, Any]], sections: Sequence[dict[str, Any]]
             ) -> dict[str, int]:
    """Characters (no whitespace) per kind; "speech" for speech text."""
    out: dict[str, int] = {"speech": sum(len("".join(r["text"].split())) for r in speeches)}
    for r in sections:
        out[r["kind"]] = out.get(r["kind"], 0) + len("".join(r["text"].split()))
    return out
