"""Parliament Digital Library (DSpace 7 at elibrary.sansad.in, formerly eparlib) parsing.

eparlib.sansad.in no longer answers; the same collections live on elibrary.sansad.in and are
read through the DSpace REST API. See docs/sources.md. Crawling lives in crawl.py.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

HOST = "elibrary.sansad.in"
API = f"https://{HOST}/server/api"
SEARCH_URL = f"{API}/discover/search/objects"
PAGE_SIZE = 100

# Collection uuids (handle in brackets). "original" is the debate as spoken, mixed English/Hindi.
COLLECTIONS: dict[str, str] = {
    "original": "b2770639-c57b-4ba3-a9f1-57761c60d195",  # Lok Sabha Debates (Text) [28106]
    "english": "bba0ba48-e063-4938-94bb-f98e5a14b939",  # Text of Debates (English) [28108]
    "hindi": "2f438c44-92ca-4078-bea8-dd88c228c074",  # Lok Sabha Debates (Hindi) [28109]
}

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class ParseError(ValueError):
    """The API answered with a shape this module does not understand."""


@dataclass(frozen=True)
class SittingItem:
    uuid: str
    handle: str
    title: str
    date: str
    lok_sabha: int
    session: str
    language: str
    collection: str

    @property
    def url(self) -> str:
        return f"https://{HOST}/handle/{self.handle}"

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "url": self.url}


@dataclass(frozen=True)
class Bitstream:
    uuid: str
    name: str
    size: int
    md5: str
    content_url: str

    def filename(self, item: SittingItem) -> str:
        """Unique, path-safe local name: date, short bitstream id, sanitised source name."""
        if not _DATE.match(item.date):
            raise ValueError(f"unsafe sitting date {item.date!r}")
        safe = _SAFE.sub("_", self.name).strip("._") or "file.pdf"
        uid = _SAFE.sub("_", self.uuid[:8]).strip("._") or "x"
        return f"{item.date}_{uid}_{safe}"


def search_params(collection_uuid: str, lok_sabha: int, page: int) -> dict[str, str]:
    return {
        "scope": collection_uuid,
        "dsoType": "ITEM",
        "query": f"dc.identifier.loksabhanumber:{lok_sabha:02d}",
        "size": str(PAGE_SIZE),
        "page": str(page),
    }


def _first(metadata: dict[str, list[dict[str, Any]]], key: str, default: str = "") -> str:
    values = metadata.get(key) or []
    return str(values[0].get("value", default)) if values else default


def parse_item(obj: dict[str, Any], collection: str) -> SittingItem:
    try:
        md = obj["metadata"]
        ls = _first(md, "dc.identifier.loksabhanumber")
        date = _first(md, "dc.date.issued")
        if not _DATE.match(date):
            raise ValueError(f"sitting date {date!r} is not YYYY-MM-DD")
        return SittingItem(
            uuid=obj["uuid"],
            handle=obj["handle"],
            title=obj.get("name", ""),
            date=date,
            lok_sabha=int(ls),
            session=_first(md, "dc.identifier.sessionnumber"),
            language=_first(md, "dc.language.iso"),
            collection=collection,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ParseError(f"bad item object: {exc!r}") from exc


def parse_search_page(
    payload: dict[str, Any], collection: str
) -> tuple[list[SittingItem], int, int]:
    """Return (items, total_pages, total_elements) for one discover/search page."""
    try:
        result = payload["_embedded"]["searchResult"]
        page = result["page"]
        objects = result.get("_embedded", {}).get("objects", [])
        items = [parse_item(o["_embedded"]["indexableObject"], collection) for o in objects]
        return items, int(page["totalPages"]), int(page["totalElements"])
    except (KeyError, TypeError) as exc:
        raise ParseError(f"bad search page: {exc!r}") from exc


def parse_item_bitstreams(payload: dict[str, Any]) -> list[Bitstream]:
    """PDFs in the ORIGINAL bundle of an item fetched with ?embed=bundles/bitstreams."""
    try:
        bundles = payload["_embedded"]["bundles"]["_embedded"]["bundles"]
        found = []
        for bundle in bundles:
            if bundle.get("name") != "ORIGINAL":
                continue
            for bs in bundle["_embedded"]["bitstreams"]["_embedded"]["bitstreams"]:
                url = bs["_links"]["content"]["href"]
                if not url.startswith(f"https://{HOST}/") or not bs["name"].lower().endswith(".pdf"):
                    continue
                if not _UUID.match(str(bs["uuid"])):
                    raise ValueError(f"bitstream uuid {bs['uuid']!r} is not a UUID")
                checksum = bs.get("checkSum") or {}
                md5 = checksum.get("value", "") if checksum.get("checkSumAlgorithm") == "MD5" else ""
                found.append(Bitstream(bs["uuid"], bs["name"], int(bs["sizeBytes"]), md5, url))
        return found
    except (KeyError, TypeError, ValueError) as exc:
        raise ParseError(f"bad item bundles: {exc!r}") from exc
