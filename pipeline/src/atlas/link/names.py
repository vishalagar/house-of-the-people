"""Name keys for matching speaker labels to roster names, in English or Devanagari.

Both sides are reduced to a rough phonetic key: lower case, honorifics dropped, Devanagari
romanised, vowel length and common spelling variants folded ("Shrimati"/"Smt", "aa"/"a",
"w"/"v", "ee"/"i").
"""

from __future__ import annotations

import re
import unicodedata

HONORIFIC = re.compile(
    r"^(?:shri|shrimati|smt|sri|shree|kumari|kum|dr|prof|sardar|ch|capt|col|gen|maj|adv|"
    r"kunwar|kunvar|sadhvi|yogi|swami|pandit|acharya|maulana|baba|raja|rani|thakur|begum|"
    r"syed|hafiz|bakshi|seth|mohd|sari|shrl|sbri|shiri|shir|mr|mrs|ms)\.?\s+",
)
# Devanagari -> Latin, consonants with an inherent "a" that a following sign replaces.
_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j",
    "झ": "jh", "ञ": "n", "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t",
    "थ": "th", "द": "d", "ध": "dh", "न": "n", "प": "p", "फ": "ph", "ब": "b", "भ": "bh",
    "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s",
    "ह": "h", "ळ": "l",
}  # a nukta after a consonant is skipped: क़ reads as k, ज़ as j
_VOWELS = dict(zip("अआइईउऊऋएऐओऔ", ["a", "a", "i", "i", "u", "u", "ri", "e", "ai", "o", "au"],
                   strict=True))
_SIGNS = dict(zip("ािीुूृेैोौॉ", ["a", "i", "i", "u", "u", "ri", "e", "ai", "o", "au", "o"],
                  strict=True))
_HINDI_HONORIFIC = re.compile(r"^(?:श्रीमती|श्री|डॉ\.?|प्रो\.?|कुमारी|साध्वी|कुंवर|योगी|सुश्री)\s*")
_DEVA_RE = re.compile("[\u0900-\u097F]")
_HALANT, _NUKTA, _ANUSVARA, _CANDRA = "्", "़", "ं", "ँ"
_FOLD = (("aa", "a"), ("ee", "i"), ("ii", "i"), ("oo", "u"), ("uu", "u"), ("w", "v"),
         ("ph", "f"), ("z", "j"), ("q", "k"), ("y", "i"), ("sh", "s"), ("th", "t"), ("dh", "d"),
         ("bh", "b"), ("kh", "k"), ("gh", "g"), ("chh", "ch"), ("ng", "n"), ("nh", "n"))


# English initials spelled in Devanagari: "एम." is M., "के." is K.
_INITIALS = {
    "ए": "a", "बी": "b", "सी": "c", "डी": "d", "ई": "e", "एफ": "f", "जी": "g", "एच": "h",
    "आई": "i", "जे": "j", "के": "k", "एल": "l", "एम": "m", "एन": "n", "ओ": "o", "पी": "p",
    "क्यू": "q", "आर": "r", "एस": "s", "टी": "t", "यू": "u", "वी": "v", "डब्ल्यू": "w",
}


def romanise(text: str) -> str:
    """Rough Devanagari romanisation with final-schwa deletion ("राम कृपाल" -> "ram kripal")."""
    out: list[str] = []
    for word in text.replace(".", ". ").split():
        if word.endswith(".") and word[:-1] in _INITIALS:
            out.append(_INITIALS[word[:-1]])
            continue
        chars, latin = list(unicodedata.normalize("NFC", word)), []
        for i, ch in enumerate(chars):
            nxt = chars[i + 1] if i + 1 < len(chars) else ""
            if ch in "डढ" and nxt == _NUKTA:  # flapped ड़ ढ़ read as r, rh
                latin.append("r" if ch == "ड" else "rh")
                after = chars[i + 2] if i + 2 < len(chars) else ""
                if after in _CONS or after in _VOWELS or after in (_ANUSVARA, _CANDRA):
                    latin.append("a")
            elif ch in _CONS:
                latin.append(_CONS[ch])
                if nxt in _CONS or nxt in _VOWELS or nxt in (_ANUSVARA, _CANDRA):
                    latin.append("a")
            elif ch in _VOWELS:
                latin.append(_VOWELS[ch])
            elif ch in _SIGNS:
                latin.append(_SIGNS[ch])
            elif ch in (_ANUSVARA, _CANDRA):
                latin.append("n")
            elif ch == _NUKTA:
                prev = chars[i - 1] if i else ""
                if prev not in "डढ" and (nxt in _CONS or nxt in _VOWELS
                                         or nxt in (_ANUSVARA, _CANDRA)):
                    latin.append("a")
            elif ch.isascii() and ch.isalnum():
                latin.append(ch)
        out.append("".join(latin))
    return " ".join(out)


def name_key(raw: str) -> str:
    """Comparable key: romanised, lower case, no honorifics or punctuation, spellings folded."""
    if _DEVA_RE.search(raw):
        s = raw.strip()
        while (stripped := _HINDI_HONORIFIC.sub("", s)) != s:
            s = stripped
        s = romanise(s)
    else:
        s = raw
    s = re.sub(r"[^a-z ]", " ", s.lower().replace(".", ". "))
    s = " ".join(s.split())
    while (stripped := HONORIFIC.sub("", s + " ").strip()) != s:
        s = stripped
    for a, b in _FOLD:
        s = s.replace(a, b)
    return s


def initials_of(key: str) -> tuple[str, str]:
    """('sm', 'banerje') from 's m banerje': leading initials and the last word."""
    parts = key.split()
    return "".join(p[0] for p in parts[:-1]), parts[-1] if parts else ""
