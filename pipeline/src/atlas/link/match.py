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

from atlas.link.names import WILDCARD, initials_of, name_key, name_keys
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
    have = cand.initials[: len(label_initials)]
    fits = len(have) == len(label_initials) and all(
        a == b or a == WILDCARD for a, b in zip(label_initials, have, strict=True))
    return 95.0 if fits else 0.0


SUBSET_SCORE = 92.0  # every label word found in the member's name


def _skeleton(word: str) -> str:
    """First letter plus consonants: "saugata" and "sougata" -> "sgt"."""
    return word[:1] + re.sub(r"[aeiou]", "", word[1:])


def _word_matches(word: str, names: Sequence[str]) -> bool:
    if len(word) == 1:
        return word == WILDCARD or any(n.startswith(word) for n in names)
    return any(
        word[0] == n[:1] and len(n) >= 2 and (
            fuzz.ratio(word, n) >= 88
            # one OCR slip in a long word of the same length: "manubhal"/"manubhai"
            or (len(word) == len(n) >= 6 and fuzz.ratio(word, n) >= 85)
            # vowel-only spelling differences at the same length: "roi"/"rai", "kisan"/"kisen"
            or (len(word) == len(n) >= 3 and _skeleton(word) == _skeleton(n)
                and (len(word) <= 4 or fuzz.ratio(word, n) >= 70)))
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


REVERSE_SUBSET_SCORE = 90.0  # the member's whole name is inside a longer label


def _reverse_subset_score(label: str, cand: Candidate) -> float:
    """"Tridib Kumar Chaudhuri" for a roster "Tridib Chaudhuri": every word of the member's
    name (at least two, surname included) appears in the label."""
    names = cand.full.split()
    words = label.split()
    if len(names) < 2 or len(words) <= len(names) or not cand.surname:
        return 0.0
    if not _word_matches(cand.surname.split()[-1], words):
        return 0.0
    return REVERSE_SUBSET_SCORE if all(_word_matches(n, words) for n in names) else 0.0


def score(label: str, cand: Candidate, constituency: str | None) -> float:
    best = max([fuzz.token_sort_ratio(label, k) for k in cand.keys]
               + [_initials_score(label, cand), _subset_score(label, cand),
                  _reverse_subset_score(label, cand)])
    same_seat = constituency and cand.member.constituency and fuzz.ratio(
        name_key(constituency), name_key(cand.member.constituency)) >= 85
    if same_seat:
        best = min(100.0, best + CONSTITUENCY_BONUS)
    return best


def match(label_name: str, constituency: str | None, pool: Sequence[Candidate]) -> Link:
    """Best link over every key of the label (both spellings of ड़ for Hindi names)."""
    links = [_match_key(k, constituency, pool) for k in name_keys(label_name)]
    linked = [lk for lk in links if lk.member_id is not None]
    if len({lk.member_id for lk in linked}) > 1:  # the two spellings disagree: ambiguous
        return Link(None, max(lk.confidence for lk in linked), "unattributed:low_confidence")
    return max(linked or links, key=lambda lk: lk.confidence)


def _match_key(key: str, constituency: str | None, pool: Sequence[Candidate]) -> Link:
    if len(key) < 3 or not pool:
        return Link(None, 0.0, "unattributed:empty")
    scored = sorted(((score(key, c, constituency), c) for c in pool),
                    key=lambda t: t[0], reverse=True)
    top, best = scored[0]

    def strict(c: Candidate) -> bool:  # the names fit word for word, one way or the other
        return max(_initials_score(key, c), _subset_score(key, c),
                   _reverse_subset_score(key, c)) > 0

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
