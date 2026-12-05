"""Stage: link. speeches.parquet + rosters -> speech_links.parquet and ministers_observed.parquet."""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from atlas.link.match import Candidate, Link, candidates, match
from atlas.link.roster import Member, fetch_roster, load_roster, roster_path, save_roster
from atlas.link.tcpd import CITATION, SeatParty, assign, load_winners, same_party
from atlas.scrape.polite import PoliteClient

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Officer:
    role: str  # speaker | deputy_speaker
    name: str
    since: str  # ISO date the officer took the chair


# From the "Officers of Lok Sabha" page printed in each sitting's debate PDF.
OFFICERS: dict[int, tuple[Officer, ...]] = {
    3: (Officer("speaker", "Hukam Singh", "1962-04-17"),
        Officer("deputy_speaker", "S. V. Krishnamoorthy Rao", "1962-04-23")),
    16: (Officer("speaker", "Sumitra Mahajan", "2014-06-06"),
         Officer("deputy_speaker", "M. Thambidurai", "2014-08-13")),
}
DEPUTY = re.compile(r"(?i)DEPUTY|उपाध्यक्ष|उपा")
SPEAKER_CHAIR = re.compile(r"(?i)SPEAKER|अध्यक्ष|^माननीय\s+अ")


def get_rosters(raw: Path, lok_sabhas: set[int]) -> dict[int, list[Member]]:
    rosters, client = {}, None
    for ls in sorted(lok_sabhas):
        path = roster_path(raw, ls)
        if not path.exists():
            client = client or PoliteClient()
            save_roster(path, fetch_roster(client, ls))
        rosters[ls] = load_roster(path)
    if client:
        client.close()
    return rosters


def officer_ids(roster: Sequence[Member], pool: Sequence[Candidate], ls: int) -> dict[str, tuple[int, str]]:
    out = {}
    for officer in OFFICERS.get(ls, ()):
        link = match(officer.name, None, pool)
        if link.member_id is None:
            log.warning("LS%d %s %s not found in roster", ls, officer.role, officer.name)
            continue
        out[officer.role] = (link.member_id, officer.since)
    return out


def link_chair(label: str, date: str, officers: dict[str, tuple[int, str]]) -> Link:
    role = "deputy_speaker" if DEPUTY.search(label) else (
        "speaker" if SPEAKER_CHAIR.search(label) else None)
    if role is None:
        return Link(None, 0.0, "unattributed:chair_panel")
    if role in officers and date >= officers[role][1]:
        return Link(officers[role][0], 1.0, "officer")
    return Link(None, 0.0, "unattributed:pro_tem_or_unknown")


def link_speech(sp: dict[str, Any], pool: Sequence[Candidate],
                officers: dict[str, tuple[int, str]]) -> Link:
    if sp["role"] == "chair":
        return link_chair(sp["speaker_raw"], sp["date"], officers)
    if sp["role"] in ("officer", "interjection"):
        return Link(None, 0.0, "unattributed:not_a_member")
    return match(sp["minister_name"] or sp["speaker_raw"], sp["constituency"], pool)


def ministers_observed(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per (date, title, minister) seen in speaker labels: ministers by date."""
    seen: dict[tuple[str, str, str], dict[str, Any]] = {}
    for r in rows:
        if r["role"] != "minister" or not r["minister_name"]:
            continue
        title = re.sub(r"\s*\([^()]*\)\s*$", "", r["speaker_raw"]).strip()
        key = (r["date"], title, r["minister_name"])
        seen.setdefault(key, {"lok_sabha": r["lok_sabha"], "date": r["date"], "title": title,
                              "minister_name": r["minister_name"], "member_id": r["member_id"],
                              "speech_id": r["speech_id"]})
    return sorted(seen.values(), key=lambda x: (x["date"], x["title"]))


def seats_by_lok_sabha(raw: Path, interim: Path, rosters: dict[int, list[Member]]
                       ) -> dict[tuple[int, int], SeatParty]:
    """Party and seat per member per Lok Sabha (TCPD where matched); writes members_ls.parquet."""
    path = raw / "tcpd" / "All_States_GE.csv.gz"
    winners = load_winners(path, set(rosters)) if path.exists() else []
    if not winners:
        log.warning("TCPD file missing: %s; using sansad.in latest party and seat", path)
    rows, out = [], {}
    for ls, roster in rosters.items():
        latest = {m.member_id: m for m in roster}
        for sp in assign(roster, [w for w in winners if w.lok_sabha == ls]):
            out[(sp.member_id, ls)] = sp
            m = latest[sp.member_id]
            rows.append({**asdict(sp), "name": m.full_name, "latest_party": m.party,
                         "latest_constituency": m.constituency,
                         "party_changed": not same_party(sp.party, m.party),
                         "citation": CITATION if sp.source == "tcpd" else "sansad.in"})
    pq.write_table(pa.Table.from_pylist(rows), interim / "members_ls.parquet")
    return out


def run_link(raw: Path, interim: Path, lok_sabhas: set[int]) -> dict[str, int]:
    cols = ["speech_id", "sitting_id", "lok_sabha", "collection", "date", "speaker_raw", "role",
            "constituency", "minister_name"]
    speeches = [s for s in pq.read_table(interim / "speeches.parquet", columns=cols).to_pylist()
                if s["lok_sabha"] in lok_sabhas]
    rosters = get_rosters(raw, lok_sabhas)
    seats = seats_by_lok_sabha(raw, interim, rosters)
    # Match against the seat held in that Lok Sabha (TCPD), not the member's latest one.
    rosters = {ls: [replace(m, constituency=seats[(m.member_id, ls)].constituency,
                            party=seats[(m.member_id, ls)].party) for m in r]
               for ls, r in rosters.items()}
    pools = {ls: candidates(r) for ls, r in rosters.items()}
    officers = {ls: officer_ids(rosters[ls], pools[ls], ls) for ls in rosters}
    names = {(m.member_id, m.lok_sabha): m for r in rosters.values() for m in r}
    rows, cache = [], {}
    for sp in speeches:
        # Labels repeat thousands of times; matching depends only on these fields.
        key = (sp["lok_sabha"], sp["role"], sp["speaker_raw"], sp["minister_name"],
               sp["constituency"], sp["date"] if sp["role"] == "chair" else "")
        if key not in cache:
            cache[key] = link_speech(sp, pools[sp["lok_sabha"]], officers[sp["lok_sabha"]])
        link = cache[key]
        member = names.get((link.member_id, sp["lok_sabha"])) if link.member_id else None
        rows.append({**sp, "member_id": link.member_id, "confidence": link.confidence,
                     "method": link.method, "member_name": member.full_name if member else None,
                     "member_party": member.party if member else None})
    pq.write_table(pa.Table.from_pylist(rows), interim / "speech_links.parquet")
    pq.write_table(pa.Table.from_pylist(ministers_observed(rows)),
                   interim / "ministers_observed.parquet")
    linked = sum(r["member_id"] is not None for r in rows)
    return {"speeches": len(rows), "linked": linked, "unattributed": len(rows) - linked}
