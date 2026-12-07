"""A rate-limited HTTP client: one request per `min_interval` seconds, retries with backoff."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

USER_AGENT = (
    "ParliamentAtlas/0.1 (non-commercial academic research on Lok Sabha debates; "
    "https://github.com/vishalagar/house-of-the-people)"
)
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


@dataclass(frozen=True)
class Download:
    status: int
    bytes: int
    sha256: str
    md5: str


class PoliteClient:
    """Wraps httpx.Client so that every request, retries included, waits its turn."""

    def __init__(
        self,
        min_interval: float = 1.0,
        timeout: float = 120.0,
        max_retries: int = 4,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if min_interval < 1.0:
            raise ValueError("min_interval below 1 second breaks the crawl policy")
        self._min_interval = min_interval
        self._max_retries = max_retries
        self._sleep = sleep
        self._clock = clock
        self._last: float | None = None
        self._turn = threading.Lock()  # request starts stay min_interval apart across threads
        self._client = client or httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=timeout, follow_redirects=True
        )

    def close(self) -> None:
        self._client.close()

    def _wait_turn(self) -> None:
        with self._turn:
            if self._last is not None:
                gap = self._min_interval - (self._clock() - self._last)
                if gap > 0:
                    self._sleep(gap)
            self._last = self._clock()

    def _with_retries(self, action: Callable[[], httpx.Response | Download], url: str):
        for attempt in range(self._max_retries + 1):
            self._wait_turn()
            try:
                result = action()
            except httpx.TransportError as exc:
                if attempt == self._max_retries:
                    raise
                log.warning("transport error on %s (%s), retry %d", url, exc, attempt + 1)
            else:
                status = result.status_code if isinstance(result, httpx.Response) else result.status
                if status not in RETRY_STATUSES or attempt == self._max_retries:
                    return result
                log.warning("retryable status on %s, retry %d", url, attempt + 1)
            self._sleep(min(60.0, 5.0 * 2**attempt))
        raise AssertionError("unreachable")

    def get(self, url: str, params: dict[str, str] | None = None) -> httpx.Response:
        return self._with_retries(lambda: self._client.get(url, params=params), url)

    def head_bytes(self, url: str, n: int) -> bytes:
        """The first `n` bytes of `url` via an HTTP Range read (metadata probes, not downloads)."""
        if n <= 0:
            raise ValueError("n must be positive")
        headers = {"Range": f"bytes=0-{n - 1}"}
        resp = self._with_retries(lambda: self._client.get(url, headers=headers), url)
        if resp.status_code not in (200, 206):
            return b""
        return resp.content[:n]

    def download(self, url: str, dest: Path) -> Download:
        """Stream `url` to `dest` via a .part file; the file only appears when complete."""
        part = dest.with_suffix(dest.suffix + ".part")

        def fetch() -> Download:
            sha, md5, size = hashlib.sha256(), hashlib.md5(), 0
            with self._client.stream("GET", url) as resp:
                if resp.status_code != 200:
                    return Download(resp.status_code, 0, "", "")
                with part.open("wb") as fh:
                    for chunk in resp.iter_bytes(1 << 16):
                        fh.write(chunk)
                        sha.update(chunk)
                        md5.update(chunk)
                        size += len(chunk)
            return Download(200, size, sha.hexdigest(), md5.hexdigest())

        dest.parent.mkdir(parents=True, exist_ok=True)
        result = self._with_retries(fetch, url)
        if result.status == 200:
            part.replace(dest)
        else:
            part.unlink(missing_ok=True)
        return result
