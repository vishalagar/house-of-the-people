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
from rapidfuzz import fuzz

from atlas.link.cabinet import (
    CABINET_FILE,
    CABINET_YEARS,
    RS_FILE,
    Post,
    RsTerm,
    find_minister,
    find_rs_member,
    find_rs_member_scored,
    load_cabinet,
    load_rs,
    portfolio_matches,
)
from atlas.link.match import MIN_CONFIDENCE, Candidate, Link, candidates, match
from atlas.link.names import name_key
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
    # Presiding officers of the newer Lok Sabhas: sansad.in and Wikipedia's list of Speakers.
    13: (Officer("speaker", "Manohar Joshi", "2002-05-10"),
         Officer("deputy_speaker", "P. M. Sayeed", "1999-10-27")),
    14: (Officer("speaker", "Somnath Chatterjee", "2004-06-04"),
         Officer("deputy_speaker", "Charnjit Singh Atwal", "2004-06-09")),
    15: (Officer("speaker", "Meira Kumar", "2009-06-03"),
         Officer("deputy_speaker", "Karia Munda", "2009-06-08")),
    17: (Officer("speaker", "Om Birla", "2019-06-19"),),
    18: (Officer("speaker", "Om Birla", "2024-06-26"),),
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


def cabinet_check(r: dict[str, Any], posts: Sequence[Post]) -> dict[str, Any]:
    """Compare one minister label with the TCPD council of ministers on that date."""
    year = int(r["date"][:4])
    if not (CABINET_YEARS[0] <= year <= CABINET_YEARS[1]):
        return {"cabinet_status": "not_covered", "cabinet_name": None, "portfolios": None,
                "house": None}
    title = re.sub(r"\s*\([^()]*\)\s*$", "", r["speaker_raw"]).strip()
    held = find_minister(r["minister_name"], r["date"], posts)
    if not held:
        status = "not_in_cabinet_on_date"
    elif portfolio_matches(title, held):
        status = "match"
    else:
        status = "portfolio_mismatch"
    return {"cabinet_status": status, "cabinet_name": held[0].name if held else None,
            "portfolios": "; ".join(sorted({p.portfolio for p in held})) or None,
            "house": held[0].house if held else None}


def link_rs_minister(r: dict[str, Any], check: dict[str, Any], terms: Sequence[RsTerm]
                     ) -> RsTerm | None:
    if r["member_id"] is not None or check["house"] != "Rajya Sabha":
        return None
    return find_rs_member(check["cabinet_name"], r["date"], terms)


def label_order(name: str, label: str) -> str:
    """Rajya Sabha names come surname first or last; use the order of the speaker label."""
    words = re.sub(r"^(?:Shri|Smt\.?|Shrimati|Dr\.?|Prof\.?)\s+", "", name).split()
    said = [w.strip(".,()").lower() for w in label.split()]
    if all(w.lower() in said for w in words):
        words = sorted(words, key=lambda w: said.index(w.lower()))
    return " ".join(words)


def ministers_observed(rows: Sequence[dict[str, Any]],
                       posts: Sequence[Post] = ()) -> list[dict[str, Any]]:
    """One row per (date, title, minister) seen in speaker labels, checked against TCPD."""
    seen: dict[tuple[str, str, str], dict[str, Any]] = {}
    for r in rows:
        if r["role"] != "minister" or not r["minister_name"]:
            continue
        title = re.sub(r"\s*\([^()]*\)\s*$", "", r["speaker_raw"]).strip()
        key = (r["date"], title, r["minister_name"])
        if key not in seen:
            seen[key] = {"lok_sabha": r["lok_sabha"], "date": r["date"], "title": title,
                         "minister_name": r["minister_name"], "member_id": r["member_id"],
                         "rs_member_id": r.get("rs_member_id"), "speech_id": r["speech_id"],
                         **cabinet_check(r, posts)}
    return sorted(seen.values(), key=lambda x: (x["date"], x["title"]))


def seats_by_lok_sabha(raw: Path, interim: Path, rosters: dict[int, list[Member]]
                       ) -> dict[tuple[int, int], SeatParty]:
    """Party and seat per member per Lok Sabha (TCPD where matched); writes members_ls.parquet."""
    path = raw / "tcpd" / "All_States_GE.csv.gz"
    winners = load_winners(path, set(rosters)) if path.exists() else []
    if not path.exists():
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
    posts, terms = load_tcpd_ministers(raw, lok_sabhas)
    linked_rows, memo = [], {}
    for r in rows:  # minister labels repeat; check each (label, date) once
        key = (r["lok_sabha"], r["role"], r["speaker_raw"], r["minister_name"], r["date"],
               r["member_id"])
        if r["role"] not in ("member", "minister"):
            linked_rows.append({**r, "rs_member_id": None})
            continue
        if key not in memo:
            memo[key] = with_cabinet_link(r, posts, terms, pools.get(r["lok_sabha"], []))
        linked_rows.append({**r, **{k: memo[key][k] for k in (
            "rs_member_id", "member_id", "member_name", "member_party", "method",
            "confidence")}})
    rows = linked_rows
    pq.write_table(pa.Table.from_pylist(rows), interim / "speech_links.parquet")
    pq.write_table(pa.Table.from_pylist(ministers_observed(rows, posts)),
                   interim / "ministers_observed.parquet")
    linked = sum(r["member_id"] is not None or r["rs_member_id"] is not None for r in rows)
    return {"speeches": len(rows), "linked": linked, "unattributed": len(rows) - linked,
            "rajya_sabha_minister_speeches": sum(r["rs_member_id"] is not None for r in rows)}


def load_tcpd_ministers(raw: Path, lok_sabhas: set[int]) -> tuple[list[Post], list[RsTerm]]:
    cab, rs = raw / "tcpd" / CABINET_FILE, raw / "tcpd" / RS_FILE
    if not (cab.exists() and rs.exists()):
        log.warning("TCPD cabinet or Rajya Sabha file missing; ministers not checked")
        return [], []
    return load_cabinet(cab, lok_sabhas), load_rs(rs)


def check_against_cabinet(r: dict[str, Any], posts: Sequence[Post], terms: Sequence[RsTerm]
                          ) -> dict[str, Any]:
    """The council of ministers of the day outranks a fuzzy match to an MP: the Prime Minister
    "DR. MANMOHAN SINGH" sat in the Rajya Sabha and is not the MP Mohan Singh. A minister's label
    not in that day's council keeps its MP only when the names agree."""
    label = r["minister_name"] or r["speaker_raw"]
    held = find_minister(label, r["date"], posts)
    own = name_key(r.get("member_name") or "")
    key = name_key(label)
    if held and held[0].house == "Rajya Sabha":
        # Same first name as the linked MP: the same person, elected since ("Praful Patel").
        same = own and fuzz.ratio(own.split()[0], key.split()[0]) >= 85
        closer = not own or (not same and fuzz.ratio(key, name_key(held[0].name)) > fuzz.ratio(key, own))
        rs = find_rs_member(held[0].name, r["date"], terms) if closer else None
        if rs is not None:
            return {**r, "member_id": None, "rs_member_id": rs.rs_id,
                    "member_name": held[0].name.title(), "member_party": rs.party,
                    "method": "rajya_sabha_minister", "confidence": MIN_CONFIDENCE}
    if (r["role"] == "minister" and r["member_id"] is not None and not held
            and fuzz.token_set_ratio(key, own) < 80):  # the cabinet list has gaps: names decide
        return {**r, "member_id": None, "member_name": None, "member_party": None,
                "confidence": 0.0, "method": "unattributed:not_in_cabinet"}
    return r


def with_cabinet_link(r: dict[str, Any], posts: Sequence[Post], terms: Sequence[RsTerm],
                      pool: Sequence[Candidate]) -> dict[str, Any]:
    """For a minister label still unlinked: before 1990 (no cabinet data) link a Rajya Sabha
    member of that name whose term covers the date; otherwise, if the cabinet says Rajya
    Sabha, link that member (rs_member_id); if Lok Sabha, retry among MPs from its seat."""
    out = {**r, "rs_member_id": None}
    covered = bool(posts) and CABINET_YEARS[0] <= int(r["date"][:4]) <= CABINET_YEARS[1]
    if covered:
        out = check_against_cabinet(out, posts, terms)
    if out["member_id"] is not None or out["rs_member_id"] is not None:
        return out
    if r["role"] == "member" and covered:
        return out
    if r["role"] == "member" and terms:
        # Years without cabinet data. Ministers answer under short labels ("Shri Hathi:"): try
        # the Rajya Sabha members sitting that day, strict matches only.
        found = find_rs_member_scored(r["speaker_raw"], r["date"], terms)
        if found is not None:
            rs, confidence = found
            return {**out, "rs_member_id": rs.rs_id, "member_name": label_order(rs.name, r["speaker_raw"]),
                    "member_party": rs.party, "method": "rajya_sabha_by_term",
                    "confidence": confidence}
        return out
    if r["role"] != "minister" or not r["minister_name"]:
        return out
    check = cabinet_check(r, posts)
    if check["cabinet_status"] == "not_covered" and terms:
        # No cabinet data (before 1990): a Rajya Sabha member of that name sitting that day.
        found = find_rs_member_scored(r["minister_name"], r["date"], terms)
        if found is not None:
            rs, confidence = found
            return {**out, "rs_member_id": rs.rs_id, "member_name": label_order(rs.name, r["speaker_raw"]),
                    "member_party": rs.party, "method": "rajya_sabha_by_term",
                    "confidence": confidence}
    elif check["house"] == "Rajya Sabha":
        rs = link_rs_minister(r, check, terms)
        if rs is not None:
            return {**out, "rs_member_id": rs.rs_id, "member_name": check["cabinet_name"].title(),
                    "member_party": rs.party, "method": "rajya_sabha_minister",
                    "confidence": 1.0}
    elif check["house"] == "Lok Sabha":
        held = find_minister(r["minister_name"], r["date"], posts)
        seat = name_key(held[0].constituency) if held else ""
        local = [c for c in pool if seat and fuzz.ratio(name_key(c.member.constituency), seat) >= 85]
        link = match(r["minister_name"], None, local) if local else None
        if link and link.member_id is not None:
            m = next(c.member for c in local if c.member.member_id == link.member_id)
            return {**out, "member_id": m.member_id, "member_name": m.full_name,
                    "member_party": m.party, "method": "cabinet_seat",
                    "confidence": link.confidence}
    return out
