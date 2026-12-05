"""Find speaker lines in Lok Sabha transcripts and normalise speaker names.

Speaker lines look like "SHRI A.B. SINGH (Patna):", "MR. SPEAKER:", "THE MINISTER OF FINANCE (SHRI X):"
or Devanagari forms such as "श्री राम कृपाल यादव :". Matching to MPs happens in atlas.link.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

HONORIFICS = r"(?:SHRI|SHRIMATI|SMT\.?|KUMARI|DR\.?|PROF\.?|SARDAR|CH\.?|CAPT\.?|श्री|श्रीमती|डॉ\.?|कुमारी)"
CHAIR = r"(?:MR\.?\s+SPEAKER|MADAM\s+SPEAKER|HON\.?\s+SPEAKER|MR\.?\s+DEPUTY[- ]SPEAKER|HON\.?\s+CHAIRPERSON|अध्यक्ष\s+महोदय|उपाध्यक्ष\s+महोदय|सभापति\s+महोदय)"
MINISTER = r"THE\s+(?:PRIME\s+MINISTER|MINISTER\s+OF\s+[A-Z ,&]+?|MINISTER\s+OF\s+STATE\s+IN\s+THE\s+[A-Z ,&]+?)"

SPEAKER_LINE = re.compile(
    rf"^\s*(?P<who>(?:{CHAIR})|(?:{MINISTER})(?:\s*\((?P<minister_name>[^)]+)\))?|"
    rf"(?:{HONORIFICS})\s+[^\n:()]{{2,80}}?)\s*(?:\((?P<constituency>[^)]{{2,60}})\))?\s*:\s*",
    re.MULTILINE,
)


@dataclass(frozen=True)
class SpeakerTurn:
    speaker_raw: str
    role: str  # chair | minister | member
    constituency: str | None
    minister_name: str | None
    start: int  # char offset of the speech text


def classify(who: str) -> str:
    if re.fullmatch(CHAIR, who.strip(), flags=re.IGNORECASE):
        return "chair"
    if who.strip().upper().startswith("THE "):
        return "minister"
    return "member"


def find_turns(text: str) -> list[SpeakerTurn]:
    turns = []
    for m in SPEAKER_LINE.finditer(text):
        who = " ".join(m.group("who").split())
        turns.append(
            SpeakerTurn(
                speaker_raw=who,
                role=classify(who),
                constituency=(m.group("constituency") or None),
                minister_name=(m.group("minister_name") or None),
                start=m.end(),
            )
        )
    return turns


def normalise_name(raw: str) -> str:
    """Drop honorifics and punctuation, collapse initials: 'SHRI A.B. SINGH' -> 'a b singh'."""
    s = re.sub(rf"^{HONORIFICS}\s+", "", raw.strip(), flags=re.IGNORECASE)
    s = re.sub(r"[.\-,]", " ", s)
    return " ".join(s.lower().split())
