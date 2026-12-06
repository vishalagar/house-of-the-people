"""Match a speaker label to one member of a Lok Sabha roster, with a confidence in 0..1.

Matches below MIN_CONFIDENCE stay unattributed (project rule). Chair labels are linked
to the presiding officer only for the Speaker and Deputy Speaker; panel chairpersons rotate
and stay unattributed.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from rapidfuzz import fuzz

from atlas.link.names import initials_of, name_key
from atlas.link.roster import Member

MIN_CONFIDENCE = 0.85
AMBIGUITY_GAP = 4.0  # points between best and runner-up below which a match is ambiguous
CONSTITUENCY_BONUS = 4.0


@dataclass(frozen=True)
class Candidate:
    member: Member
    full: str  # full-name key
    keys: tuple[str, ...]  # full name and "initials + surname" forms
    initials: str
    surname: str


@dataclass(frozen=True)
class Link:
    member_id: int | None
    confidence: float
    method: str  # name | initials | officer | unattributed reason


def candidates(roster: Sequence[Member]) -> list[Candidate]:
    out = []
    for m in roster:
        full = name_key(m.full_name or f"{m.first_name} {m.last_name}")
        first = name_key(m.first_name)
        last = name_key(m.last_name) or (full.split()[-1] if full else "")
        initials = "".join(p[0] for p in first.split())
        keys = tuple(dict.fromkeys(k for k in (full, f"{' '.join(initials)} {last}".strip()) if k))
        out.append(Candidate(m, full, keys, initials, last))
    return out


def _initials_score(label: str, cand: Candidate) -> float:
    """95 when the label is initials + surname consistent with the member's first names."""
    label_initials, label_surname = initials_of(label)
    if not label_initials or any(len(p) != 1 for p in label.split()[:-1]):
        return 0.0
    if fuzz.ratio(label_surname, cand.surname) < 88:
        return 0.0
    return 95.0 if cand.initials.startswith(label_initials) else 0.0


SUBSET_SCORE = 92.0  # every label word found in the member's name


def _skeleton(word: str) -> str:
    """First letter plus consonants: "saugata" and "sougata" -> "sgt"."""
    return word[:1] + re.sub(r"[aeiou]", "", word[1:])


def _word_matches(word: str, names: Sequence[str]) -> bool:
    if len(word) == 1:
        return any(n.startswith(word) for n in names)
    return any(
        word[0] == n[:1] and len(n) >= 2 and (
            fuzz.ratio(word, n) >= 88
            # vowel-only spelling differences at the same length: "roi"/"rai", "kisan"/"kisen"
            or (len(word) == len(n) >= 3 and _skeleton(word) == _skeleton(n)))
        for n in names)


def _subset_score(label: str, cand: Candidate) -> float:
    """SUBSET_SCORE when every label word (initials too) matches a word of the member's name,
    on its own or joined with the next label word ("ram mohan" ~ "rammohan")."""
    words = label.split()
    names = cand.full.split()
    names = names + ["".join(names[i:i + 2]) for i in range(len(names) - 1)]
    if not words or not names or all(len(w) == 1 for w in words):
        return 0.0
    i = 0
    while i < len(words):
        if _word_matches(words[i], names):
            i += 1
        elif i + 1 < len(words) and _word_matches(words[i] + words[i + 1], names):
            i += 2
        else:
            return 0.0
    return SUBSET_SCORE


def score(label: str, cand: Candidate, constituency: str | None) -> float:
    best = max([fuzz.token_sort_ratio(label, k) for k in cand.keys]
               + [_initials_score(label, cand), _subset_score(label, cand)])
    same_seat = constituency and cand.member.constituency and fuzz.ratio(
        name_key(constituency), name_key(cand.member.constituency)) >= 85
    if same_seat:
        best = min(100.0, best + CONSTITUENCY_BONUS)
    return best


def match(label_name: str, constituency: str | None, pool: Sequence[Candidate]) -> Link:
    key = name_key(label_name)
    if len(key) < 3 or not pool:
        return Link(None, 0.0, "unattributed:empty")
    scored = sorted(((score(key, c, constituency), c) for c in pool),
                    key=lambda t: t[0], reverse=True)
    top, best = scored[0]

    def strict(c: Candidate) -> bool:  # every label word or initial is in the member's name
        return max(_initials_score(key, c), _subset_score(key, c)) > 0

    rivals = [(sc, c) for sc, c in scored[1:] if c.member.member_id != best.member.member_id]
    if strict(best):  # only rivals that also fit word for word count as ambiguous
        rivals = [(sc, c) for sc, c in rivals if strict(c)]
    runner = rivals[0][0] if rivals else 0.0
    confidence = top / 100
    if any(len(w) == 1 for w in key.split()) and not strict(best):
        confidence = min(confidence, MIN_CONFIDENCE - 0.01)  # initials must fit the name
    if top - runner < AMBIGUITY_GAP:
        confidence = min(confidence, MIN_CONFIDENCE - 0.01)
    if confidence < MIN_CONFIDENCE:
        return Link(None, round(confidence, 3), "unattributed:low_confidence")
    if _initials_score(key, best) >= top - CONSTITUENCY_BONUS:
        method = "initials"
    elif _subset_score(key, best) >= top - CONSTITUENCY_BONUS:
        method = "name_subset"
    else:
        method = "name"
    return Link(best.member.member_id, round(confidence, 3), method)
