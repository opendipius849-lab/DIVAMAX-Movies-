"""Offline tests for the provider clients ported from the reference repos.

Patches each module's fetch_json with recorded upstream payload shapes so
parsers can be verified without network access (blocked in this sandbox).
Run: ./venv/bin/python tests/test_providers.py
"""

import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import embeds, fmdb, imdb_suggest, omdb, yts  # noqa: E402
from services.http_json import ProviderError  # noqa: E402

PASS = 0
FAIL = 0


def check(name, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  ok  {name}")
    else:
        FAIL += 1
        print(f" FAIL {name} {detail}")


def patch(module, payload):
    def fake(url, **kwargs):
        if isinstance(payload, Exception):
            raise payload
        return payload
    module.fetch_json = fake


# ---------------- IMDb suggestion (pulkitpareek18/netflix) ----------------
print("imdb_suggest:")
SUGGEST = {
    "d": [
        {"id": "tt0133093", "l": "The Matrix", "qid": "movie", "y": 1999,
         "s": "Keanu Reeves", "i": {"imageUrl": "https://m.media-amazon.com/images/M/x.jpg._V1_.jpg"}},
        {"id": "tt0944947", "l": "Game of Thrones", "qid": "tvSeries", "y": 2011,
         "s": "Emilia Clarke", "i": {"imageUrl": "https://m.media-amazon.com/images/M/got.jpg._V1_.jpg"}},
        {"id": "nm0000206", "l": "Keanu Reeves", "qid": "name"},   # must be dropped
        {"l": "Broken without id"},                                  # must be dropped
    ]
}
patch(imdb_suggest, SUGGEST)
results = imdb_suggest.search("matrix")
check("filters to tt-ids only", len(results) == 2, f"got {len(results)}")
check("kind movie", results[0]["kind"] == "movie")
check("kind tv", results[1]["kind"] == "tv")
check("low-res image rewrite", "QL75_UX160_" in results[0]["image"], results[0]["image"])
check("subtitle year+actor", results[0]["subtitle"] == "1999 · Keanu Reeves", results[0]["subtitle"])
check("empty query returns []", imdb_suggest.search("   ") == [])

patch(imdb_suggest, ProviderError("down"))
try:
    imdb_suggest.search("x")
    check("raises ProviderError on failure", False)
except ProviderError:
    check("raises ProviderError on failure", True)

# ---------------- YTS (JohnMwendwa/react-movies-app) ----------------
print("yts:")
YTS_LIST = {
    "status": "ok",
    "data": {
        "movie_count": 2,
        "movies": [
            {"id": 1, "imdb_code": "tt0133093", "title": "The Matrix", "title_english": "The Matrix",
             "year": 1999, "rating": 8.7, "runtime": 136, "genres": ["Action", "Sci-Fi"],
             "summary": "A hacker.", "description_full": "Full.", "yt_trailer_code": "vKQi1bI7HF0",
             "language": "en", "mpa_rating": "R", "medium_cover_image": "https://img/m.jpg",
             "large_cover_image": "https://img/l.jpg", "background_image_original": "https://img/b.jpg",
             "slug": "the-matrix-1999", "votes": 100, "like_count": 50,
             "torrents": [{"quality": "1080p", "type": "bluray", "size": "1.5 GB", "seed": 99, "peers": 5}]},
            {"id": 2, "title": "No rating movie", "rating": None, "genres": []},
        ],
    },
}
patch(yts, YTS_LIST)
data = yts.list_movies(page=1, query_term="matrix")
check("normalises list", len(data["movies"]) == 2)
check("total count", data["total"] == 2)
check("imdb_code kept", data["movies"][0]["imdb_code"] == "tt0133093")
check("rating float", data["movies"][0]["rating"] == 8.7)
check("None rating tolerated", data["movies"][1]["rating"] is None)
check("torrent normalised", data["movies"][0]["torrents"][0]["quality"] == "1080p")

patch(yts, {"status": "ok", "data": {"movie": YTS_LIST["data"]["movies"][0]}})
details = yts.movie_details(1)
check("details by id", details and details["slug"] == "the-matrix-1999")

patch(yts, {"status": "error"})
try:
    yts.list_movies()
    check("raises on non-ok", False)
except ProviderError:
    check("raises on non-ok", True)

# ---------------- FM-DB (TelegramPlayground/Free-Movie-Series-DB-API) ----
print("fmdb:")
SEARCH = {"ok": True, "description": [
    {"#TITLE": "The Matrix", "#YEAR": 1999, "#IMDB_ID": "tt0133093",
     "#ACTORS": "Keanu Reeves, Laurence Fishburne", "#IMG_POSTER": "https://img/m.jpg",
     "#IMDB_URL": "https://www.imdb.com/title/tt0133093/"},
    {"#TITLE": "The Matrix Reloaded", "#YEAR": 2003, "#IMDB_ID": "tt0234215"},
]}
patch(fmdb, SEARCH)
res = fmdb.search("matrix")
check("search parses # keys", len(res) == 2 and res[0]["title"] == "The Matrix")
check("search imdb id", res[0]["imdb_id"] == "tt0133093")

DETAIL = {"ok": True, "description": [{"#TITLE": "The Matrix", "#YEAR": "1999",
          "#PLOT": "A hacker learns the truth.", "#ACTORS": "Keanu Reeves",
          "#GENRES": "Action, Sci-Fi", "#DIRECTOR": "The Wachowskis",
          "#RUNTIME": "136 min", "#RATING": "8.7", "#IMG_POSTER": "https://img/m.jpg"}]}
patch(fmdb, DETAIL)
info = fmdb.title_info("tt0133093")
check("title_info plot", info["plot"].startswith("A hacker"))
check("title_info rating", info["rating"] == "8.7")
check("title_info genres", info["genres"] == "Action, Sci-Fi")
check("normalises bare numeric id", fmdb.title_info("0133093") is not None)
check("rejects junk id", fmdb.title_info("javascript:alert(1)") is None)

EPISODES = {"ok": True, "description": [
    {"#TITLE": "Winter Is Coming", "#EPISODE": 1, "#SEASON": 1},
    {"#TITLE": "The Kingsroad", "#EPISODE": 2, "#SEASON": 1},
    {"#TITLE": "Show header", "#SEASON": 1},   # no episode number -> skipped
]}
patch(fmdb, EPISODES)
eps = fmdb.season_episodes("tt0944947", 1)
check("episodes parsed", len(eps) == 2, eps)
check("episode numbers", [e["episode"] for e in eps] == [1, 2])
check("episode titles", eps[0]["title"] == "Winter Is Coming")

patch(fmdb, {"ok": True, "description": []})
try:
    fmdb.season_episodes("tt0944947", 9)
    check("raises when no episodes", False)
except ProviderError:
    check("raises when no episodes", True)

# plain-key variant (seen by other integrations)
patch(fmdb, {"description": [{"title": "Plain", "year": "2020", "imdb_id": "tt1234567",
                              "plot": "p", "rating": "7.0"}]})
info2 = fmdb.title_info("tt1234567")
check("plain-key variant parses", info2["title"] == "Plain" and info2["rating"] == "7.0")

# ---------------- OMDb (jayrambhia/MovieRatings) ----------------
print("omdb:")
OMDB = {"Response": "True", "imdbID": "tt0133093", "Type": "movie", "Title": "The Matrix",
        "Year": "1999", "Released": "31 Mar 1999", "Genre": "Action, Sci-Fi",
        "Director": "Lana Wachowski", "Writer": "Lilly Wachowski", "Actors": "Keanu Reeves",
        "Plot": "A hacker.", "Poster": "https://img/m.jpg",
        "Ratings": [{"Source": "Internet Movie Database", "Value": "8.7/10"},
                    {"Source": "Rotten Tomatoes", "Value": "88%"}],
        "imdbRating": "8.7", "imdbVotes": "1,000,000", "Runtime": "136 min",
        "Rated": "R", "Language": "English", "Country": "USA", "Awards": "Won 4 Oscars."}
patch(omdb, OMDB)
os.environ["OMDB_API_KEY"] = "test-key"
check("available with key", omdb.available())
m = omdb.get_movie_info_by_id("tt0133093")
check("normalises movie", m["title"] == "The Matrix" and m["imdb_rating"] == "8.7")
check("ratings list", len(m["ratings"]) == 2 and m["ratings"][1]["value"] == "88%")

os.environ.pop("OMDB_API_KEY", None)
check("unavailable without key", not omdb.available())
check("returns None without key", omdb.get_movie_info_by_id("tt0133093") is None)
os.environ["OMDB_API_KEY"] = "test-key"

# ---------------- Embed providers (pulkitpareek18/netflix) ----------------
print("embeds:")
check("valid id", embeds.valid_imdb_id("tt0133093"))
check("invalid id", not embeds.valid_imdb_id("ttabc;drop"))
check("invalid id 2", not embeds.valid_imdb_id("../../etc/passwd"))
movies = embeds.embed_urls(embeds.DEFAULT_PROVIDERS, "movie", "tt0133093")
check("five english servers", len(movies) == 5, len(movies))
check("movie urls", movies[0]["url"] == "https://vidsrc.su/embed/movie/tt0133093"
      and movies[1]["url"] == "https://vidsrc.to/embed/movie/tt0133093"
      and movies[3]["url"] == "https://embed.su/embed/movie/tt0133093"
      and movies[4]["url"] == "https://www.2embed.cc/embed/tt0133093")
check("server labels", movies[0]["label"].startswith("Server 1") and movies[4]["label"].startswith("Server 5"))
tv = embeds.embed_urls(embeds.DEFAULT_PROVIDERS, "tv", "tt0944947", season=2, episode=5)
check("tv urls", tv[0]["url"] == "https://vidsrc.su/embed/tv/tt0944947/2/5"
      and tv[2]["url"] == "https://vidsrc.xyz/embed/tv/tt0944947/2/5"
      and tv[4]["url"] == "https://www.2embed.cc/embedtv/tt0944947&s=2&e=5")
check("bad id -> no urls", embeds.embed_urls(embeds.DEFAULT_PROVIDERS, "movie", "nope") == [])

# ---------------- pagination window (react usePagination port) ------------
print("pagination:")
from app import _pagination_window  # noqa: E402  (also exercises app imports)

check("small total", _pagination_window(1, 3) == [1, 2, 3])
w = _pagination_window(1, 10)
check("window starts", w[0] == 1 and w[-1] == "…" and len(w) <= 7, w)
w = _pagination_window(5, 10)
check("middle window", 5 in w and "…" in w, w)
w = _pagination_window(10, 10)
check("end window", w[-1] == 10 and w[0] == "…", w)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
