"""Read one PDF into per-page rows: route, quality, cleaned text, positions, markers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf

from atlas.extract.clean import (
    adjournments,
    dehyphenate,
    flatten_ocr,
    nfc,
    running_heads,
    strip_edges,
    tidy_lines,
    time_markers,
)
from atlas.extract.hindi_repair import garble_rate, repair
from atlas.extract.legacy_hindi import Converter, Span, convert_page
from atlas.extract.route import PageStats, quality_score, route_page

GARBLE_THRESHOLD = 0.02  # repair a page when more Hindi words than this carry stray glyphs


@dataclass(frozen=True)
class RawPage:
    number: int  # 1-based
    text: str
    stats: PageStats
    lines: tuple[dict[str, Any], ...]  # text + bbox per line, for positions
    spans: tuple[tuple[Span, ...], ...]  # (font, text) per span, per line


def _image_cover(page: pymupdf.Page) -> float:
    area = page.rect.width * page.rect.height or 1.0
    best = 0.0
    for info in page.get_image_info():
        x0, y0, x1, y1 = info["bbox"]
        best = max(best, max(0.0, x1 - x0) * max(0.0, y1 - y0) / area)
    return round(min(best, 1.0), 3)


def _char_counts(page: pymupdf.Page) -> tuple[int, int]:
    total = invisible = 0
    for span in page.get_texttrace():
        n = len(span.get("chars", ()))
        total += n
        if span.get("type") == 3:
            invisible += n
    return total, invisible


def _lines(
    page: pymupdf.Page,
) -> tuple[tuple[dict[str, Any], ...], tuple[tuple[Span, ...], ...]]:
    """Line texts with boxes, and each line's (font, text) spans for legacy-font conversion."""
    out, spans = [], []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", ()):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                x0, y0, x1, y1 = (round(v, 1) for v in line["bbox"])
                out.append({"text": nfc(text), "x0": x0, "y0": y0, "x1": x1, "y1": y1})
                spans.append(tuple((sp["font"], sp["text"]) for sp in line["spans"]))
    return tuple(out), tuple(spans)


def read_pdf(path: Path) -> list[RawPage]:
    pages = []
    with pymupdf.open(path) as doc:
        for i, page in enumerate(doc, 1):
            total, invisible = _char_counts(page)
            fonts = tuple(sorted({f[3] for f in page.get_fonts()}))
            stats = PageStats(total, invisible, _image_cover(page), fonts)
            lines, spans = _lines(page)
            pages.append(RawPage(i, nfc(page.get_text()), stats, lines, spans))
    return pages


def page_rows(
    path: Path, meta: dict[str, Any], convert: Converter | None = None,
    reocr: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    """One row per page. `meta` carries sitting/file ids from the manifest. With `convert`,
    legacy-font pages are converted to Unicode and routed as `legacy_converted`."""
    raw = read_pdf(path)
    routes = [route_page(p.stats, p.text) for p in raw]
    digital = [p.text for p, r in zip(raw, routes, strict=True) if r == "born_digital"]
    heads = running_heads(digital)
    rows = []
    for page, route in zip(raw, routes, strict=True):
        repaired = False
        if route == "legacy_font" and convert is not None:
            route = "legacy_converted"
            text = tidy_lines(strip_edges(nfc(convert_page(page.spans, convert)), heads))
        elif route == "born_digital":
            text = tidy_lines(dehyphenate(strip_edges(page.text, heads)))
            repaired = garble_rate(text) > GARBLE_THRESHOLD
            text = repair(text) if repaired else text
        elif route == "scan_ocr" and reocr and page.number in reocr:
            route = "scan_reocr"  # Surya re-OCR on Kaggle replaces the old OCR layer
            text = flatten_ocr(nfc(reocr[page.number]))
        elif route == "scan_ocr":
            text = flatten_ocr(page.text)
        else:
            text = tidy_lines(page.text)
        rows.append({
            **meta,
            "page_no": page.number,
            "route": route,
            "hindi_repaired": repaired,
            "quality": quality_score(text, route),
            "chars": page.stats.chars,
            "invisible_chars": page.stats.invisible_chars,
            "image_cover": page.stats.image_cover,
            "fonts": list(page.stats.fonts),
            "text": text,
            "time_markers": time_markers(text),
            "adjournments": adjournments(text),
            "lines": list(page.lines) if route == "born_digital" else [],
        })
    return rows
