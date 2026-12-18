"""Streaming embed providers — adapted from pulkitpareek18/netflix.

The original ``script.js`` kept a global ``PLAYER_CONFIG``::

    embedMovieUrl: (tmdb) => `https://vidsrc.su/embed/movie/${tmdb}`
    embedTvUrl:    (tmdb, s, e) => `https://vidsrc.su/embed/tv/${tmdb}/${s}/${e}`

and earlier revisions of the same file linked results to 2embed::

    movie: https://www.2embed.cc/embed/{imdbId}
    tv:    https://www.2embed.cc/embedtv/{imdbId}&s=1&e=1

DIVAMAX keys both providers directly by IMDb id (vidsrc resolves ``tt``
ids as well as TMDB ids), so no TMDB lookup or third-party API key is
needed.  The original UI hint is preserved: when one player misbehaves the
viewer can switch providers from the corner of the player.
"""

import re

_IMDB_ID = re.compile(r"^tt\d{3,10}$")


def valid_imdb_id(imdb_id):
    """True when ``imdb_id`` looks like ``tt0133093``."""
    return bool(_IMDB_ID.match((imdb_id or "").strip()))


def _movie(providers, imdb_id):
    return [p["movie"].format(id=imdb_id) for p in providers]


def embed_urls(providers, media_type, imdb_id, season=1, episode=1):
    """Build the ordered list of player URLs for a title.

    ``providers`` is a list of dicts (see ``DEFAULT_PROVIDERS``) each with
    ``key``, ``label``, ``movie`` and ``tv`` format strings.
    """
    if not valid_imdb_id(imdb_id):
        return []
    if media_type == "tv":
        try:
            season = max(1, int(season))
        except (TypeError, ValueError):
            season = 1
        try:
            episode = max(1, int(episode))
        except (TypeError, ValueError):
            episode = 1
        return [
            {
                "key": p["key"],
                "label": p["label"],
                "url": p["tv"].format(id=imdb_id, s=season, e=episode),
            }
            for p in providers
        ]
    return [
        {"key": p["key"], "label": p["label"], "url": p["movie"].format(id=imdb_id)}
        for p in providers
    ]


DEFAULT_PROVIDERS = [
    {
        "key": "vidsrc",
        "label": "Server 1 · Vidsrc",
        "movie": "https://vidsrc.su/embed/movie/{id}",
        "tv": "https://vidsrc.su/embed/tv/{id}/{s}/{e}",
    },
    {
        "key": "vidsrcto",
        "label": "Server 2 · Vidsrc.to",
        "movie": "https://vidsrc.to/embed/movie/{id}",
        "tv": "https://vidsrc.to/embed/tv/{id}/{s}/{e}",
    },
    {
        "key": "vidsrcxyz",
        "label": "Server 3 · Vidsrc.xyz",
        "movie": "https://vidsrc.xyz/embed/movie/{id}",
        "tv": "https://vidsrc.xyz/embed/tv/{id}/{s}/{e}",
    },
    {
        "key": "embedsu",
        "label": "Server 4 · Embed.su",
        "movie": "https://embed.su/embed/movie/{id}",
        "tv": "https://embed.su/embed/tv/{id}/{s}/{e}",
    },
    {
        "key": "2embed",
        "label": "Server 5 · 2Embed",
        "movie": "https://www.2embed.cc/embed/{id}",
        "tv": "https://www.2embed.cc/embedtv/{id}&s={s}&e={e}",
    },
]
