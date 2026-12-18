"""Free Movie Series DB (IMDbOT / FM-DB) client.

Integrated from TelegramPlayground/Free-Movie-Series-DB-API — a free,
key-less REST API for movie & series information:

    Base URL: https://imdb.iamidiotareyoutoo.com   (docs: /docs/index.html)

Endpoints used (as published by the project and its integrations):

    GET /search?q={query}              search titles
    GET /search?tt={imdb_id}[&lsn=N]   title details / season N episode list
    GET /photo/{numeric_imdb_id}       poster image
    GET /media/{numeric_imdb_id}       trailer media

All parsers are deliberately tolerant: upstream field names are prefixed
with ``#`` in the documented responses (``#TITLE``, ``#YEAR``, ``#IMDB_ID``),
but several public integrations also see plain-key variants, so both are
accepted.  Every helper raises :class:`ProviderError` on failure and the
routes degrade to a simple fallback UI.
"""

from urllib.parse import quote

from .http_json import ProviderError, fetch_json

_BASE = "https://imdb.iamidiotareyoutoo.com"
_CACHE = {}
_CACHE_SECONDS = 600


def _get(mapping, *keys):
    """Fetch the first present key from ``mapping`` (``#``-prefixed or plain)."""
    if not isinstance(mapping, dict):
        return None
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def _as_items(payload):
    """Normalise a response into a list of record dicts."""
    if isinstance(payload, list):
        return [p for p in payload if isinstance(p, dict)]
    if isinstance(payload, dict):
        desc = payload.get("description")
        if isinstance(desc, list):
            return [p for p in desc if isinstance(p, dict)]
        if isinstance(desc, dict):
            return [desc]
        return [payload]
    return []


def _str(value, limit=2500):
    if value is None:
        return ""
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value[:6])
    return str(value)[:limit]


def search(query, limit=12):
    """Title search.  Returns normalised result dicts."""
    query = (query or "").strip()[:120]
    if not query:
        return []
    url = f"{_BASE}/search?q={quote(query, safe='')}"
    payload = fetch_json(url, timeout=10, cache=_CACHE, cache_seconds=_CACHE_SECONDS)
    results = []
    for item in _as_items(payload):
        imdb_id = _str(_get(item, "#IMDB_ID", "IMDB_ID", "imdb_id", "id"), 16)
        title = _str(_get(item, "#TITLE", "TITLE", "title", "name"), 200)
        if not title:
            continue
        results.append(
            {
                "imdb_id": imdb_id,
                "title": title,
                "year": _str(_get(item, "#YEAR", "YEAR", "year"), 16),
                "image": _str(_get(item, "#IMG_POSTER", "IMG_POSTER", "poster", "image"), 600),
                "url": _str(_get(item, "#IMDB_URL", "IMDB_URL", "url"), 300),
            }
        )
        if len(results) >= limit:
            break
    return results


def title_info(imdb_id):
    """Detailed info for one IMDb id (``tt0133093``).  Returns dict or None."""
    imdb_id = _normalise_id(imdb_id)
    if not imdb_id:
        return None
    url = f"{_BASE}/search?tt={imdb_id}"
    payload = fetch_json(url, timeout=12, cache=_CACHE, cache_seconds=_CACHE_SECONDS)
    items = _as_items(payload)
    if not items:
        return None
    item = items[0]
    return {
        "imdb_id": _str(_get(item, "#IMDB_ID", "IMDB_ID", "imdb_id") or imdb_id, 16),
        "title": _str(_get(item, "#TITLE", "TITLE", "title", "name"), 200),
        "year": _str(_get(item, "#YEAR", "YEAR", "year"), 16),
        "plot": _str(_get(item, "#PLOT", "#SYNOPSIS", "PLOT", "plot", "description", "description_full")),
        "actors": _str(_get(item, "#ACTORS", "ACTORS", "actors", "stars"), 400),
        "genres": _str(_get(item, "#GENRES", "#GENRE", "GENRES", "genres", "genre"), 200),
        "director": _str(_get(item, "#DIRECTOR", "DIRECTOR", "director"), 200),
        "runtime": _str(_get(item, "#RUNTIME", "#DURATION", "RUNTIME", "runtime"), 60),
        "rating": _str(_get(item, "#RATING", "#IMDB_RATING", "RATING", "rating", "imdbRating"), 20),
        "image": _str(_get(item, "#IMG_POSTER", "IMG_POSTER", "poster", "image"), 600),
        "url": _str(_get(item, "#IMDB_URL", "IMDB_URL", "url") or f"https://www.imdb.com/title/{imdb_id}/", 300),
    }


def season_episodes(imdb_id, season):
    """Episode list for one season of a series.

    Returns a list of ``{"episode": int, "title": str}``.  Raises
    :class:`ProviderError` when upstream fails; callers fall back to manual
    season/episode inputs.
    """
    imdb_id = _normalise_id(imdb_id)
    try:
        season = max(1, int(season))
    except (TypeError, ValueError):
        season = 1
    if not imdb_id:
        raise ProviderError("missing imdb id")

    url = f"{_BASE}/search?tt={imdb_id}&lsn={season}"
    payload = fetch_json(url, timeout=15, cache=_CACHE, cache_seconds=_CACHE_SECONDS)

    episodes = []
    for item in _as_items(payload):
        number = _get(
            item,
            "#EPISODE", "#EPISODE_NUMBER", "#EPISODE_NO", "#EPNUM",
            "EPISODE", "episode_number", "episode", "epnum",
        )
        title = _str(_get(item, "#TITLE", "#EPISODE_TITLE", "TITLE", "episode_title", "title", "name"), 200)
        try:
            number = int(str(number).strip())
        except (TypeError, ValueError):
            # Skip records without a usable episode number (e.g. the show
            # header record some payloads include).
            continue
        episodes.append({"episode": number, "title": title or f"Episode {number}"})

    episodes.sort(key=lambda ep: ep["episode"])
    if not episodes:
        raise ProviderError("no episodes parsed for season")
    return episodes


def poster_url(imdb_id):
    """Poster URL via ``/photo/{id}`` (numeric id, without the ``tt``)."""
    imdb_id = _normalise_id(imdb_id)
    if not imdb_id:
        return ""
    numeric = imdb_id[2:] if imdb_id.startswith("tt") else imdb_id
    url = f"{_BASE}/photo/{quote(numeric, safe='')}"
    try:
        payload = fetch_json(url, timeout=10, cache=_CACHE, cache_seconds=_CACHE_SECONDS)
    except ProviderError:
        return ""
    items = _as_items(payload)
    if not items:
        return ""
    found = _get(items[0], "#URL", "#IMG", "url", "image", "#IMG_POSTER", "IMG_POSTER")
    return _str(found, 600)


def trailer_url(imdb_id):
    """Trailer media URL via ``/media/{id}`` (numeric id)."""
    imdb_id = _normalise_id(imdb_id)
    if not imdb_id:
        return ""
    numeric = imdb_id[2:] if imdb_id.startswith("tt") else imdb_id
    url = f"{_BASE}/media/{quote(numeric, safe='')}"
    try:
        payload = fetch_json(url, timeout=10, cache=_CACHE, cache_seconds=_CACHE_SECONDS)
    except ProviderError:
        return ""
    items = _as_items(payload)
    if not items:
        return ""
    found = _get(items[0], "#URL", "#SRC", "#TRAILER", "url", "src", "trailer", "#EMBED")
    return _str(found, 600)


def _normalise_id(imdb_id):
    imdb_id = (imdb_id or "").strip().lower()
    if not imdb_id:
        return ""
    if imdb_id.isdigit():
        return "tt" + imdb_id
    if imdb_id.startswith("tt") and imdb_id[2:].isdigit() and 3 <= len(imdb_id[2:]) <= 10:
        return imdb_id
    return ""
