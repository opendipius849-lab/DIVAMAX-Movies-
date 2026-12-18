"""Small stdlib JSON fetch helper shared by the provider clients."""

import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USER_AGENT = "DIVAMAX-Movies/2.0 (movie discovery & streaming site)"


class ProviderError(Exception):
    """Raised when an upstream provider cannot be reached or parsed."""


def fetch_json(url, timeout=10, headers=None, cache=None, cache_seconds=0):
    """GET ``url`` and decode JSON.

    ``cache`` (optional dict) plus ``cache_seconds`` give a simple in-memory
    TTL cache keyed by ``url``.  Raises :class:`ProviderError` on any
    network or decoding failure so callers can degrade gracefully.
    """
    if cache is not None and cache_seconds > 0:
        hit = cache.get(url)
        if hit and time.time() - hit[0] < cache_seconds:
            return hit[1]

    request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        request_headers.update(headers)

    try:
        req = Request(url, headers=request_headers)
        with urlopen(req, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
    except (URLError, HTTPError, TimeoutError, OSError) as exc:
        raise ProviderError(f"request failed: {exc}") from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProviderError(f"invalid JSON from {url}") from exc

    if cache is not None and cache_seconds > 0:
        cache[url] = (time.time(), payload)
    return payload
