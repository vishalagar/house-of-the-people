"""Find speaker lines in Lok Sabha transcripts and normalise speaker names.

Speaker lines look like "SHRI A.B. SINGH (Patna):", "HON. SPEAKER:", "THE MINISTER OF FINANCE
(SHRI X):", 1960s title case "Shri Nath Pai (Rajapur):", OCR slips such as "Sari Tyagi:", or
Devanagari forms such as "श्री राम कृपाल यादव :". Matching to MPs happens in atlas.link.

`inline=True` is for OCR layers flattened to one line: labels may start mid-string.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_HON_WORDS = (
    "SHRI", "SHRIMATI", "SMT.", "SMT", "KUMARI", "KUM.", "DR.", "DR", "PROF.", "SARDAR", "CH.",
    "CAPT.", "COL.", "GEN.", "MAJ.", "ADV.", "KUNWAR", "KUNVAR", "SADHVI", "YOGI", "SWAMI",
    "PANDIT", "ACHARYA", "MAULANA", "BABA", "RAJKUMARI", "RAO", "SHREE", "SRI", "SHRl",
    "HAFIZ", "BAKSHI", "RAJA", "RANI", "THAKUR", "BEGUM", "SYED", "MAHARAJKUMAR",
    "SARI", "SHRL", "SBRI", "SHIRI", "SHIR", "SHRJ",  # misreads and typos of Shri
    "SHRIMATD", "SHRIMAT", "SBRIMATI",  # and of Shrimati
)
_HON = "|".join(
    re.escape(v) for w in _HON_WORDS for v in {w, w.capitalize()}
)
HONORIFICS = rf"(?:{_HON}|श्रीमती|श्रीमिी|श्री|डॉ\.?|कुमारी|प्रो\.?|साध्वी|कुंवर|योगी)"
CHAIR = (
    r"(?i:(?:MR[.,]?\s*|MADAM\s+|HON[.,]\s*|HON\s+|HON'BLE\s+)(?:DEPUTY[- ]?)?SPEAKER"
    r"|MR\.?\s+DEPUTY[- ]?SPEAKER"
    r"|(?:MR[.,]?|HON[.,]?|MADAM)\s+CHAIR?(?:MAN|PERSON)|SECRETARY[- ]GENERAL"
    r"|SOME\s+HON(?:[.,]|OURABLE)?\s+MEMBERS|AN\s+HON(?:[.,]|OURABLE)?\s+MEMBER)"
    r"|माननीय\s+अध्यक्ष|अध्यक्ष\s+महोदय|अध्यक्ष\s+महोदया|उपाध्यक्ष\s+महोदय|सभापति\s+महोदय"
    r"|माननीय\s+सभापति|कुछ\s+माननीय\s+सदस्य"
    # Hindi PDFs often lose conjunct glyphs: "माननीय अPयQ" (अध्यक्ष), "सभापित" (सभापति).
    r"|माननीय\s+(?:अ|उपा)[^\s:]{1,5}य[^\s:]{0,3}(?:\s+महोदया?)?|माननीय\s+सभाप[^\s:]{1,3}"
    r"|सभाप[^\s:]{1,3}\s+महोदय|माननीय\s+उपाध्यक्ष"
    r"|माननीय\s+(?:अ|उपा)[^\s:]{1,5}य[^\s:]{0,3}\s+महोदया?"
)
# Ministerial titles: capitalised words plus a few connectors, possibly over line breaks.
# Case-sensitive on purpose so ordinary prose ("The Minister of X said that ...") stops it.
# Short lowercase words cover connectors and their OCR misreads ("ang", "tn", "ef").
_MIN_WORD = r"(?:[‘'_]?[A-Z][A-Za-z'’\-]*\.?|[a-z]{1,3}\.?|with|&|_)"
MINISTER = (
    r"(?:THE|The)\s+(?:(?:PRIME|Prime)\s+(?:MINISTER|Minister)"
    r"|(?:(?:DEPUTY|Deputy)\s+)?(?:MINISTER|Minister))"
    rf"(?:(?:[ \t,.]*\n[ \t]*|[ \t,.]+){_MIN_WORD}(?![A-Za-z])){{0,30}}?"
)
_DEVA = "\u0900-\u097F"
# Up to 7 capitalised tokens. OCR may read an initial's dot as a comma ("S. M, Banerjee")
# or the initial itself as a digit or symbol ("8. M. Banerjee", "A. §. Saigal"),
# a stray bracket may follow a word ("Hari Vishnu) Kamath"), a bracket can be part of the
# name before the constituency ("DR. RATNA DE (NAG) (HOOGHLY)"), and a long name may wrap
# onto one more line ("SHRI ... RAO\nSINGH:").
# A name never contains another honorific: "Shri D. C. Sharma. Sbrimati Savitri Nigam:" is two
# labels run together, not one name.
_NOT_HON = r"(?!(?:Shri|Shrimati|Sbrimati|Shrl|Sbri|Sari|Smt|Dr|Mr|SHRI|SHRIMATI|DR)\b)"
NAME = (
    rf"(?:{_NOT_HON}(?:[A-Z{_DEVA}][\w.'’\-{_DEVA}]*\)?(?:(?<=\b[A-Z]),)?\.?|[0-9©§][.,])[ \t]*){{1,7}}"
    r"(?:\n[ \t]*(?:[A-Z][A-Z.'’\-]*[ \t]*){1,3}(?=[(:：]))?"
    r"(?:\([^()\n:]{1,20}\)[ \t]*(?=\())?"
)
PAREN = r"\((?P<{g}>[^()\n:]{{2,80}}(?:\n[^()\n:]{{1,60}})?)\)"

_LABEL = (
    rf"(?P<who>(?:{CHAIR})|(?:{MINISTER})(?:\s*\([A-Z&]{{2,10}}\))?"
    rf"(?:\s*{PAREN.format(g='minister_name')})?"
    rf"|(?:{HONORIFICS})(?:\s+|(?<=\.)(?=[A-Z])){NAME})"
    rf"\s*(?:{PAREN.format(g='constituency')})?\s*[:：]\s*"
)
# A leading asterisk (or its private-use glyph) marks translated or laid-on-the-table speeches.
SPEAKER_LINE = re.compile(rf"^[ \t]*[*\uf02a\u2217]?[ \t]*{_LABEL}", re.MULTILINE)
SPEAKER_INLINE = re.compile(rf"(?:^|(?<=[\s.?!;”“‘\"\]]))(?<![\w]){_LABEL}")


@dataclass(frozen=True)
class SpeakerTurn:
    speaker_raw: str
    role: str  # chair | officer | interjection | minister | member
    constituency: str | None
    minister_name: str | None
    label_start: int  # char offset of the speaker label
    start: int  # char offset of the speech text


def classify(who: str) -> str:
    """chair | officer | interjection | minister | member."""
    if re.fullmatch(r"(?i)SECRETARY[- ]GENERAL", who.strip()):
        return "officer"
    if re.fullmatch(r"(?i)(?:SOME|AN)\s+HON(?:[.,]|OURABLE)?\s+MEMBERS?|कुछ\s+माननीय\s+सदस्य",
                    who.strip()):
        return "interjection"
    if re.fullmatch(CHAIR, who.strip()):
        return "chair"
    if re.match(r"(?i)THE\s+", who.strip()):
        return "minister"
    return "member"


def _clean(s: str | None) -> str | None:
    return " ".join(s.split()) if s else None


def find_turns(text: str, inline: bool = False) -> list[SpeakerTurn]:
    pattern = SPEAKER_INLINE if inline else SPEAKER_LINE
    turns = []
    for m in pattern.finditer(text):
        who = _clean(m.group("who")) or ""
        turns.append(
            SpeakerTurn(
                speaker_raw=who,
                role=classify(who),
                constituency=_clean(m.group("constituency")),
                minister_name=_clean(m.group("minister_name")),
                label_start=m.start("who"),
                start=m.end(),
            )
        )
    return turns


def normalise_name(raw: str) -> str:
    """Drop honorifics and punctuation, collapse initials: 'SHRI A.B. SINGH' -> 'a b singh'."""
    s = re.sub(rf"^{HONORIFICS}\s+", "", raw.strip())
    s = re.sub(r"[.\-,]", " ", s)
    return " ".join(s.lower().split())
