"""Tests for the New Movies section, using titles from, or modelled on, the real channels.

Nothing here touches the network.  Run: ./venv/bin/python tests/test_film_channels.py
"""

import io
import json
import os
import sys
import time
from urllib.error import HTTPError
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as divamax  # noqa: E402
from services import film_channels as fc  # noqa: E402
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


def feed(*entries):
    rows = "".join(
        f"<entry><yt:videoId>{vid}</yt:videoId><title>{escape(title)}</title>"
        f"<published>{date}T10:00:00+00:00</published></entry>" for vid, title, date in entries)
    return ('<?xml version="1.0" encoding="UTF-8"?><feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
            f'xmlns="http://www.w3.org/2005/Atom"><title>Videos</title>{rows}</feed>').encode()


def reset(answer):
    """Forget everything fetched so far and answer every request with ``answer``."""
    if fc._worker:
        fc._worker.join(10)
    fc._live.clear(), fc._next_check.clear(), fc._lookups.clear()
    fc._first_check_done.clear()
    fc._worker = None
    fc._get = answer


def offline(url):
    raise ProviderError("offline")


print("which uploads count as films:")
for key, title, expected in [
        ("goldmines", "हार्ट अटैक (Heart Attack) - साउथ रोमांटिक कॉमेडी हिंदी डब्ड मूवी इन 4K ULTRA HD | अदा शर्मा", True),
        ("goldmines", "एक और कयामत (Kantri) | Jr. NTR की साउथ एक्शन हिंदी डब्ड मूवी | हंसिका मोटवानी", True),
        ("goldmines", "Darshan का ऐसा एक्शन आपने पहले कभी नहीं देखा होगा | Viraat फिल्म का Best Action सीन", False),
        ("goldmines", "Samantha के सामने Nithya Menen ने जानबूझकर Allu Arjun को Kiss 💋 कर लिया | Son Of Satyamurthy Scene", False),
        ("goldmines", "देखते ही देखते घर से चांदी की चीजें चुरा ली | Kovai Sarala & Tanikella Bharani | Daringbaaz Lootere", False),
        ("movie-central", "Unstoppable Disasters Hit an Alaskan Town | Snowglobe Christmas | Full Christmas Disaster Movie", True),
        ("movie-central", "Vin Diesel & Paul Walker Burn Millions To Lure A Crime Lord Out | Fast Five | Movie Clip", False),
        ("uduak-isong", "MR FIXER - New Nollywood Movie starring Victory Michael, Omeche Oko", True),
        ("uduak-isong", "MR FIXER - New Nollywood Movie Teaser", False),
        ("ruth-kadiri", "HER MAJESTY - A HEAVY BURDEN IS SUDDENLY PLACED ON THE CROWN", True),
        ("ruth-kadiri", "ONCE UPON A VILLAGE 3", False),
        ("sonia-uche", "THE RISING coming tomorrow", False),
        ("vj-emmy", "Evil Corn (Bugaanga)vj Emmy", True),
        ("vj-emmy", "KYOTALI pt2 vj Emmy", True),
        ("vj-emmy", "13 April 2026", False),
        ("free-films-uganda", "CAUGHT IN ACT full of love, betraY @VJ-JoshK4NigerianMovies BY VJ EMMY 2026 LATEST UGANDAN MOVIE", True),
        ("free-films-uganda", "STIGMA EP01full episode @VJ-JoshK4NigerianMovies BY VJ EMMY 2026 LATEST UGANDAN MOVIE", False),
        ("free-films-uganda", "VENNAl ep05", False),
        ("free-films-uganda", "VENNA Part 5 @VJ-JoshK4NigerianMovies BY VJ EMMY 2026 LATEST UGANDAN MOVIE", False),
        ("free-films-uganda", "\"SEX ME\" FULL SHORT MOVIE @VJ-JoshK4NigerianMovies BY VJ EMMY 2025 LATEST UGANDAN MOVIE", False),
        ("popcornflix", "Halo 4: Forward Unto Dawn | FULL MOVIE | Action, Sci Fi | Master Cheif", True)]:
    check(f"{key}: {title[:44]} -> {expected}", fc.is_full_film(title, fc._BY_KEY[key]) is expected)

print("starter list:")
seeded = [(key, film) for key, rows in fc._SEED.items() for film in rows]
check("has films in every group", {film["group"] for _, film in seeded} == set(fc.GROUPS))
check("ids are valid and unique", len({f["id"] for _, f in seeded}) == len(seeded) and all(
    fc.YOUTUBE_ID.fullmatch(f["id"]) or fc.PEERTUBE_ID.fullmatch(f["id"]) for _, f in seeded))
check("every title passes the film filter", all(
    fc.is_full_film(film["title"], fc._BY_KEY[key]) for key, film in seeded))

print("reading feeds:")
artflix = fc._BY_KEY["artflix"]
found = fc.parse_youtube_feed(feed(
    ("AAAAAAAAAAA", "Notorious | 1946 | Colorized", "2026-12-20"),
    ("BBBBBBBBBBB", "Notorious | 1946 | Cary Grant", "2026-12-19"),
    ("bad id", "Some Film", "2026-12-18")), artflix)
check("second copy and bad id dropped", [f["id"] for f in found] == ["AAAAAAAAAAA"])
try:
    fc.parse_youtube_feed(b"<html>not a feed", artflix)
    check("broken feed raises ProviderError", False)
except ProviderError:
    check("broken feed raises ProviderError", True)
blender = fc._BY_KEY["blender"]
row = {"shortUUID": "8B5QmoLSS3mWJ4fmZZu3Ye", "name": "Spring - Blender Open Movie", "duration": 464,
       "publishedAt": "2019-06-26T14:54:03.643Z", "thumbnails": [
           {"width": 200, "aspectRatio": "16:9", "fileUrl": fc.BLENDER_HOST + "/t.jpg"}]}
found = fc.parse_peertube_list(json.dumps({"data": [
    row, {**row, "duration": 60}, {**row, "name": "The Making of Spring"}]}), blender)
check("short and making-of dropped", len(found) == 1 and found[0]["thumb"].endswith("/t.jpg"))

print("catalogue updates:")
requested = []


def one_new_film(url):
    requested.append(url)
    if "UULFbvdwZvZgdl" in url:
        return feed(("NEWNEWNEW01", "FRESH FILM - Nigerian Movies 2026", "2026-12-23"))
    raise ProviderError("offline")


reset(one_new_film)
rows = fc.films(group="nollywood", wait=10)
fc._worker.join(10)
check("new upload appears first, starter films stay", rows[0]["id"] == "NEWNEWNEW01" and len(rows) > 20)
check("only long uploads are requested", all("playlist_id=UULF" in u for u in requested if "youtube" in u))
check("one request per checked channel", len(requested) == len([c for c in fc.CHANNELS if c.get("id") or c.get("peertube")]))
before = len(requested)
fc.films()
check("not asked again while fresh", len(requested) == before)
check("failed channel retried sooner", fc._next_check["filmrise"] < fc._next_check["omoni-oboli"])
check("search matches whole word starts", fc.films(query="fresh film") and not fc.films(query="resh"))
check("home mix covers several groups", len({f["group"] for f in fc.highlights(6)}) == 6)

release = []


def hang(url):
    while not release:
        time.sleep(0.02)
    raise ProviderError("offline")


reset(hang)
started = time.time()
fc.highlights(18)
check("home page never waits for the feeds", time.time() - started < 0.5)
started = time.time()
fc.films(wait=0.3)
check("list page waits only as long as asked", 0.2 < time.time() - started < 1)
release.append(True)

print("pages:")
client = divamax.app.test_client()
reset(offline)
html = client.get("/new-movies").get_data(as_text=True)
check("sections shown", all(escape(label) in html for label in fc.GROUPS.values()))
check("YouTube terms and privacy linked", "youtube.com/t/terms" in html and "policies.google.com/privacy" in html)
html = client.get("/new-movies?q=captain+alex").get_data(as_text=True)
check("search finds the film", "/new-movies/KEoGrbKAyKE" in html and "1 film matching" in html)
resp = client.get("/new-movies?q=%3Cscript%3Ex")
html = resp.get_data(as_text=True)
check("no match offers other films", resp.status_code == 200 and "We don’t have" in html and "film-card" in html)
check("search text is escaped", "<script>x" not in html)
check("unknown group ignored", client.get("/new-movies?group=nope").status_code == 200)
html = client.get("/").get_data(as_text=True)
check("home row present", 'id="row-new-films"' in html and html.count("film-card") >= 18)

resp = client.get("/new-movies/KEoGrbKAyKE")
html = resp.get_data(as_text=True)
check("watch page plays the YouTube embed", resp.status_code == 200 and "https://www.youtube.com/embed/KEoGrbKAyKE" in html)
check("referrer sent to the player", 'referrerpolicy="strict-origin-when-cross-origin"' in html)
html = client.get("/new-movies/8B5QmoLSS3mWJ4fmZZu3Ye").get_data(as_text=True)
check("watch page plays the Blender embed", "https://video.blender.org/videos/embed/8B5QmoLSS3mWJ4fmZZu3Ye" in html)

print("films not in the catalogue:")


def posted_by(handle):
    return lambda url: json.dumps({"title": "Old Film | Full Movie",
                                   "author_url": "https://www.youtube.com/@" + handle}).encode()


def gone(url):
    raise HTTPError(url, 404, "gone", {}, io.BytesIO())


reset(posted_by("FilmRiseMovies"))
check("older film from a listed channel plays", client.get("/new-movies/OLDOLDOLD01").status_code == 200)
reset(posted_by("SomeoneElse"))
check("film from any other channel refused", client.get("/new-movies/OLDOLDOLD02").status_code == 404)
reset(gone)
check("removed film is a 404", client.get("/new-movies/OLDOLDOLD03").status_code == 404)
reset(offline)
check("host down goes back to the list", client.get("/new-movies/OLDOLDOLD04").headers.get("Location") == "/new-movies")
check("malformed id is a 404", client.get("/new-movies/nope").status_code == 404)

# The catalogue checks channels in a background thread. Let it finish before
# the process exits, otherwise it can print while Python is shutting down and
# abort the run (exit 134) even though every check passed.
worker = getattr(fc, "_worker", None)
if worker is not None and worker.is_alive():
    worker.join(timeout=20)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
