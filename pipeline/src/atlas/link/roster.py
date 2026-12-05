"""Lok Sabha member rosters from the official sansad.in member API.

Only the fields needed for linking are kept: contact details, addresses and dates of birth
in the API response are dropped before anything is written to disk.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from atlas.scrape.polite import PoliteClient

log = logging.getLogger(__name__)

MEMBER_API = "https://sansad.in/api_ls/member"
PAGE_SIZE = 100


@dataclass(frozen=True)
class Member:
    member_id: int  # sansad.in mpsno
    lok_sabha: int
    initial: str
    first_name: str
    last_name: str
    full_name: str  # "Farooq Abdullah"
    gender: str
    party: str
    state: str
    constituency: str
    terms: str  # Lok Sabhas served, e.g. "7,15,16,17"


def parse_member(raw: dict[str, Any], lok_sabha: int) -> Member:
    def text(key: str) -> str:
        return " ".join(str(raw.get(key) or "").split())

    return Member(
        member_id=int(raw["mpsno"]),
        lok_sabha=lok_sabha,
        initial=text("initial"),
        first_name=text("firstName"),
        last_name=text("lastName"),
        full_name=text("mpFirstLastName"),
        gender=text("gender"),
        party=text("partySname"),
        state=text("stateName"),
        constituency=text("constName"),
        terms=text("lsExpr"),
    )


def parse_page(payload: dict[str, Any], lok_sabha: int) -> tuple[list[Member], int]:
    """Members on one API page and the total number of pages."""
    pages = int(payload["metaDatasDto"]["totalPages"])
    return [parse_member(m, lok_sabha) for m in payload.get("membersDtoList") or []], pages


def fetch_roster(client: PoliteClient, lok_sabha: int) -> list[Member]:
    members: dict[int, Member] = {}
    page, pages = 1, 1
    while page <= pages:
        params = {"loksabha": str(lok_sabha), "page": str(page), "size": str(PAGE_SIZE)}
        resp = client.get(MEMBER_API, params=params)
        resp.raise_for_status()
        found, pages = parse_page(resp.json(), lok_sabha)
        members.update({m.member_id: m for m in found})
        page += 1
    log.info("LS%d roster: %d members", lok_sabha, len(members))
    return sorted(members.values(), key=lambda m: m.member_id)


def roster_path(raw: Path, lok_sabha: int) -> Path:
    return raw / "rosters" / f"ls{lok_sabha}_members.jsonl"


def save_roster(path: Path, members: list[Member]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(asdict(m), ensure_ascii=False) + "\n" for m in members))
    tmp.replace(path)


def load_roster(path: Path) -> list[Member]:
    return [Member(**json.loads(line)) for line in path.read_text().splitlines() if line.strip()]
