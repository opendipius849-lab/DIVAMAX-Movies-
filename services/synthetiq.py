"""Synthetiq module integrations — the "fit ones" from kas021/Synthetiq-Modules.

Two parts:

1. **Fit-module catalogue** — ``data/synthetiq_fit.json`` is a snapshot of
   the English / original-audio movie modules selected from the upstream
   ``catalogue.json`` (Movies & TV, Documentaries). Rendered on /modules.

2. **MovieDB native player** — a server-side port of the readable module
   source ``sources/moviedb-wiki-v1/index.js`` shipped in that repo:

   - discovery: ``GET https://www.moviedb.wiki/home/search?q=…`` (HTML,
     card markup parsed with the same tolerant regexes as the module)
   - resolve:   ``GET https://api.vidlove.cc/{movie|tv}?id=<tmdb>[…]&mode=json``
     with the module's exact header fingerprint (UA + Referer/Origin on
     player.vidlove.cc) -> ``source.url`` (HLS master) + subtitles.

   Everything is fetched server-side (the module's own request shape), so
   the browser only ever talks to DIVAMAX.  Failures raise
   :class:`ProviderError` and the player falls back to iframe servers.
"""

import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

from .http_json import ProviderError, fetch_json

_SITE = "https://www.moviedb.wiki"
_API = "https://api.vidlove.cc"
_PLAYER_REF = "https://player.vidlove.cc/"
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36")

_CACHE = {}
_CACHE_SECONDS = 300

_FIT_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "data", "synthetiq_fit.json")

# Hosts allowed through the subtitle proxy (module's own media hosts only —
# keeps /api/modules/sub from becoming an open SSRF relay).
_SUBS_HOST_SUFFIXES = (".vidlove.cc", ".vidzen.fun", ".moviedb.wiki")


def fit_modules():
    """The curated module list for the /modules page."""
    try:
        with open(_FIT_FILE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {"source": "", "modules": []}


def _api_headers():
    # Exact fingerprint from apiHeaders() in the module source; bare
    # requests get 403 from every region without it.
    return {
        "User-Agent": _UA,
        "Referer": _PLAYER_REF,
        "Origin": "https://player.vidlove.cc",
        "Accept": "application/json",
    }


def _site_headers():
    return {
        "User-Agent": _UA,
        "Referer": _SITE + "/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }


def fetch_html(url, headers=None, timeout=12):
    """GET a page as text. Tests monkeypatch this seam (no network in CI)."""
    req = Request(url, headers=headers or _site_headers())
    with urlopen(req, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


# --------------------------------------------------------------------------
# Discovery — port of parseCards()/searchResults() (moviedb-wiki-v1)
# --------------------------------------------------------------------------
_ADULT_RE = re.compile(r"\b(porn|xxx|hentai(?!.*\bno\b)|jav\b|adult[\s-]?video)\b", re.I)
_CARD_ARTICLE_RE = re.compile(r"<article\b[^>]*poster-card[^>]*>([\s\S]*?)</article>", re.I)
_ANCHOR_RE = re.compile(r"<a\b([^>]*)href=\"([^\"]+)\"([^>]*)>", re.I)
_HREF_CARD_RE = re.compile(r"/home/(movie|tv)/(\d+)(?:-([^/?#\"]*))?", re.I)


def _clean(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def _decode_amp(text):
    return (text or "").replace("&amp;", "&").replace("&#38;", "&").replace("&quot;", '"')


def parse_cards(html):
    """Tolerant port of the module's card parser (article cards + anchors)."""
    out = []
    seen = set()
    if not html:
        return out

    # Primary: <article class=poster-card data-id=… data-type=… data-title=…>
    for match in _CARD_ARTICLE_RE.finditer(html):
        tag_end = match.group(0).find(">")
        tag = match.group(0)[: tag_end + 1] if tag_end >= 0 else ""
        id_m = re.search(r"data-id=(?:\"(\d+)\"|'?(\d+)'?)", tag)
        type_m = re.search(r"data-type=(?:\"(movie|tv)\"|'?(movie|tv)'?)", tag, re.I)
        title_m = re.search(r"data-title=\"([^\"]*)\"", tag) or re.search(r"data-title=([^\s>]+)", tag)
        poster_m = re.search(r"data-poster=\"([^\"]*)\"", tag) or re.search(r"data-poster=([^\s>]+)", tag)
        href_m = re.search(r"href=\"([^\"]*\/home\/(?:movie|tv)\/[^\"]+)\"", match.group(1)) \
            or re.search(r"href=\"([^\"]+)\"", tag)
        if not id_m or not title_m:
            continue
        item_id = id_m.group(1) or id_m.group(2)
        kind = (type_m.group(1) or type_m.group(2)).lower() if type_m else None
        if not kind and href_m:
            hk = re.search(r"/home/(movie|tv)/", href_m.group(1), re.I)
            kind = hk.group(1).lower() if hk else None
        if not kind:
            continue
        slug = ""
        if href_m:
            sm = re.search(r"/home/(?:movie|tv)/\d+-([^\"/?#]*)", href_m.group(1))
            slug = sm.group(1) if sm else ""
        key = f"/home/{kind}/{item_id}"
        if key in seen:
            continue
        seen.add(key)
        image = _decode_amp(poster_m.group(1)) if poster_m else ""
        out.append({"kind": kind, "tmdb_id": item_id, "title": _clean(title_m.group(1)),
                    "image": image, "year": None})

    # Fallback: plain anchors pointing at /home/{kind}/{id}[-slug]
    starts = []
    for m in _ANCHOR_RE.finditer(html):
        starts.append({"index": m.start(), "end": m.end(),
                       "attrs": m.group(1) + " " + m.group(3), "href": _decode_amp(m.group(2))})
    for i, start in enumerate(starts):
        href = start["href"] or ""
        id_m = _HREF_CARD_RE.search(href)
        if not id_m or re.search(r"/home/watch/", href, re.I):
            continue
        kind = id_m.group(1).lower()
        key = f"/home/{kind}/{id_m.group(2)}"
        if key in seen:
            continue
        chunk = html[start["end"]: start["end"] + 2500]
        close = re.search(r"</a>", chunk, re.I)
        if close:
            chunk = chunk[: close.start()]
        img = ""
        img_m = re.search(r"<img\b[^>]*>", chunk, re.I)
        if img_m:
            src_m = re.search(r"(?:data-pagespeed-lazy-src|data-src|data-lazy-src|data-original|src)=\"([^\"]+)\"",
                              img_m.group(0), re.I)
            if src_m:
                img = _decode_amp(src_m.group(1))
        if img and "/pagespeed_static/" in img:
            img = ""
        title = ""
        t_attr = re.search(r"title=\"([^\"]*)\"", start["attrs"], re.I)
        if t_attr and _clean(t_attr.group(1)):
            title = _clean(t_attr.group(1))
        if not title and img_m:
            alt_m = re.search(r"alt=\"([^\"]*)\"", img_m.group(0), re.I)
            if alt_m:
                title = _clean(alt_m.group(1))
        if not title:
            title = _clean(chunk)
        if len(title) < 2:
            continue
        year_m = re.search(r"\b(19|20)\d{2}\b", start["attrs"] + " " + chunk)
        seen.add(key)
        out.append({"kind": kind, "tmdb_id": id_m.group(2), "title": title,
                    "image": img, "year": int(year_m.group(0)) if year_m else None})
    return out


def search_titles(query, limit=10):
    """Search moviedb.wiki by title. Returns normalised card dicts."""
    query = (query or "").strip()[:120]
    if not query:
        return []
    url = f"{_SITE}/home/search?q={quote(query, safe='')}"
    cache_key = ("search", query.lower())
    cached = _CACHE.get(cache_key)
    if cached and time.time() - cached[0] < _CACHE_SECONDS:
        return cached[1]
    try:
        html = fetch_html(url, _site_headers())
    except (URLError, HTTPError, TimeoutError, OSError) as exc:
        # Keep the message user-safe — no raw socket/SSL internals.
        raise ProviderError("moviedb search failed (network unreachable)") from exc
    cards = [c for c in parse_cards(html)
             if not _ADULT_RE.search(c.get("title") or "")
             and not _ADULT_RE.search(c.get("image") or "")]
    # dedupe by tmdb id + kind, keep order
    uniq, keys = [], set()
    for card in cards:
        key = (card["kind"], card["tmdb_id"])
        if key in keys:
            continue
        keys.add(key)
        uniq.append(card)
        if len(uniq) >= limit:
            break
    _CACHE[cache_key] = (time.time(), uniq)
    return uniq


# --------------------------------------------------------------------------
# Resolve — port of callApi() + header fingerprint
# --------------------------------------------------------------------------
def resolve(kind, tmdb_id, season=1, episode=1):
    """One-call resolve -> ``{"url", "label", "subs": [...]}``."""
    kind = "tv" if str(kind).lower() == "tv" else "movie"
    tmdb_id = re.sub(r"\D", "", str(tmdb_id or ""))[:12]
    if not tmdb_id:
        raise ProviderError("missing tmdb id")
    try:
        season = max(1, int(season))
    except (TypeError, ValueError):
        season = 1
    try:
        episode = max(1, int(episode))
    except (TypeError, ValueError):
        episode = 1

    if kind == "tv":
        url = (f"{_API}/tv?id={quote(tmdb_id)}&season={season}"
               f"&episode={episode}&mode=json")
    else:
        url = f"{_API}/movie?id={quote(tmdb_id)}&mode=json"

    cache_key = ("resolve", url)
    cached = _CACHE.get(cache_key)
    if cached and time.time() - cached[0] < 60:
        return cached[1]

    try:
        payload = fetch_json(url, timeout=20, headers=_api_headers(),
                             cache=_CACHE, cache_seconds=60)
    except ProviderError as exc:
        # Normalise shared http_json errors (they may carry raw socket
        # internals) to a user-safe message for the player status line.
        raise ProviderError("moviedb resolve failed (network unreachable)") from exc
    source = (payload or {}).get("source") or {}
    stream_url = str(source.get("url") or "")
    if not stream_url.startswith("http"):
        raise ProviderError("no stream url in resolve response")

    subs = []
    for row in (payload or {}).get("subtitles") or []:
        if not isinstance(row, dict):
            continue
        sub_url = str(row.get("file") or row.get("url") or row.get("src") or "").strip()
        if sub_url.startswith("//"):
            sub_url = "https:" + sub_url
        if not sub_url.startswith("http"):
            continue
        subs.append({"label": str(row.get("label") or row.get("language") or "Subtitle")[:80],
                     "url": sub_url})
        if len(subs) >= 20:
            break

    result = {
        "url": stream_url,
        "label": str(source.get("label") or source.get("source") or "MovieDB")[:80],
        "subs": subs,
    }
    _CACHE[cache_key] = (time.time(), result)
    return result


def play(kind, title="", tmdb_id="", season=1, episode=1):
    """Full flow for the player: search by title when no TMDB id, then resolve.

    Returns ``{"url", "label", "subs", "tmdb_id", "kind", "matched_title"}``.
    """
    if not tmdb_id:
        query = (title or "").strip()
        if not query:
            raise ProviderError("no title or tmdb id")
        matches = search_titles(query, limit=8)
        want_kind = "tv" if str(kind).lower() == "tv" else "movie"
        # Prefer an exact kind match, then an exact-ish title match.
        ranked = [m for m in matches if m["kind"] == want_kind] or matches
        if not ranked:
            raise ProviderError("title not found on MovieDB")
        best = ranked[0]
        tmdb_id = best["tmdb_id"]
        kind = best["kind"]
        matched = best["title"]
    else:
        matched = title

    resolved = resolve(kind, tmdb_id, season, episode)
    resolved.update({"tmdb_id": str(tmdb_id), "kind": kind, "matched_title": matched})
    return resolved


def sub_proxy_allowed(url):
    """True when ``url`` belongs to the module's known media hosts."""
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return bool(host) and any(host == s.lstrip(".") or host.endswith(s) for s in _SUBS_HOST_SUFFIXES)


def fetch_subtitle(url, max_bytes=2_000_000):
    """Download a subtitle file for the /api/modules/sub proxy.

    Validates the host allowlist again (defence in depth), caps the size,
    and requires WebVTT-ish content so the endpoint can never be abused as
    a generic relay.
    """
    if not sub_proxy_allowed(url):
        raise ProviderError("subtitle host is not allowed")
    req = Request(url, headers={"User-Agent": _UA, "Referer": _PLAYER_REF})
    try:
        with urlopen(req, timeout=12) as response:
            raw = response.read(max_bytes + 1)
    except (URLError, HTTPError, TimeoutError, OSError) as exc:
        raise ProviderError("subtitle fetch failed (network unreachable)") from exc
    if len(raw) > max_bytes:
        raise ProviderError("subtitle file too large")
    text = raw.decode("utf-8-sig", errors="replace")
    head = text.lstrip()[:64].upper()
    if not (head.startswith("WEBVTT") or head.startswith("{") or "SUBRIP" in head
            or re.match(r"^\d{1,2}:\d{2}[:.]\d{2}", text.lstrip())):
        # SRT without BOM/label still passes the timestamp check above;
        # anything else is not a subtitle file.
        raise ProviderError("not a subtitle file")
    return text
