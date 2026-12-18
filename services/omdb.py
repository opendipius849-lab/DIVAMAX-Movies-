"""OMDb ratings client.

Ported from jayrambhia/MovieRatings — the Flutter movie-ratings app that
looked up "what should I watch" ratings through the Open Movie Database.
The Retrofit interfaces in ``model/api/MovieApi.kt`` map 1:1 onto these
functions:

    GET /?apikey=..&i={imdbId}&plot=full     get_movie_info_by_id
    GET /?apikey=..&t={title}&plot=full      get_movie_info_by_title
    GET /?apikey=..&s={title}&page=1         search
    GET /?apikey=..&i={id}&season=N          season_episodes

Requires the optional ``OMDB_API_KEY`` environment variable (free keys at
https://www.omdbapi.com/apikey.aspx).  When the key is absent every helper
returns ``None`` so the site simply shows no OMDb block.
"""

import os
from urllib.parse import quote

from .http_json import ProviderError, fetch_json

_BASE = "https://www.omdbapi.com/"
_CACHE = {}
_CACHE_SECONDS = 900


def _api_key():
    return os.environ.get("OMDB_API_KEY", "").strip()


def available():
    return bool(_api_key())


def _fetch(params):
    key = _api_key()
    if not key:
        return None
    query = "&".join(f"{k}={quote(str(v), safe='')}" for k, v in params.items() if v not in (None, ""))
    url = f"{_BASE}?apikey={quote(key, safe='')}&{query}"
    payload = fetch_json(url, timeout=10, cache=_CACHE, cache_seconds=_CACHE_SECONDS)
    if not isinstance(payload, dict) or payload.get("Response") == "False":
        return None
    return payload


def _ratings(payload):
    """Normalise OMDb's Ratings list (ported from OmdbRating.convert())."""
    out = []
    for entry in payload.get("Ratings") or []:
        if isinstance(entry, dict) and entry.get("Source"):
            out.append({"source": str(entry.get("Source")), "value": str(entry.get("Value") or "")})
    return out


def _normalise(payload):
    if not payload:
        return None
    return {
        "imdb_id": str(payload.get("imdbID") or ""),
        "type": str(payload.get("Type") or ""),
        "title": str(payload.get("Title") or ""),
        "year": str(payload.get("Year") or ""),
        "released": str(payload.get("Released") or ""),
        "genre": str(payload.get("Genre") or ""),
        "director": str(payload.get("Director") or ""),
        "actors": str(payload.get("Actors") or ""),
        "plot": str(payload.get("Plot") or ""),
        "poster": str(payload.get("Poster") or ""),
        "runtime": str(payload.get("Runtime") or ""),
        "rated": str(payload.get("Rated") or ""),
        "language": str(payload.get("Language") or ""),
        "country": str(payload.get("Country") or ""),
        "awards": str(payload.get("Awards") or ""),
        "imdb_rating": str(payload.get("imdbRating") or ""),
        "imdb_votes": str(payload.get("imdbVotes") or ""),
        "total_seasons": payload.get("totalSeasons"),
        "ratings": _ratings(payload),
    }


def get_movie_info_by_id(imdb_id, plot="full"):
    """Look up a title by IMDb id — MovieApi.getMovieInfoWithImdb()."""
    imdb_id = (imdb_id or "").strip()
    if not imdb_id:
        return None
    try:
        return _normalise(_fetch({"i": imdb_id, "plot": plot}))
    except ProviderError:
        return None


def get_movie_info_by_title(title, year="", plot="full"):
    """Look up a title by name — MovieApi.getMovieInfo()."""
    title = (title or "").strip()[:200]
    if not title:
        return None
    try:
        return _normalise(_fetch({"t": title, "y": year, "plot": plot}))
    except ProviderError:
        return None


def search(title, page=1):
    """Title search — MovieApi.search()."""
    title = (title or "").strip()[:200]
    if not title:
        return []
    try:
        payload = _fetch({"s": title, "page": page})
    except ProviderError:
        return []
    if not payload:
        return []
    results = []
    for item in payload.get("Search") or []:
        if isinstance(item, dict):
            results.append(
                {
                    "imdb_id": str(item.get("imdbID") or ""),
                    "title": str(item.get("Title") or ""),
                    "year": str(item.get("Year") or ""),
                    "type": str(item.get("Type") or ""),
                    "poster": str(item.get("Poster") or ""),
                }
            )
    return results


def season_episodes(imdb_id, season):
    """Episode list for a season — MovieApi.getEpisodesList()."""
    imdb_id = (imdb_id or "").strip()
    if not imdb_id:
        return []
    try:
        payload = _fetch({"i": imdb_id, "season": season})
    except ProviderError:
        return []
    if not payload:
        return []
    episodes = []
    for item in payload.get("Episodes") or []:
        if isinstance(item, dict):
            episodes.append(
                {
                    "imdb_id": str(item.get("imdbID") or ""),
                    "episode": int(item.get("Episode") or 0) or None,
                    "title": str(item.get("Title") or ""),
                    "released": str(item.get("Released") or ""),
                }
            )
    return [e for e in episodes if e["episode"]]
