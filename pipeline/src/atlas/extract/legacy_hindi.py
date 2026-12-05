"""Convert text set in legacy (pre-Unicode) Devanagari fonts to Unicode, span by span.

The converter itself is indic2unicode (GPLv3), fetched by scripts/fetch_indic2unicode.py into
data/vendor/ and never committed. Without it, legacy pages stay routed as `legacy_font`.
"""

from __future__ import annotations

import importlib
import logging
import sys
from collections.abc import Callable, Sequence
from itertools import groupby
from pathlib import Path

from atlas.extract.route import LEGACY_FONTS

log = logging.getLogger(__name__)

Converter = Callable[[str], str]
Span = tuple[str, str]  # (font name, text)


def load_converter(vendor_dir: Path) -> Converter | None:
    """The Aryan2 converter from data/vendor/indic2unicode, or None if it is not installed."""
    if not (vendor_dir / "indic2unicode" / "fonts" / "aryan2.py").exists():
        return None
    if str(vendor_dir) not in sys.path:
        sys.path.insert(0, str(vendor_dir))
    try:
        module = importlib.import_module("indic2unicode.fonts.aryan2")
        converter = module.Aryan2()
    except Exception as exc:  # noqa: BLE001 - optional tool: fall back to flagging pages
        log.warning("legacy Hindi converter unavailable: %s", exc)
        return None
    logging.getLogger("Aryan2").setLevel(logging.WARNING)
    return converter.to_unicode


def is_legacy(font: str) -> bool:
    return bool(LEGACY_FONTS.search(font))


def convert_line(spans: Sequence[Span], convert: Converter) -> str:
    """Join a line's spans, converting runs of legacy-font spans and keeping the rest."""
    parts = []
    for legacy, run in groupby(spans, key=lambda s: is_legacy(s[0])):
        text = "".join(t for _, t in run)
        parts.append(convert(text) if legacy else text)
    return "".join(parts)


def convert_page(lines: Sequence[Sequence[Span]], convert: Converter) -> str:
    return "\n".join(convert_line(spans, convert) for spans in lines)
