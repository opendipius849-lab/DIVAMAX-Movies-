"""IMDb instant-search suggestion client.

Ported from the client-side search in pulkitpareek18/netflix
(``script.js`` -> ``fetchAndShow``), which queried::

    https://v3.sg.media-imdb.com/suggestion/x/{query}.json

through a CORS proxy.  DIVAMAX fetches the same endpoint server-side, so no
proxy is required.  The response shape (``{"d": [...]}``) is normalised into
plain dicts with the fields the site needs:

    imdb_id   e.g. "tt0133093"
    title     e.g. "The Matrix"
    subtitle  e.g. "1999 · Keanu Reeves"
    image     poster URL (low-resolution variant preferred, like the original)
    kind      "movie" | "tv" | "other"
"""

from .http_json import ProviderError, fetch_json

_BASE = "https://v3.sg.media-imdb.com/suggestion/x/{}.json"
_CACHE = {}
_CACHE_SECONDS = 900

# The original site rewrites "._V1_." to "._V1_QL75_UX160_." to fetch a
# smaller image for the result grid (optimisedImageUrl in script.js).
_LOW_RES = "._V1_QL75_UX160_."


def _optimise_image(url):
    if not url:
        return ""
    if "._V1_." in url:
        return url.replace("._V1_.", _LOW_RES, 1)
    return url


def _coerce(item):
    imdb_id = str(item.get("id") or "").strip()
    title = str(item.get("l") or "").strip()
    if not imdb_id or not imdb_id.startswith("tt") or not title:
        return None

    qid = str(item.get("qid") or item.get("qid") or "").lower()
    if qid in ("movie", "tvmovie", "tvshort", "videogame"):
        kind = "movie"
    elif qid in ("tvseries", "tvminiseries", "tvspecial"):
        kind = "tv"
    else:
        # The original filtered to movie/tvSeries only; we keep everything
        # else but tag it so the UI can label it correctly.
        kind = "other" if qid else ("movie" if len(title) else "other")

    image = ""
    info = item.get("i")
    if isinstance(info, dict):
        image = info.get("imageUrl") or info.get("image") or ""
    elif isinstance(info, str):
        image = info
    elif isinstance(item.get("img"), str):
        image = item.get("img")

    year = item.get("y")
    subtitle_bits = []
    if year:
        subtitle_bits.append(str(year))
    if item.get("s"):
        subtitle_bits.append(str(item.get("s")))

    return {
        "imdb_id": imdb_id,
        "title": title,
        "subtitle": " · ".join(subtitle_bits),
        "image": _optimise_image(str(image)),
        "kind": kind,
        "qid": qid,
    }


def search(query, limit=20):
    """Search IMDb suggestions for ``query``.

    Returns a list of normalised dicts.  Raises :class:`ProviderError`
    when IMDb cannot be reached.
    """
    query = (query or "").strip()[:80]
    if not query:
        return []

    from urllib.parse import quote

    url = _BASE.format(quote(query, safe=""))
    payload = fetch_json(url, timeout=8, cache=_CACHE, cache_seconds=_CACHE_SECONDS)
    items = payload.get("d") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise ProviderError("unexpected suggestion payload")

    results = []
    for item in items:
        if not isinstance(item, dict):
            continue
        coerced = _coerce(item)
        if coerced:
            results.append(coerced)
        if len(results) >= limit:
            break
    return results
