"""Decide how each page's text should be read: born-digital, scanned with an OCR layer,
scanned without text, or a legacy (non-Unicode) Hindi font. Pure functions on page stats."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Pre-Unicode Devanagari fonts seen in Lok Sabha PDFs: text extracts as Latin mojibake.
LEGACY_FONTS = re.compile(r"aryan|dv-?tt|dvb|kruti|chanakya|shusha|surekh|krishna|walkman", re.IGNORECASE)

# Frequent English words (function words + House vocabulary) for a dictionary hit rate.
COMMON_WORDS = frozenset(
    """
    the of and to in a is that for it as was with be by on not he i this are or his from at
    which but have an they you were her she there their one all we been has would will can if
    more when who no so what out up into them some could time these two may then do first any my
    now such like our over only also very after did many before must through back years where
    much your way well should because each just those people how too little state good make
    world still own see men work long get here between both life being under never day same
    another know while last might us great old year off come since against go came right used
    take three sir hon member members minister speaker house government question questions bill
    motion shall shri madam deputy chairman lok sabha act states india indian national report
    section clause amendment committee whether pleased reply answer statement table laid matter
    matters other said say about than its am upon therefore however hon'ble country public order
    point please told already given number per cent crore lakh rupees
    """.split()  # noqa: SIM905
)
# Frequent Hindi words, for the same hit rate on Devanagari text.
COMMON_HINDI = frozenset(
    """
    है के में की और का को से यह कि ने पर भी हैं नहीं लिए इस एक हम हो तो जो कर कहा गया सरकार
    सदस्य माननीय अध्यक्ष मंत्री प्रश्न सभा लोक देश भारत राज्य किया करने साथ बात आप मैं हमारे
    इसके उनके द्वारा जी श्री महोदय बहुत तक या अपने अब सकता रहा रही रहे होता होती गई गए दिया
    दी उत्तर सदन विधेयक प्रस्ताव कार्य योजना
    """.split()  # noqa: SIM905
)
_HINDI_TOKEN = re.compile("\\S*[\\u0900-\\u097F]\\S*")
_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")
_DEVANAGARI = re.compile("[\u0900-\u097F]")
_LATIN1_HIGH = re.compile("[\u00C0-\u00FF]")


@dataclass(frozen=True)
class PageStats:
    chars: int  # visible + invisible text characters
    invisible_chars: int  # render mode 3 (OCR layer under a scan)
    image_cover: float  # largest image area / page area
    fonts: tuple[str, ...]


def dictionary_hit_rate(text: str) -> float:
    """Share of Latin-script tokens that are common English words (0..1)."""
    words = [w.lower().strip("'’-") for w in _WORD.findall(text)]
    return sum(w in COMMON_WORDS for w in words) / len(words) if words else 0.0


def hindi_hit_rate(text: str) -> float:
    """Share of Devanagari tokens that are common Hindi words (0..1)."""
    words = [w.strip("।,.;:!?()\"'“”") for w in _HINDI_TOKEN.findall(text)]
    return sum(w in COMMON_HINDI for w in words) / len(words) if words else 0.0


def devanagari_share(text: str) -> float:
    """Share of script characters that are Devanagari (vowel signs count as script)."""
    deva = len(_DEVANAGARI.findall(text))
    other = sum(ch.isalpha() and not _DEVANAGARI.match(ch) for ch in text)
    return deva / (deva + other) if deva + other else 0.0


def legacy_font_share(text: str, fonts: tuple[str, ...]) -> float:
    """Share of letters that look like legacy-font mojibake (Latin-1 high range)."""
    if not any(LEGACY_FONTS.search(f) for f in fonts):
        return 0.0
    letters = sum(ch.isalpha() for ch in text)
    return len(_LATIN1_HIGH.findall(text)) / letters if letters else 0.0


def route_page(stats: PageStats, text: str) -> str:
    """born_digital | scan_ocr | scan_no_text | legacy_font | empty."""
    scanned = stats.image_cover >= 0.6
    if stats.chars < 20:
        return "scan_no_text" if scanned else "empty"
    if scanned and stats.invisible_chars >= 0.5 * stats.chars:
        return "scan_ocr"
    if legacy_font_share(text, stats.fonts) >= 0.15:
        return "legacy_font"
    return "scan_ocr" if scanned else "born_digital"


def quality_score(text: str, route: str) -> float:
    """Rough 0..1 readability: dictionary hit rate for English, script share for Hindi.

    Clean English parliamentary prose scores about 0.5 and clean Hindi about 0.4; noisy OCR or
    garbled glyphs fall well below.
    """
    if route in ("empty", "scan_no_text", "legacy_font"):
        return 0.0
    if devanagari_share(text) > 0.5:
        return round(hindi_hit_rate(text), 3)
    return round(dictionary_hit_rate(text), 3)
