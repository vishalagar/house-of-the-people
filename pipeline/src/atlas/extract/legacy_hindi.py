"""Convert text set in legacy (pre-Unicode) Devanagari fonts to Unicode, span by span.

The converter itself is indic2unicode (GPLv3), fetched by scripts/fetch_indic2unicode.py into
$ATLAS_DATA_DIR/vendor/ and never committed. It runs locally as a separate process and only
with `atlas extract --convert-legacy-hindi`; otherwise pages stay routed as `legacy_font`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable, Sequence
from itertools import groupby
from pathlib import Path

from atlas.extract.route import LEGACY_FONTS

Converter = Callable[[str], str]
Span = tuple[str, str]  # (font name, text)


RUNNER = Path(__file__).resolve().parents[3] / "scripts" / "indic2unicode_runner.py"


class ConverterMissing(RuntimeError):
    pass


class ExternalConverter:
    """indic2unicode run as a separate process (line protocol), so GPL code is never imported."""

    def __init__(self, vendor_dir: Path) -> None:
        if not (vendor_dir / "indic2unicode" / "fonts" / "aryan2.py").exists():
            raise ConverterMissing(
                f"indic2unicode is not installed in {vendor_dir}. Run "
                "`uv run --extra hindi python scripts/fetch_indic2unicode.py` from pipeline/ "
                "(GPLv3, installed locally, not distributed).")
        self._proc = subprocess.Popen(  # our runner script, fixed arguments
            [sys.executable, str(RUNNER), str(vendor_dir)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def __call__(self, text: str) -> str:
        if self._proc.poll() is not None or not self._proc.stdin or not self._proc.stdout:
            raise ConverterMissing("indic2unicode runner exited")
        self._proc.stdin.write(json.dumps(text, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        if not line:
            raise ConverterMissing("indic2unicode runner gave no answer")
        return json.loads(line)

    def close(self) -> None:
        if self._proc.stdin:
            self._proc.stdin.close()
        self._proc.wait(timeout=30)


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
