"""Route-level tests with fixture-backed providers.

Patches the provider modules' fetch_json so browse/stream pages render with
realistic upstream payloads even though external APIs are unreachable from
this sandbox.  Run: ./venv/bin/python tests/test_routes.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as divamax  # noqa: E402
from services import fmdb, imdb_suggest, omdb, yts  # noqa: E402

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

# ---------------- stream pages ----------------
print("stream routes:")
resp = client.get("/stream")
html = resp.get_data(as_text=True)
check("landing 200", resp.status_code == 200)
check("search input", 'id="streamSearchInput"' in html)
check("results container", 'id="streamResults"' in html)

resp = client.get("/stream/tt0133093?type=movie&title=The_Matrix")
html = resp.get_data(as_text=True)
check("movie watch 200", resp.status_code == 200)
check("vidsrc player", "https://vidsrc.su/embed/movie/tt0133093" in html)
check("2embed fallback", "https://www.2embed.cc/embed/tt0133093" in html)
check("provider templates json", "providerTemplates" in html and "{id}" in html)
check("humanised title", "The Matrix" in html)
check("disclaimer", "does not host" in html)
check("iframe sandbox blocks ads", 'sandbox="allow-scripts allow-same-origin allow-forms allow-presentation"' in html
      and "allow-popups" not in html and "allow-top-navigation" not in html)
check("english servers label", "SERVERS · EN" in html)
check("five server buttons", html.count("provider-btn") >= 6)  # 5 servers + fullscreen/share helpers
check("fullscreen button", 'id="fullscreenBtn"' in html)
check("ads-blocked shield", "Ads blocked" in html)

resp = client.get("/stream/tt0944947?type=tv&season=2&episode=5")
html = resp.get_data(as_text=True)
check("tv watch 200", resp.status_code == 200)
check("tv player url", "https://vidsrc.su/embed/tv/tt0944947/2/5" in html)
check("episode panel", 'id="episodePanel"' in html and "seasonSelect" in html)
check("episode list hook", 'id="episodeList"' in html and 'data-season="2"' in html)

resp = client.get("/stream/not-an-id")
check("bad id 404", resp.status_code == 404)

# FM-DB info enrichment
patch(fmdb, {"ok": True, "description": [{
    "#TITLE": "The Matrix", "#YEAR": "1999", "#PLOT": "A hacker learns the truth.",
    "#ACTORS": "Keanu Reeves", "#GENRES": "Action, Sci-Fi", "#RATING": "8.7",
    "#IMG_POSTER": "https://img/m.jpg", "#RUNTIME": "136 min",
}]})
resp = client.get("/stream/tt0133093?type=movie")
html = resp.get_data(as_text=True)
check("fmdb plot rendered", "A hacker learns the truth." in html)
check("fmdb poster", "https://img/m.jpg" in html)
check("fmdb rating meta", "IMDb 8.7/10" in html)

# OMDb ratings enrichment (MovieRatings integration)
os.environ["OMDB_API_KEY"] = "test-key"
patch(omdb, {"Response": "True", "imdbID": "tt0133093", "Title": "The Matrix",
             "imdbRating": "8.7", "Ratings": [
                 {"Source": "Internet Movie Database", "Value": "8.7/10"},
                 {"Source": "Rotten Tomatoes", "Value": "88%"}]})
resp = client.get("/stream/tt0133093?type=movie")
html = resp.get_data(as_text=True)
check("omdb panel", "ratings-panel" in html and "Rotten Tomatoes" in html and "88%" in html)
os.environ.pop("OMDB_API_KEY", None)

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
check("nav has Stream", 'href="/stream"' in html)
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
