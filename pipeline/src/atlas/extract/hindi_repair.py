"""Repair Hindi text from PDFs whose embedded Devanagari font maps conjunct glyphs to stray
Latin code points ("®ी" for श्री, "ÿĳŌ" for प्रश्नों) and stores the i-matra before its
consonant ("िहÆदी" for हिन्दी). The table was read off the Lok Sabha Hindi debates by
comparing garbled words with their known spelling; unknown glyphs are left as they are.
"""

from __future__ import annotations

import re

# Stray glyph -> Devanagari. Longest keys are replaced first.
GLYPHS: dict[str, str] = {
    "®": "श्र", "ÿ": "प्र", "ĳ": "श्न", "²": "ज्ञ", "°": "त्त", "Ĭ": "द्व", "ý": "त्र",
    "ķ": "ष्ठ", "Ĺ": "ह्न", "±": "क्ष", "Ó": "व्", "Ô": "श्", "Ö": "स्", "Æ": "न्",
    "Å": "ध्", "Â": "त्", "´": "ख्", "Ð": "ल्", "µ": "ग्", "¤": "ें", "ì": "ी",
    "Ō": "ों", "é": "ीं", "ò": "ु", "§": "ैं", "å": "रि", "³": "क्", "ó": "ू", "ł": "रू",
    "Ł": "रु", "ů": "ट्र", "Õ": "ष्", "º": "ज्", "Ì": "म्", "ú": "ग्र", "ī": "द्य", "ĉ": "क्त",
    "þ": "द्र", "ĵ": "श्व", "Ħ": "द्ध",
}
REPH = "ª"  # र् drawn after the syllable it precedes
_DEVA = "ऀ-ॿ"
_KNOWN = re.escape("".join(GLYPHS) + REPH)
# A token to repair has Devanagari, or is made only of known glyphs ("ÿĳŌ" = प्रश्नों).
_TOKEN = re.compile(rf"\S*[{_DEVA}]\S*|(?<!\S)[{_KNOWN}]{{2,}}(?=[\s.,;:!?)]|$)")
_GLYPH = re.compile("|".join(sorted(map(re.escape, GLYPHS), key=len, reverse=True)))
# i-matra written before a consonant cluster (consonant, optional halant + consonant).
_I_FIRST = re.compile("ि((?:[क-हक़-य़]्)*[क-हक़-य़]़?)")
# reph written after the syllable it belongs to: "पूवाª" -> "पूर्वा".
_REPH_AFTER = re.compile(f"([\u0915-\u0939]\u093c?[\u093e-\u094c]?){REPH}")
_FOREIGN = re.compile(rf"[^\s{_DEVA}\d.,;:!?'\"“”‘’()\[\]\-–—/%*…|]")


def _repair_token(tok: str) -> str:
    tok = _GLYPH.sub(lambda m: GLYPHS[m.group(0)], tok)
    tok = _I_FIRST.sub(lambda m: m.group(1) + "\u093f", tok)
    return _REPH_AFTER.sub(lambda m: "र्" + m.group(1), tok)


def repair(text: str) -> str:
    """Repair every whitespace token that contains Devanagari; leave other text alone."""
    return _TOKEN.sub(lambda m: _repair_token(m.group(0)), text)


def garble_rate(text: str) -> float:
    """Share of Devanagari tokens that still contain a stray non-Devanagari letter."""
    toks = _TOKEN.findall(text)
    return sum(bool(_FOREIGN.search(t)) for t in toks) / len(toks) if toks else 0.0
