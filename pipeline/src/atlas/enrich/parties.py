"""Party codes and government/opposition side per sitting date, from data/party_status."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from atlas.link.tcpd import PARTY_SAME

# Codes beyond the spelling map in atlas.link.tcpd, needed to join to party_status.
EXTRA = {"blsp": "RLSP", "rlsp": "RLSP", "npep": "NPP", "cong(i)": "INC", "congress (i)": "INC",
         "jd(u)": "JD(U)", "ad": "AD", "adal": "AD", "apna dal (s)": "AD", "ljsp(rv)": "LJP",
         "ajsu": "AJSUP", "ham (s)": "HAM", "apna dal": "AD", "independent": "IND"}
UNVERIFIED = "UNVERIFIED"  # member's party at the time is not known from TCPD or term data


def canonical(party: str | None) -> str:
    if not party:
        return UNVERIFIED
    key = party.strip().lower()
    return EXTRA.get(key) or PARTY_SAME.get(key) or party.strip().upper()


@dataclass(frozen=True)
class Status:
    lok_sabha: int
    party: str  # canonical code, or "*" for every other party
    side: str  # government | opposition | independent
    start: str
    end: str
    status: str  # confirmed | needs_review


def load_status(path: Path) -> list[Status]:
    with path.open(encoding="utf-8", newline="") as fh:
        return [Status(int(r["lok_sabha"]), r["party"] if r["party"] == "*" else
                       canonical(r["party"]), r["side"], r["from_date"], r["to_date"],
                       r["status"]) for r in csv.DictReader(fh)]


def side_on(rows: list[Status], lok_sabha: int, party: str, day: str) -> tuple[str, str]:
    """(side, status) of a party on a sitting date; unverified parties get 'unknown'."""
    if party == UNVERIFIED:
        return "unknown", "unverified_party"
    exact = [r for r in rows if r.lok_sabha == lok_sabha and r.party == party
             and r.start <= day <= r.end]
    if exact:
        return exact[0].side, exact[0].status
    other = [r for r in rows if r.lok_sabha == lok_sabha and r.party == "*"
             and r.start <= day <= r.end]
    return (other[0].side, other[0].status) if other else ("unknown", "no_status_row")
