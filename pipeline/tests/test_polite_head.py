import httpx
import pytest

from atlas.scrape.polite import PoliteClient


def _client(handler):
    return PoliteClient(client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None)


def test_head_bytes_sends_range_and_trims():
    seen = {}

    def handler(request):
        seen["range"] = request.headers.get("range")
        return httpx.Response(206, content=b"%PDF-1.4 abcdef")

    assert _client(handler).head_bytes("https://x/y.pdf", 4) == b"%PDF"
    assert seen["range"] == "bytes=0-3"


def test_head_bytes_returns_empty_on_error_status():
    assert _client(lambda r: httpx.Response(404)).head_bytes("https://x/y.pdf", 4) == b""


def test_head_bytes_rejects_non_positive():
    with pytest.raises(ValueError):
        _client(lambda r: httpx.Response(200)).head_bytes("https://x/y.pdf", 0)
