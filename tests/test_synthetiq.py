"""Offline tests for the Synthetiq module integration (fit catalogue + MovieDB).

Patches the module's fetch seams (fetch_html / fetch_json / urlopen) with
recorded upstream payload shapes so the parser, resolver, allowlists and
DIVAMAX routes can be verified without network access (blocked in this
sandbox).  Run: ./venv/bin/python tests/test_synthetiq.py
"""

import json
import os
import sys
from urllib.error import URLError
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as divamax  # noqa: E402
from services import synthetiq  # noqa: E402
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


# Recorded upstream shapes -------------------------------------------------
SEARCH_HTML = """
<html><body>
<article class="poster-card" data-id="603" data-type="movie"
  data-title="The Matrix" data-poster="/storage/poster/m603.jpg">
  <a href="/home/movie/603-the-matrix-1999"><img src="/storage/poster/m603.jpg" alt="The Matrix"></a>
</article>
<article class="poster-card" data-id="1399" data-type="tv"
  data-title="Game of Thrones" data-poster="/storage/poster/t1399.jpg">
  <a href="/home/tv/1399-game-of-thrones"><img src="/storage/poster/t1399.jpg" alt="Game of Thrones"></a>
</article>
<article class="poster-card" data-id="666" data-type="movie"
  data-title="Definitely Not Adult XXX" data-poster="/storage/poster/m666.jpg">
  <a href="/home/movie/666-x"><img src="/storage/poster/m666.jpg"></a>
</article>
<a href="/home/movie/550-fight-club"><img src="/storage/poster/m550.jpg" alt="Fight Club"></a>
</body></html>
"""

RESOLVE_OK = {
    "success": True,
    "source": {"url": "https://dl.vidlove.cc/hls/the-matrix/master.m3u8",
               "label": "1080p", "source": "vidlove"},
    "subtitles": [
        {"label": "English", "file": "https://dl.vidlove.cc/subs/matrix-en.vtt"},
        {"label": "Français", "file": "//dl.vidlove.cc/subs/matrix-fr.vtt"},
        {"url": "not-a-url-drop-me"},
    ],
}

client = divamax.app.test_client()


def patch_html(payload):
    def fake(url, headers=None, timeout=12):
        if isinstance(payload, Exception):
            raise payload
        return payload
    synthetiq.fetch_html = fake


def patch_json(payload):
    def fake(url, **kwargs):
        if isinstance(payload, Exception):
            raise payload
        return payload
    synthetiq.fetch_json = fake


# ---------------- fit-module catalogue snapshot ---------------------------
print("fit catalogue:")
cat = synthetiq.fit_modules()
names = [m["name"] for m in cat["modules"]]
check("snapshot loads", len(cat["modules"]) == 6, f"got {len(cat['modules'])}")
check("six fit modules", names == ["YFlix", "Alpha-Movies", "DocumentaryArea",
                                   "MovieDB", "Movy", "X-Stream"], names)
check("upstream source recorded", "Synthetiq-Modules" in cat.get("source", ""))
check("MovieDB flagged recommended-free", any(
    m["name"] == "MovieDB" and m["version"].startswith("0.1.0") for m in cat["modules"]))
check("icons bundled locally", all(
    m["icon"].startswith("/static/icons/modules/") for m in cat["modules"] if m["icon"]))
check("Movy has no published icon -> empty", any(
    m["name"] == "Movy" and m["icon"] == "" for m in cat["modules"]))
for m in cat["modules"]:
    if m["icon"]:
        icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                 m["icon"].lstrip("/"))
        check(f"icon file exists: {m['name']}", os.path.exists(icon_path), icon_path)

# ---------------- card parser + search ------------------------------------
print("moviedb discovery:")
patch_html(SEARCH_HTML)
results = synthetiq.search_titles("matrix")
kinds_ids = [(r["kind"], r["tmdb_id"]) for r in results]
check("article cards parsed", ("movie", "603") in kinds_ids, kinds_ids)
check("tv card parsed", ("tv", "1399") in kinds_ids, kinds_ids)
check("anchor fallback parsed", ("movie", "550") in kinds_ids, kinds_ids)
check("adult titles filtered", all("666" != r["tmdb_id"] for r in results), results)
check("titles decoded", any(r["title"] == "The Matrix" for r in results),
      [r["title"] for r in results])
check("poster path kept", any(r["image"].endswith("m603.jpg") for r in results))
check("empty query -> []", synthetiq.search_titles("   ") == [])

patch_html(URLError("no route to host"))
synthetiq._CACHE.clear()  # a cached search would mask the failure
try:
    synthetiq.search_titles("matrix")
    check("network failure raises ProviderError", False)
except ProviderError:
    check("network failure raises ProviderError", True)

# ---------------- resolve + header fingerprint ----------------------------
print("moviedb resolve:")
headers = synthetiq._api_headers()
check("UA chrome fingerprint", "Chrome/137" in headers["User-Agent"], headers["User-Agent"])
check("Referer player.vidlove.cc", headers["Referer"] == "https://player.vidlove.cc/")
check("Origin player.vidlove.cc", headers["Origin"] == "https://player.vidlove.cc")

synthetiq._CACHE.clear()
patch_json(RESOLVE_OK)
resolved = synthetiq.resolve("movie", "603")
check("hls master url", resolved["url"].endswith("master.m3u8"), resolved["url"])
check("label", resolved["label"] == "1080p")
check("subs parsed", len(resolved["subs"]) == 2, resolved["subs"])
check("protocol-relative sub upgraded", resolved["subs"][1]["url"].startswith("https://"))
check("non-url sub dropped", all("not-a-url" not in s["url"] for s in resolved["subs"]))

synthetiq._CACHE.clear()
patch_json({"success": False})
try:
    synthetiq.resolve("movie", "603")
    check("missing url raises ProviderError", False)
except ProviderError:
    check("missing url raises ProviderError", True)

# tv URL shape
synthetiq._CACHE.clear()
seen_urls = []


def capture_json(url, **kwargs):
    seen_urls.append(url)
    return RESOLVE_OK


synthetiq.fetch_json = capture_json
synthetiq.resolve("tv", "1399", season=3, episode=7)
check("tv url carries season+episode",
      seen_urls and "/tv?id=1399&season=3&episode=7&mode=json" in seen_urls[0], seen_urls)

# ---------------- play flow -----------------------------------------------
print("moviedb play:")
synthetiq._CACHE.clear()
patch_html(SEARCH_HTML)
patch_json(RESOLVE_OK)
play = synthetiq.play("movie", "The Matrix")
check("resolved via title search", play["tmdb_id"] == "603", play)
check("matched title returned", play["matched_title"] == "The Matrix")
check("kind normalised", play["kind"] == "movie")

synthetiq._CACHE.clear()
play = synthetiq.play("tv", "Game of Thrones", season=2, episode=5)
check("tv search picks tv kind", play["kind"] == "tv" and play["tmdb_id"] == "1399", play)

synthetiq._CACHE.clear()
play = synthetiq.play("movie", "", tmdb_id="603")
check("direct tmdb id skips search", play["url"].startswith("https://"), play)

# ---------------- subtitle allowlist --------------------------------------
print("subtitle proxy:")
check("vidlove allowed", synthetiq.sub_proxy_allowed("https://dl.vidlove.cc/subs/a.vtt"))
check("vidzen allowed", synthetiq.sub_proxy_allowed("https://vidzen.fun/subs/a.vtt"))
check("evil host rejected", not synthetiq.sub_proxy_allowed("https://evil.example.com/a.vtt"))
check("localhost rejected", not synthetiq.sub_proxy_allowed("http://127.0.0.1:5000/a.vtt"))
check("garbage rejected", not synthetiq.sub_proxy_allowed("not a url"))

VTT = "WEBVTT\n\n1\n00:00:01.000 --> 00:00:04.000\nHello there.\n"


class _FakeResp:
    def __init__(self, payload):
        self._payload = payload

    def read(self, _n=-1):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


original_urlopen = synthetiq.urlopen
synthetiq.urlopen = lambda req, timeout=12: _FakeResp(VTT.encode("utf-8"))
check("webvtt accepted", synthetiq.fetch_subtitle("https://dl.vidlove.cc/subs/a.vtt").startswith("WEBVTT"))
synthetiq.urlopen = lambda req, timeout=12: _FakeResp(b"<html><script>steal()</script></html>")
try:
    synthetiq.fetch_subtitle("https://dl.vidlove.cc/subs/a.vtt")
    check("html rejected as subtitle", False)
except ProviderError:
    check("html rejected as subtitle", True)
try:
    synthetiq.fetch_subtitle("https://evil.example.com/a.vtt")
    check("fetch enforces allowlist", False)
except ProviderError:
    check("fetch enforces allowlist", True)
synthetiq.urlopen = original_urlopen

# ---------------- DIVAMAX routes ------------------------------------------
print("modules routes:")
resp = client.get("/modules")
html = resp.get_data(as_text=True)
check("/modules 200", resp.status_code == 200)
check("fit modules rendered", all(name in html for name in names), names)
check("source link rendered", "Synthetiq-Modules" in html)
check("MovieDB in-player badge", "In player" in html and "Watch ad-free" in html)
check("icons referenced locally", "/static/icons/modules/" in html)
check("nav has Sources", 'href="/modules"' in client.get("/").get_data(as_text=True))

print("modules api:")
resp = client.get("/api/modules/play")
check("play without title 400", resp.status_code == 400 and not resp.get_json()["ok"])

original_play = synthetiq.play
synthetiq.play = lambda kind, title, tmdb_id, season, episode: {
    "url": "https://dl.vidlove.cc/hls/x/master.m3u8", "label": "1080p",
    "subs": [{"label": "English", "url": "https://dl.vidlove.cc/subs/x.vtt"}],
    "tmdb_id": "603", "kind": kind, "matched_title": title,
}
resp = client.get("/api/modules/play?kind=movie&title=The+Matrix")
payload = resp.get_json()
check("play ok", resp.status_code == 200 and payload["ok"])
check("play returns hls url", payload["url"].endswith("master.m3u8"))
check("play returns subs", payload["subs"][0]["label"] == "English")

def boom(*a, **k):
    raise ProviderError("moviedb search failed: timed out")

synthetiq.play = boom
resp = client.get("/api/modules/play?title=Anything")
check("play provider error -> 502", resp.status_code == 502 and not resp.get_json()["ok"])
synthetiq.play = original_play

original_search = synthetiq.search_titles
synthetiq.search_titles = lambda q, limit=10: [{"kind": "movie", "tmdb_id": "603",
                                                "title": "The Matrix", "image": "", "year": 1999}]
resp = client.get("/api/modules/search?q=matrix")
payload = resp.get_json()
check("search ok", resp.status_code == 200 and payload["ok"] and payload["results"][0]["tmdb_id"] == "603")
resp = client.get("/api/modules/search")
check("empty query ok", resp.get_json()["results"] == [])
synthetiq.search_titles = original_search

resp = client.get("/api/modules/sub?url=" + quote("https://evil.example.com/x.vtt", safe=""))
check("sub evil host 400", resp.status_code == 400)

original_fetch_sub = synthetiq.fetch_subtitle
synthetiq.fetch_subtitle = lambda url: VTT
resp = client.get("/api/modules/sub?url=" + quote("https://dl.vidlove.cc/subs/a.vtt", safe=""))
check("sub served as vtt", resp.status_code == 200 and "text/vtt" in resp.headers.get("Content-Type", "")
      and resp.get_data(as_text=True).startswith("WEBVTT"))
synthetiq.fetch_subtitle = original_fetch_sub

# ---------------- watch page integration ----------------------------------
print("watch page wiring:")
resp = client.get("/stream/tt0133093?type=movie&title=The_Matrix")
html = resp.get_data(as_text=True)
check("native video element", 'id="nativePlayer"' in html)
check("MovieDB server button", 'data-native="moviedb"' in html and "MovieDB · ad-free" in html)
check("status element", 'id="nativeStatus"' in html)
js = client.get("/static/stream.js").get_data(as_text=True)
check("stream.js calls /api/modules/play", "/api/modules/play" in js)
check("stream.js loads vendored hls.js", "/static/hls.min.js" in js)
check("vendored hls.js exists", os.path.exists(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "hls.min.js")))
check("iframe servers still first fallback", "providerTemplates" in html and "iframe" in html)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
