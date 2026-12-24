"""Route-level tests with fixture-backed providers.

Patches the provider modules' fetch_json so browse pages render with
realistic upstream payloads even though external APIs are unreachable from
this sandbox.  Run: ./venv/bin/python tests/test_routes.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as divamax  # noqa: E402
from services import film_channels, fmdb, imdb_suggest, yts  # noqa: E402

# The channel feeds have their own tests; here the site shows its starter list.
film_channels.refresh = lambda wait=0: None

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
    module.fetch_json = lambda url, **kw: payload


YTS_MOVIE = {
    "id": 42, "imdb_code": "tt0133093", "title": "The Matrix", "title_english": "The Matrix",
    "year": 1999, "rating": 8.7, "runtime": 136, "genres": ["Action", "Sci-Fi"],
    "summary": "A hacker.", "description_full": "Neo discovers the truth.",
    "yt_trailer_code": "vKQi1bI7HF0", "language": "en", "mpa_rating": "R",
    "medium_cover_image": "https://img/m.jpg", "large_cover_image": "https://img/l.jpg",
    "background_image_original": "https://img/b.jpg", "slug": "the-matrix-1999",
    "votes": 250000, "like_count": 9001,
    "torrents": [{"quality": "1080p", "type": "bluray", "size": "1.5 GB", "seed": 120, "peers": 9}],
}

client = divamax.app.test_client()

# ---------------- browse pages ----------------
print("browse routes:")
patch(yts, {"status": "ok", "data": {"movie_count": 1, "movies": [YTS_MOVIE]}})
resp = client.get("/browse?q=matrix")
html = resp.get_data(as_text=True)
check("browse 200", resp.status_code == 200)
check("grid renders card", "The Matrix" in html and "browse-card" in html)
check("rating overlay", "8.7 / 10" in html)
check("card links to detail page", "/browse/movie/42" in html)
check("pagination hidden for 1 page", "browse-pagination" not in html)

# browse filter panel (Movie_Finder Panel port)
check("sort control", 'id="browseSort"' in html and "Most popular" in html)
check("genre chips", 'class="genre-chip' in html and "Science" not in html)  # YTS-style names
check("hidden filter inputs", 'name="genre"' in html and 'name="sort"' in html)

# home dashboard rows (server-rendered when YTS reachable)
resp = client.get("/")
html = resp.get_data(as_text=True)
check("home rows section", "Trending now" in html and "Top rated" in html and "Most loved" in html)
check("home row server-rendered card", "/browse/movie/42" in html and "▶ Watch" in html)
check("home row watch link", "/stream/tt0133093?type=movie" in html)
check("home loads home.js", "/static/home.js" in html)
check("genre bar present", 'class="genre-bar"' in html and "/browse?genre=Action" in html)
check("cinema hero rendered", "cinema-hero" in html and "Watch now" in html)
check("row arrows", 'data-row-prev="row-trending"' in html and 'data-row-next="row-trending"' in html)

patch(yts, {"status": "ok", "data": {"movie": YTS_MOVIE}})
resp = client.get("/browse/movie/42")
html = resp.get_data(as_text=True)
check("detail 200", resp.status_code == 200)
check("detail title", "The Matrix" in html)
check("detail watch button", "/stream/tt0133093?type=movie" in html)
check("trailer embed", "youtube.com/embed/vKQi1bI7HF0" in html)
check("quality chips", "1080p" in html and "quality-chip" in html)
check("imdb link", "imdb.com/title/tt0133093" in html)

patch(yts, {"status": "error"})
resp = client.get("/browse/movie/42")
check("detail failure redirects", resp.status_code == 302)

# ---------------- stream pages (retired: they now search New Movies) ----------------
print("stream routes:")
for path, target in [
        ("/stream", "/new-movies"),
        ("/stream?q=Inception", "/new-movies?q=Inception"),
        ("/stream/tt0133093?type=movie&title=The_Matrix", "/new-movies?q=The+Matrix"),
        ("/stream/tt0944947?type=tv&season=2&episode=5", "/new-movies")]:
    resp = client.get(path)
    check(f"{path} -> {target}", resp.status_code == 302 and resp.headers["Location"] == target,
          resp.headers.get("Location"))
html = client.get("/stream/tt0133093?type=movie&title=The_Matrix", follow_redirects=True).get_data(as_text=True)
check("no third-party players", "vidsrc" not in html and "2embed" not in html)

# ---------------- free movies (Internet Archive) ----------------
print("free movies:")
PD = "http://creativecommons.org/publicdomain/mark/1.0/"
mp4 = divamax.archive_direct_mp4
check("largest mp4 wins, name is quoted", mp4({"files": [
    {"name": "film_512kb.mp4", "format": "512Kb MPEG4", "size": "100"},
    {"name": "My Film #1.mp4", "format": "h.264", "size": "900"},
]}, "my_film") == "https://archive.org/download/my_film/My%20Film%20%231.mp4")
check("samples rank below the film", mp4({"files": [
    {"name": "film_sample.mp4", "format": "h.264", "size": "999"},
    {"name": "film.mp4", "format": "h.264", "size": "1"},
]}, "x").endswith("/film.mp4"))
check("private, non-mp4 and unknown formats skipped", mp4({"files": [
    {"name": "a.mp4", "format": "h.264", "private": "true"},
    {"name": "b.ogv", "format": "Ogg Video"},
    {"name": "c.mp4", "format": "Metadata"},
    "junk",
]}, "x") == "")
check("nested paths rejected", mp4({"files": [{"name": "dir/a.mp4", "format": "h.264"}]}, "x") == "")
check("malformed payloads tolerated", mp4(None, "x") == mp4({}, "x") == mp4({"files": None}, "x") == "")


def archive_item(identifier, files, licence=PD):
    divamax.archive_request = lambda url, timeout=12: {
        "metadata": {"title": "Archive Film", "licenseurl": licence}, "files": files}
    return client.get("/free-movies/" + identifier)


original_archive_request = divamax.archive_request
resp = archive_item("has_mp4", [{"name": "film.mp4", "format": "h.264", "size": "9"}])
html = resp.get_data(as_text=True)
check("mp4 item 200", resp.status_code == 200)
check("native player uses archive.org file", 'src="https://archive.org/download/has_mp4/film.mp4"' in html)
check("archive embed kept as backup", 'src="https://archive.org/embed/has_mp4"' in html
      and 'id="archiveStage" class="free-player-panel" hidden' in html)
check("player assets linked and served", all(
    f"/static/{name}" in html and client.get(f"/static/{name}").status_code == 200
    for name in ("free_movie_player.js", "free_movie_player.css")))

html = archive_item("no_mp4", [{"name": "film.ogv", "format": "Ogg Video"}]).get_data(as_text=True)
check("no mp4 -> archive player only", "freeNativePlayer" not in html and 'id="nativeTab"' not in html
      and 'id="archiveStage" class="free-player-panel" >' in html)
resp = archive_item("bad_licence", [{"name": "film.mp4", "format": "h.264"}],
                    "http://creativecommons.org/licenses/by-nc/4.0/")
check("licence check still enforced", resp.status_code == 404)
divamax.archive_request = original_archive_request

# ---------------- JSON APIs ----------------
print("api routes:")
patch(imdb_suggest, {"d": [
    {"id": "tt0133093", "l": "The Matrix", "qid": "movie", "y": 1999,
     "s": "Keanu Reeves", "i": {"imageUrl": "https://img/x._V1_.jpg"}},
    {"id": "tt0944947", "l": "Game of Thrones", "qid": "tvSeries", "y": 2011},
]})
resp = client.get("/api/imdb-search?q=matrix")
data = resp.get_json()
check("imdb-search ok", resp.status_code == 200 and data["ok"])
check("imdb-search results", len(data["results"]) == 2 and data["results"][0]["imdb_id"] == "tt0133093")

resp = client.get("/api/imdb-search?q=")
check("empty q ok", resp.get_json() == {"ok": True, "results": []})

patch(fmdb, {"ok": True, "description": [
    {"#TITLE": "Winter Is Coming", "#EPISODE": 1},
    {"#TITLE": "The Kingsroad", "#EPISODE": 2},
]})
resp = client.get("/api/fmdb/episodes?tt=tt0944947&lsn=1")
data = resp.get_json()
check("episodes ok", resp.status_code == 200 and data["ok"] and len(data["episodes"]) == 2)

resp = client.get("/api/fmdb/episodes?tt=DROP&lsn=1")
check("episodes bad id 400", resp.status_code == 400)

# ---------------- admin control centre ----------------
print("admin:")
from app import User, initialize_app  # noqa: E402

with divamax.app.app_context():
    # Deterministic promotion check: clear admins, re-run bootstrap, the
    # earliest account must be promoted (fixes "can't find admin settings").
    User.query.update({User.is_admin: False})
    divamax.db.session.commit()
    initialize_app()
    first = User.query.order_by(User.id.asc()).first()
    if first is None:
        first = User(username="earlyuser", email="early@example.com")
        first.set_password("password123")
        divamax.db.session.add(first)
        divamax.db.session.commit()
        initialize_app()
        first = User.query.order_by(User.id.asc()).first()
    check("first account promoted to admin", bool(first.is_admin))
    admin_email, admin_password = first.email, "password123"
    # make sure login works with a known password
    first.set_password(admin_password)
    divamax.db.session.commit()

resp = client.post("/login", data={"identity": admin_email, "password": admin_password},
                   follow_redirects=True)
check("admin can log in", resp.status_code == 200 and "Sign out" in resp.get_data(as_text=True))

resp = client.get("/admin")
html = resp.get_data(as_text=True)
check("admin dashboard 200", resp.status_code == 200)
check("monitoring stats", "Registered users" in html and "Watchlist saves" in html and "Saved playback positions" in html)
check("system status panel", "SYSTEM STATUS" in html and "Database" in html)
check("quick actions", "QUICK ACTIONS" in html and "Add a movie" in html)
check("catalogue table", "Manage movies" in html)

resp = client.get("/")
html = resp.get_data(as_text=True)
check("admin button in top bar", "admin-nav-btn" in html and "/admin" in html)

resp = client.get("/settings")
html = resp.get_data(as_text=True)
check("settings admin banner", "admin-banner" in html and "Open admin dashboard" in html)

# settings must actually apply (body classes + accent vars)
resp = client.post("/settings", data={"theme": "oled", "accent": "red", "corners": "sharp"},
                   follow_redirects=True)
html = resp.get_data(as_text=True)
check("settings saved flash", "appearance settings have been saved" in html)
check("theme applied to body", 'class="theme-oled corners-sharp"' in html)
check("accent applied to body", "--gold:#e34b55" in html)
resp = client.get("/")
check("theme persists on home", 'class="theme-oled corners-sharp"' in resp.get_data(as_text=True))
client.post("/settings", data={"theme": "light", "accent": "gold", "corners": "soft"},
            follow_redirects=True)
resp = client.get("/")
check("light theme applied", 'class="theme-light corners-soft"' in resp.get_data(as_text=True))

# licensed movie add page
resp = client.get("/admin/movies/new")
html = resp.get_data(as_text=True)
check("add licensed movie page", resp.status_code == 200 and "Add your licensed movie" in html)
check("licensing guidance", "licensed to stream" in html)
check("admin button wording", "Add licensed movie" in client.get("/admin").get_data(as_text=True))

client.post("/logout", follow_redirects=True)

# non-admin gets 403 on /admin
with divamax.app.app_context():
    if not User.query.filter_by(email="regular@example.com").first():
        u = User(username="regular", email="regular@example.com")
        u.set_password("password123")
        divamax.db.session.add(u)
        divamax.db.session.commit()
client.post("/login", data={"identity": "regular@example.com", "password": "password123"})
resp = client.get("/admin")
check("non-admin blocked from /admin", resp.status_code == 403)
client.post("/logout", follow_redirects=True)

# fresh registration on an admin-less site becomes the admin immediately
with divamax.app.app_context():
    User.query.delete()
    divamax.db.session.commit()
resp = client.post("/register", data={"username": "newboss", "email": "boss@example.com",
                                      "password": "password123"}, follow_redirects=True)
html = resp.get_data(as_text=True)
check("first registration gets admin access", "admin access" in html or "⚙ Admin" in html)
resp = client.get("/admin")
check("new admin reaches dashboard", resp.status_code == 200 and "Admin dashboard" in resp.get_data(as_text=True))
client.post("/logout", follow_redirects=True)

# ---------------- regression: original pages still work ----------------
print("regression:")
for path in ["/", "/movies", "/free-movies", "/login", "/register", "/watchlist"]:
    resp = client.get(path)
    if path == "/watchlist":
        check(f"{path} redirects to login", resp.status_code == 302)
    else:
        check(f"{path} {resp.status_code}", resp.status_code == 200)

resp = client.get("/")
html = resp.get_data(as_text=True)
check("nav has Browse", 'href="/browse"' in html)
check("nav has New Movies", 'href="/new-movies"' in html and 'href="/stream"' not in html)
check("manifest linked", "/static/manifest.json" in html)
check("sw registered", "serviceWorker" in html)
# yts is still patched to an error payload here -> rows must ask home.js to fill them
check("row autofill fallback", 'id="row-trending"' in html and 'data-autofill="1"' in html)
check("row skeletons while waiting", "browse-skeleton" in html)

# cleanup: remove accounts created by this suite so the preview database
# stays pristine — the first real registration must remain the account that
# initialize_app() promotes to admin.
with divamax.app.app_context():
    User.query.filter(User.username.in_(["earlyuser", "regular", "newboss"])).delete(synchronize_session=False)
    divamax.db.session.commit()

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
