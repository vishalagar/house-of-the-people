"""Party and seat each MP held in a given Lok Sabha, from TCPD Lok Dhaba election results.

Source: Trivedi Centre for Political Data (TCPD), Ashoka University, Lok Dhaba general
election data (GitHub tcpd/tcpd-ld-data-archive, "LD data as on June 2023"), originally from
Election Commission of India reports. Free to use with citation; non-commercial use here.
"""

from __future__ import annotations

import csv
import gzip
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from atlas.link.match import MIN_CONFIDENCE, Candidate, candidates, match
from atlas.link.roster import Member

CITATION = ("Trivedi Centre for Political Data, Ashoka University. Lok Dhaba general election "
            "data (tcpd-ld-data-archive, June 2023).")


@dataclass(frozen=True)
class Winner:
    lok_sabha: int
    state: str
    constituency: str
    name: str
    party: str
    year: int
    by_election: bool
    pid: str


@dataclass(frozen=True)
class SeatParty:
    member_id: int
    lok_sabha: int
    party: str
    constituency: str
    state: str
    by_election: bool
    confidence: float
    source: str  # tcpd | sansad_latest | sansad_roster


# sansad.in gives today's state; TCPD the state at that election. Roster state -> TCPD states.
STATE_ALIASES: dict[str, tuple[str, ...]] = {
    "keralam": ("kerala",), "nct of delhi": ("delhi",), "telangana": ("andhra pradesh",),
    "uttarakhand": ("uttar pradesh",), "tamil nadu": ("madras",), "karnataka": ("mysore",),
    "haryana": ("punjab",), "chandigarh": ("punjab",), "chhattisgarh": ("madhya pradesh",),
    "jharkhand": ("bihar",), "meghalaya": ("assam",), "mizoram": ("assam",),
    "nagaland": ("assam",), "n e f a": ("assam", "arunachal pradesh"),
    "pondicherry": ("puducherry",), "goa daman and diu": ("goa", "daman and diu"),
    "dadra and nagar haveli and daman and diu": ("dadra and nagar haveli", "daman and diu"),
}


# Different spellings of the same party in sansad.in and TCPD, for counting real changes.
PARTY_SAME = {
    "congress": "INC", "inc": "INC", "congress(i)": "INC", "inc(i)": "INC",
    "cp(m)": "CPM", "cpi(m)": "CPM", "cpm": "CPM", "cp": "CPI", "cpi": "CPI",
    "ss": "SHS", "shs": "SHS", "jan sangh": "BJS", "bjs": "BJS", "abjs": "BJS",
    "swatantra party": "SWA", "swa": "SWA", "ind.": "IND", "ind": "IND",
    "psp": "PSP", "ssp": "SSP", "sscp": "SSP", "js": "BJS", "socialist": "SOC", "soc": "SOC",
    "aiadmk": "ADMK", "admk": "ADMK", "ysr congress party": "YSRCP", "ysrcp": "YSRCP",
    "aap": "AAP", "aaap": "AAP", "j&kpdp": "JKPDP", "jkpdp": "JKPDP", "npp": "NPP",
    "npep": "NPP", "j&knc": "NC", "nc": "NC", "ljsp": "LJP", "ljp": "LJP", "bjp": "BJP", "bhartiya janta party": "BJP",
}


def same_party(a: str, b: str) -> bool:
    def norm(p: str) -> str:
        return PARTY_SAME.get(p.strip().lower(), p.strip().upper())
    return norm(a) == norm(b)


def state_key(state: str) -> str:
    s = state.lower().replace("_", " ").replace("&", "and")
    return " ".join(re.sub(r"[^a-z ]", " ", s).split())


def load_winners(path: Path, lok_sabhas: set[int]) -> list[Winner]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh)
                if r["Position"] == "1" and r["Assembly_No"].isdigit()
                and int(r["Assembly_No"]) in lok_sabhas]
    return [Winner(int(r["Assembly_No"]), state_key(r["State_Name"]),
                   r["Constituency_Name"].title(), " ".join(r["Candidate"].split()), r["Party"],
                   int(r["Year"]), r["Poll_No"] not in ("", "0"), r["pid"]) for r in rows]


def _as_member(i: int, w: Winner) -> Member:
    parts = w.name.split()
    return Member(i, w.lok_sabha, "", " ".join(parts[:-1]), parts[-1] if parts else "", w.name,
                  "", w.party, w.state, w.constituency, str(w.lok_sabha))


def _pool(winners: Sequence[Winner]) -> list[Candidate]:
    return candidates([_as_member(i, w) for i, w in enumerate(winners)])


def _find(m: Member, winners: Sequence[Winner], pool: Sequence[Candidate]
          ) -> tuple[Winner, float] | None:
    """The one winner whose name fits the member: full name, then initials + surname."""
    if not winners:
        return None
    first = m.first_name.replace(".", " ").split()
    tries = [m.full_name, f"{' '.join(p[0] for p in first)} {m.last_name}".strip()]
    for name in dict.fromkeys(t for t in tries if t):
        link = match(name, m.constituency, pool)
        if link.member_id is not None and link.confidence >= MIN_CONFIDENCE:
            return winners[link.member_id], link.confidence
    return None


def assign(roster: Sequence[Member], winners: Iterable[Winner]) -> list[SeatParty]:
    """Match each roster member to a winner of the same Lok Sabha in the same state."""
    winners = list(winners)
    # A Lok Sabha TCPD does not cover yet (the 18th): the roster's own party is the party held.
    unmatched = "sansad_latest" if winners else "sansad_roster"
    by_state: dict[str, list[Winner]] = defaultdict(list)
    for w in winners:
        by_state[w.state].append(w)
    everyone = [w for ws in by_state.values() for w in ws]
    everyone_pool = _pool(everyone)  # built once: rebuilding it per member took minutes
    local_pools: dict[str, tuple[list[Winner], list[Candidate]]] = {}
    out = []
    for m in roster:
        home = state_key(m.state)
        if home not in local_pools:
            local = [w for s in (home, *STATE_ALIASES.get(home, ())) for w in by_state.get(s, [])]
            local_pools[home] = (local, _pool(local))
        local, pool = local_pools[home]
        # all-India fallback must be unique
        found = _find(m, local, pool) or _find(m, everyone, everyone_pool)
        if found:
            w, confidence = found
            out.append(SeatParty(m.member_id, m.lok_sabha, w.party, w.constituency, w.state,
                                 w.by_election, confidence, "tcpd"))
        else:
            out.append(SeatParty(m.member_id, m.lok_sabha, m.party, m.constituency,
                                 state_key(m.state), False, 0.0, unmatched))
    return out
