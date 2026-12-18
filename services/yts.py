"""YTS catalogue client.

Ported from JohnMwendwa/react-movies-app, which called::

    GET https://yts.mx/api/v2/list_movies.json?page={page}[&query_term={q}]
    GET https://yts.mx/api/v2/movie_details.json?movie_id={id}&with_images=true&with_cast=true

from ``src/contexts/searchMoviesContext.tsx`` and
``src/pages/MovieDetailsPage.tsx``.  Responses are normalised to the subset
DIVAMAX renders (grid cards, detail page and the ``imdb_code`` used to hand
the title to the streaming player).
"""

from urllib.parse import quote

from .http_json import ProviderError, fetch_json

_BASE = "https://yts.mx/api/v2"
_CACHE = {}
_CACHE_SECONDS = 300
_LIST_PAGE_SIZE = 20  # matches the React app's `limit`
LIST_PAGE_SIZE = _LIST_PAGE_SIZE  # public alias used by the browse route

# Sort keys accepted by the browse panel (ported from Movie_Finder's
# SORT_OPTIONS + YTS sort_by values).
SORT_KEYS = {
    "popular": "download_count",
    "rating": "rating",
    "year": "year",
    "title": "title",
    "likes": "like_count",
}
DEFAULT_SORT = "popular"


def _normalise_movie(item):
    if not isinstance(item, dict):
        return None
    genres = item.get("genres") or []
    if not isinstance(genres, list):
        genres = []
    torrents = item.get("torrents") or []
    if not isinstance(torrents, list):
        torrents = []
    rating = item.get("rating")
    try:
        rating_value = float(rating) if rating is not None else None
    except (TypeError, ValueError):
        rating_value = None
    return {
        "id": item.get("id"),
        "imdb_code": str(item.get("imdb_code") or ""),
        "title": str(item.get("title") or item.get("title_english") or "")[:180],
        "title_english": str(item.get("title_english") or item.get("title") or "")[:180],
        "year": item.get("year"),
        "rating": rating_value,
        "runtime": item.get("runtime"),
        "genres": [str(g) for g in genres],
        "summary": str(item.get("summary") or ""),
        "description_full": str(item.get("description_full") or ""),
        "synopsis": str(item.get("synopsis") or ""),
        "yt_trailer_code": str(item.get("yt_trailer_code") or ""),
        "language": str(item.get("language") or ""),
        "mpa_rating": str(item.get("mpa_rating") or ""),
        "poster": str(item.get("medium_cover_image") or item.get("small_cover_image") or ""),
        "poster_large": str(item.get("large_cover_image") or item.get("medium_cover_image") or ""),
        "background": str(item.get("background_image_original") or item.get("background_image") or ""),
        "slug": str(item.get("slug") or ""),
        "votes": item.get("votes"),
        "like_count": item.get("like_count"),
        "torrents": [
            {
                "quality": str(t.get("quality") or ""),
                "type": str(t.get("type") or ""),
                "size": str(t.get("size") or ""),
                "seed": t.get("seed"),
                "peers": t.get("peers"),
            }
            for t in torrents
            if isinstance(t, dict)
        ],
    }


def list_movies(page=1, query_term="", genre="", sort_by=""):
    """Return ``{"movies": [...], "page": n, "total": n, "limit": 20}``.

    ``genre`` filters by a YTS genre name (e.g. "Action"); ``sort_by`` is
    one of :data:`SORT_KEYS` (or a raw YTS sort value).
    """
    try:
        page = max(1, min(int(page), 200))
    except (TypeError, ValueError):
        page = 1
    query_term = (query_term or "").strip()[:120]
    genre = (genre or "").strip()[:40]
    sort_by = SORT_KEYS.get((sort_by or "").strip().lower(), (sort_by or "").strip().lower()[:30])

    url = f"{_BASE}/list_movies.json?page={page}&limit={_LIST_PAGE_SIZE}"
    if query_term:
        url += "&query_term=" + quote(query_term, safe="")
    if genre:
        url += "&genre=" + quote(genre, safe="")
    if sort_by:
        url += "&sort_by=" + quote(sort_by, safe="")

    payload = fetch_json(url, timeout=12, cache=_CACHE, cache_seconds=_CACHE_SECONDS)
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        raise ProviderError("YTS returned a non-ok status")

    data = payload.get("data") or {}
    raw_movies = data.get("movies") or []
    movies = [m for m in (_normalise_movie(item) for item in raw_movies) if m]
    try:
        total = int(data.get("movie_count") or 0)
    except (TypeError, ValueError):
        total = 0
    return {"movies": movies, "page": page, "total": total, "limit": _LIST_PAGE_SIZE}


def movie_details(movie_id):
    """Return normalised details for one YTS movie id (or ``None``)."""
    try:
        movie_id = int(movie_id)
    except (TypeError, ValueError):
        return None
    url = f"{_BASE}/movie_details.json?movie_id={movie_id}&with_images=true&with_cast=true"
    payload = fetch_json(url, timeout=12, cache=_CACHE, cache_seconds=_CACHE_SECONDS)
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        raise ProviderError("YTS returned a non-ok status")
    movie = (payload.get("data") or {}).get("movie")
    return _normalise_movie(movie) if movie else None
