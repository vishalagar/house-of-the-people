"""Ministers by date (TCPD Indian Council of Ministers, 1990-2021) and Rajya Sabha members
(TCPD Rajya Sabha Dataset), to link and check minister labels in the debates.

Citations (non-commercial use, per TCPD terms):
- Agrawal, Bhogale, Bose, Kumar, Malik and Mishra. 2021. "TCPD-ICoM: Indian Council of
  Ministers Dataset 1.1", Trivedi Centre for Political Data, Ashoka University.
- Trivedi Centre for Political Data, Ashoka University. Rajya Sabha Dataset v1.30 (2022).
"""

from __future__ import annotations

import csv
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from rapidfuzz import fuzz

from atlas.link.match import MIN_CONFIDENCE, candidates, match
from atlas.link.names import name_key
from atlas.link.roster import Member

CABINET_FILE = "TCPD_Indian_Cabinet_1990_2021.csv"
RS_FILE = "TCPD_RSD_1.30_members_trimmed.csv"
CABINET_YEARS = (1990, 2021)


@dataclass(frozen=True)
class Post:
    name: str
    portfolio: str
    rank: str  # PM, CM (cabinet), MoS(IC), MoS
    begin: str
    end: str
    house: str
    lok_sabha: int
    constituency: str = ""


@dataclass(frozen=True)
class RsTerm:
    rs_id: str
    name: str
    start: str
    end: str
    party: str
    state: str


def _iso(dmy: str) -> str:
    """'03-04-2012' -> '2012-04-03'; '' stays ''."""
    try:
        d, m, y = (int(x) for x in dmy.split("-"))
        return date(y, m, d).isoformat()
    except ValueError:
        return ""


def rs_display_name(raw: str) -> str:
    """'Jaitley Arun, Shri' -> 'Arun Jaitley'; 'Singh, Dr. Manmohan' -> 'Manmohan Singh'."""
    before, _, after = raw.partition(",")
    after = re.sub(r"^\s*(?:Shrimati|Shri|Smt\.?|Dr\.?|Prof\.?|Kumari|Ms\.?|Sardar)\s*", "",
                   after.strip())
    parts = before.split()
    if after:
        return " ".join([after, *parts])
    return " ".join([*parts[1:], parts[0]]) if len(parts) > 1 else before.strip()


def load_cabinet(path: Path, lok_sabhas: set[int]) -> list[Post]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [Post(" ".join(r["name"].split()), r["portfolio"].strip(), r["rank"].strip(),
                     r["appointment_begin"], r["appointment_end"], r["house"].strip(),
                     int(r["ls_number"]), r["constituency"].strip().title())
                for r in csv.DictReader(fh)
                if r["ls_number"].isdigit() and int(r["ls_number"]) in lok_sabhas]


def load_rs(path: Path) -> list[RsTerm]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [RsTerm(r["ID"], rs_display_name(r["Member_Name"]), _iso(r["Start_Date"]),
                       _iso(r["End_Date_Actual"]) or _iso(r["End_Date_Term"]), r["Party"],
                       r["State"]) for r in csv.DictReader(fh)]


def active(posts: Sequence[Post], day: str) -> list[Post]:
    return [p for p in posts if p.begin <= day and (not p.end or day <= p.end)]


_POOLS: dict[tuple[str, ...], list] = {}


def _pool(names: Sequence[str]):
    """Candidates for a list of names, cached: the same day's names recur for every label."""
    key = tuple(names)
    if key not in _POOLS:
        _POOLS[key] = candidates([
            Member(i, 0, "", " ".join(n.split()[:-1]), n.split()[-1] if n else "", n, "", "",
                   "", "", "") for i, n in enumerate(names)])
    return _POOLS[key]


_MINISTERS: dict[tuple[str, tuple[str, ...]], str | None] = {}


def find_minister(label_name: str, day: str, posts: Sequence[Post]) -> list[Post]:
    """Posts held on `day` by the minister named in a label (empty if no confident match)."""
    on_day = active(posts, day)
    names = sorted({p.name for p in on_day})
    if not names:
        return []
    key = (label_name, tuple(names))  # the same council sits for months: match each label once
    if key not in _MINISTERS:
        link = match(label_name, None, _pool(names))
        short = [n for n in names if _short_form_of(n, label_name)]
        _MINISTERS[key] = (
            names[link.member_id] if link.member_id is not None
            and link.confidence >= MIN_CONFIDENCE else short[0] if len(short) == 1 else None)
    return [p for p in on_day if p.name == _MINISTERS[key]]


def _short_form_of(cabinet_name: str, label_name: str) -> bool:
    """TCPD often uses a short form: "MANEKA GANDHI" for "SHRIMATI MANEKA SANJAY GANDHI",
    "ANANTH KUMAR" for "SHRI ANANTHKUMAR"."""
    have, want = name_key(label_name).split(), name_key(cabinet_name).split()
    if not have or not want:
        return False
    if fuzz.ratio("".join(have), "".join(want)) >= 92:
        return True
    return len(want) >= 2 and all(
        any(w[0] == h[0] and fuzz.ratio(w, h) >= 85 for h in have) for w in want)


def find_rs_member(name: str, day: str, terms: Sequence[RsTerm]) -> RsTerm | None:
    """The Rajya Sabha member of that name whose term covers `day`."""
    found = find_rs_member_scored(name, day, terms)
    return found[0] if found else None


def find_rs_member_scored(name: str, day: str, terms: Sequence[RsTerm]
                          ) -> tuple[RsTerm, float] | None:
    """As find_rs_member, with the name-match confidence (always >= MIN_CONFIDENCE)."""
    sitting = [t for t in terms if t.start <= day and (not t.end or day <= t.end)]
    names = sorted({t.name for t in sitting})
    if not names:
        return None
    link = match(name, None, _pool(names))
    if link.member_id is None or link.confidence < MIN_CONFIDENCE:
        return None
    # Without cabinet data to confirm the person, accept only strict or near-exact matches.
    if link.method not in ("initials", "name_subset") and link.confidence < 0.95:
        return None
    return next(t for t in sitting if t.name == names[link.member_id]), link.confidence


_STOP = {"of", "the", "and", "in", "minister", "state", "ministry", "department", "for",
         "affairs", "independent", "charge", "deputy", "cabinet", "prime"}


def portfolio_matches(title: str, posts: Sequence[Post]) -> bool:
    """Does the label's title share a content word with one of the minister's portfolios?"""
    words = {w for w in re.findall(r"[a-z]+", title.lower()) if w not in _STOP and len(w) > 2}
    if not words or any(p.rank == "PM" for p in posts):
        return True
    have = {w for p in posts for w in re.findall(r"[a-z]+", p.portfolio.lower()) if len(w) > 2}
    return any(fuzz.ratio(w, h) >= 85 for w in words for h in have)  # "FINANACE" is Finance
