import json
from pathlib import Path

import httpx
import pytest

from atlas.scrape.crawl import crawl, crawl_matching, done_bitstreams
from atlas.scrape.eparlib import (
    ParseError,
    SittingItem,
    parse_item_bitstreams,
    parse_search_page,
    search_params,
)
from atlas.scrape.polite import PoliteClient

FIX = Path(__file__).parent / "fixtures" / "elibrary"


def load(name: str) -> dict:
    return json.loads((FIX / name).read_text())


def test_parse_search_page():
    items, pages, total = parse_search_page(load("search_page.json"), "original")
    assert (pages, total) == (2231, 6692)
    assert items[0].lok_sabha == 17
    assert items[0].date == "2023-01-31"
    assert items[0].session == "XI"
    assert items[0].url == "https://elibrary.sansad.in/handle/123456789/1467381"
    assert items[1].lok_sabha == 7


def test_parse_search_page_rejects_bad_shape():
    with pytest.raises(ParseError):
        parse_search_page({"oops": 1}, "original")


def test_parse_item_bitstreams_keeps_original_pdfs_only():
    streams = parse_item_bitstreams(load("item_embed.json"))
    assert [b.name for b in streams] == ["0406_16_I.pdf", "lsd_16_01_04-06-2014_english.pdf"]
    assert streams[0].size == 1240126
    assert streams[0].md5 == "b4ce0671f50b6765b93397c024b58d5d"


def test_parse_item_bitstreams_drops_foreign_hosts():
    payload = load("item_embed.json")
    bundle = payload["_embedded"]["bundles"]["_embedded"]["bundles"][0]
    bundle["_embedded"]["bitstreams"]["_embedded"]["bitstreams"][0]["_links"]["content"][
        "href"
    ] = "https://evil.example/x.pdf"
    assert len(parse_item_bitstreams(payload)) == 1


def test_filename_is_path_safe():
    item = SittingItem("u", "h", "t", "1962-04-16", 3, "I", "Original", "original")
    streams = parse_item_bitstreams(load("item_embed.json"))
    bad = streams[0].__class__("abcdef123", "../../etc/pass wd.pdf", 1, "", "x")
    assert "/" not in bad.filename(item)
    assert bad.filename(item).startswith("1962-04-16_abcdef12_")


def test_search_params_pads_lok_sabha():
    assert search_params("c", 3, 0)["query"] == "dc.identifier.loksabhanumber:03"


def test_polite_client_spaces_requests():
    clock = {"t": 0.0}
    sleeps: list[float] = []

    def sleep(s: float) -> None:
        sleeps.append(s)
        clock["t"] += s

    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={}))
    client = PoliteClient(client=httpx.Client(transport=transport), sleep=sleep,
                          clock=lambda: clock["t"])
    for _ in range(3):
        client.get("https://elibrary.sansad.in/x")
    assert sleeps == [1.0, 1.0]


def test_polite_client_refuses_fast_rate():
    with pytest.raises(ValueError):
        PoliteClient(min_interval=0.5)


def test_polite_client_retries_503():
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        return httpx.Response(503 if len(calls) == 1 else 200, json={})

    client = PoliteClient(client=httpx.Client(transport=httpx.MockTransport(handler)),
                          sleep=lambda s: None)
    assert client.get("https://elibrary.sansad.in/x").status_code == 200
    assert len(calls) == 2


def _fake_site(pdf: bytes):
    search = load("search_page.json")
    search["_embedded"]["searchResult"]["page"] = {"totalPages": 1, "totalElements": 1}
    objs = search["_embedded"]["searchResult"]["_embedded"]["objects"][:1]
    objs[0]["_embedded"]["indexableObject"]["metadata"]["dc.identifier.loksabhanumber"] = [
        {"value": "16"}]
    search["_embedded"]["searchResult"]["_embedded"]["objects"] = objs
    item = load("item_embed.json")
    hits: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        hits.append(req.url.path)
        if req.url.path.endswith("/discover/search/objects"):
            return httpx.Response(200, json=search)
        if "/core/items/" in req.url.path:
            return httpx.Response(200, json=item)
        return httpx.Response(200, content=pdf)

    return handler, hits


def test_crawl_writes_manifest_and_resumes(tmp_path: Path):
    handler, hits = _fake_site(b"%PDF-1.4 test")
    client = PoliteClient(client=httpx.Client(transport=httpx.MockTransport(handler)),
                          sleep=lambda s: None)
    first, _ = crawl(client, tmp_path, 16)
    assert (first.sittings, first.fetched, first.failed) == (1, 2, 0)
    rows = [json.loads(x) for x in (tmp_path / "manifest.jsonl").read_text().splitlines()]
    assert {r["http_status"] for r in rows} == {200}
    assert rows[0]["item"]["lok_sabha"] == 16 and len(rows[0]["sha256"]) == 64
    assert rows[0]["md5_ok"] is False  # fake bytes do not match the real checksum
    assert len(done_bitstreams(tmp_path / "manifest.jsonl")) == 2

    before = len(hits)
    second, _ = crawl(client, tmp_path, 16)
    assert (second.fetched, second.skipped) == (0, 2)
    assert len(hits) - before == 1  # listing cached; only the item lookup, no downloads


def test_crawl_stops_when_disk_is_low(tmp_path: Path):
    handler, hits = _fake_site(b"%PDF-1.4 test")
    client = PoliteClient(client=httpx.Client(transport=httpx.MockTransport(handler)),
                          sleep=lambda s: None)
    stats, _ = crawl(client, tmp_path, 16, min_free_gb=1e9)
    assert (stats.sittings, stats.fetched) == (1, 0)
    assert not any("/core/items/" in h for h in hits)


def test_unsafe_dates_are_rejected():
    payload = load("search_page.json")
    obj = payload["_embedded"]["searchResult"]["_embedded"]["objects"][0]
    obj["_embedded"]["indexableObject"]["metadata"]["dc.date.issued"] = [{"value": "../../x"}]
    with pytest.raises(ParseError):
        parse_search_page(payload, "original")
    item = SittingItem("u", "h", "t", "../../x", 3, "I", "Original", "original")
    bs = parse_item_bitstreams(load("item_embed.json"))[0]
    with pytest.raises(ValueError):
        bs.filename(item)


def test_crawl_matching_saves_hindi_in_its_own_folder(tmp_path: Path):
    handler, _ = _fake_site(b"%PDF-1.4 test")
    client = PoliteClient(client=httpx.Client(transport=httpx.MockTransport(handler)),
                          sleep=lambda s: None)
    _, chosen = crawl(client, tmp_path, 16, sample=5, metadata_only=True)
    hindi = crawl_matching(client, tmp_path, 16, chosen, "hindi")
    assert hindi.sittings == 1
    assert len(list((tmp_path / "eparlib" / "ls16" / "hindi").glob("*.pdf"))) == 2
