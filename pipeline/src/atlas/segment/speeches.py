"""Split one file's pages into speeches. Pure: takes page rows, returns speech rows."""

from __future__ import annotations

import bisect
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from atlas.extract.route import devanagari_share
from atlas.segment.speakers import SpeakerTurn, find_turns, normalise_name

USABLE = ("born_digital", "scan_ocr")
_HEADING = re.compile(r"^[ \t]*([A-Z][A-Z0-9 ,'’&()\-–/.:]{8,120}[A-Z0-9)’'.])[ \t]*$", re.MULTILINE)
_TIME_LINE = re.compile(r"^\s*\d{1,2}\.\d{2}\s*(?:hrs|hours)\.?\s*$", re.IGNORECASE | re.MULTILINE)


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
    inline = sum(p["route"] == "scan_ocr" for p in usable) > len(usable) / 2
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


def split_speeches(
    pages: Sequence[dict[str, Any]], meta: dict[str, Any]
) -> tuple[list[dict[str, Any]], int, int]:
    """Returns (speech rows, chars inside speeches incl. labels, usable chars)."""
    st = join_pages(pages)
    turns = find_turns(st.text, inline=st.inline)
    rows, covered = [], 0
    for seq, turn in enumerate(turns, 1):
        end = turns[seq].label_start if seq < len(turns) else len(st.text)
        body = speech_text(st.text[turn.start:end])
        covered += len("".join(st.text[turn.label_start:end].split()))
        rows.append(_row(meta, seq, turn, body, st, end))
    usable = len("".join(st.text.split()))
    return rows, covered, usable
