"""New Movies: free full films from selected channels, played in their own player.

Two keyless sources feed this catalogue:

* YouTube channels run by the people who made the films, hold the rights to them
  or, for local Ugandan films, narrate them (VJs). Each channel has a public feed
  with its latest uploads, so new films show up here without anyone adding them
  by hand.
* Blender Studio's PeerTube server (video.blender.org), which publishes its open
  movies through a public API.

Only channels listed in ``CHANNELS`` can appear or play. Nothing is downloaded or
re-hosted: the browser plays each film in YouTube's or Blender's own embed.
"""

import json
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from .http_json import USER_AGENT, ProviderError

# Shown in this order on /new-movies.
GROUPS = {
    "uganda": "Ugandan films",
    "nollywood": "Nollywood",
    "world": "Hollywood & world cinema",
    "india": "Indian films",
    "classics": "Classics & westerns",
    "animation": "Animated shorts",
}

# id       YouTube channel id; its feed is read. Leave it out for channels that
#          mostly post other things, whose films are then listed only in the seed file.
# handle   the channel's @name, used to check who posted a film.
# require  a title must match this to count as a film (for channels that mix in clips).
# exclude  extra titles to skip for this channel.
CHANNELS = [
    {"key": "wakaliwood", "name": "Official Wakaliwood", "group": "uganda",
     "handle": "OfficialWakaliwood"},
    {"key": "mastermind", "name": "Mastermind Films UG", "group": "uganda",
     "handle": "mastermindfilmsug", "require": r"full movie"},
    # Ugandan productions only. Do not add VJ channels that narrate foreign films.
    {"key": "vj-emmy", "name": "VJ Emmy Official", "group": "uganda",
     "handle": "vjemmyofficialugandanmovie7680", "id": "UC92KdHtST6DyopR2Qs_vC8g",
     "require": r"vj emm"},  # every film has his name in the title; other uploads do not
    {"key": "free-films-uganda", "name": "Free Films Uganda", "group": "uganda",
     "handle": "freefilmsUG", "id": "UCyc2iLs9fuph8R1jSmxdnJA",
     "exclude": r"\bpart \d|\bsex\b"},  # parts of a series, and explicit titles

    {"key": "omoni-oboli", "name": "Omoni Oboli TV", "group": "nollywood",
     "handle": "OmoniOboliTv", "id": "UCbvdwZvZgdl-pPyomEmaEfg"},
    {"key": "ruth-kadiri", "name": "RuthKadiri247", "group": "nollywood",
     "handle": "RuthKadiri247", "id": "UCjcFNZE51DmSrGYBqixs0Ug",
     "exclude": r"once upon a village"},  # a series whose parts are not all marked "episode"
    {"key": "uchenna-mbunabo", "name": "Uchenna Mbunabo Tv", "group": "nollywood",
     "handle": "UCHENNAMBUNABOTV02", "id": "UCypAoMCRQuNL2RBwy-x4oQg"},
    {"key": "uche-nancy", "name": "Uche Nancy tv", "group": "nollywood",
     "handle": "UcheNancytv", "id": "UCzKrLr1ZD1uds-7c7vaSjVA"},
    {"key": "sonia-uche", "name": "Sonia Uche Tv", "group": "nollywood",
     "handle": "soniauchetv", "id": "UCHY9J0IWIWht6GqIBiLidBA"},
    {"key": "bimbo-ademoye", "name": "Bimbo Ademoye TV", "group": "nollywood",
     "handle": "bimboademoyetv", "id": "UCneM4DHHUWMVwmYktz8X46g",
     "exclude": r"teropi"},  # comedy skits
    {"key": "uche-montana", "name": "Uche Montana TV", "group": "nollywood",
     "handle": "UchemontanaTV", "id": "UCGRC6hm8mD8WqeY0auwrCrQ",
     "require": r"\bmovie\b"},
    {"key": "uduak-isong", "name": "Uduak Isong TV", "group": "nollywood",
     "handle": "UduakIsong", "id": "UCVVs7iCZgDTBi7nPs4m4ksg",
     "require": r"\b(?:movie|film|starring)\b"},

    {"key": "movie-central", "name": "Movie Central", "group": "world",
     "handle": "MovieCentral", "id": "UCGBzBkV-MinlBvHBzZawfLQ",
     "require": r"\b(?:movie|film|rom-com)\b"},
    {"key": "filmrise", "name": "FilmRise Movies", "group": "world",
     "handle": "FilmRiseMovies", "id": "UC8IHAQMuiJdY6ALuhG7iU8Q"},
    {"key": "popcornflix", "name": "Popcornflix", "group": "world",
     "handle": "Popcornflix", "id": "UCVFYikepF-avelvuIaQ_lHA",
     "require": r"full movie"},

    {"key": "shemaroo", "name": "Shemaroo Movies", "group": "india",
     "handle": "shemaroomovies", "id": "UCBOmfqgTZi7yDp4-3Lr_3lA",
     "require": r"\bmovie\b"},
    {"key": "goldmines", "name": "Goldmines", "group": "india",
     "handle": "GoldminesTelefilms", "id": "UCyoXW-Dse7fURq30EWl_CUA",
     "require": r"\bmovie\b|मूवी|\b4k\b|full hd"},

    {"key": "grjngo", "name": "Grjngo - Western Movies", "group": "classics",
     "handle": "GrjngoWesternMovies", "id": "UCyJYCQ6WaEMhdZAuPo799bA"},
    {"key": "artflix", "name": "Artflix - Movie Classics", "group": "classics",
     "handle": "ArtflixMovieClassics", "id": "UCNcUc5v0Kt5afE_jcbbZUBQ",
     "one_per_title": True},  # posts a colour and a black-and-white copy of each film
    {"key": "mosfilm", "name": "Mosfilm", "group": "classics",
     "handle": "Mosfilm_eng", "id": "UCm5U4zqpahzyNXBv5ZT51Jw",
     "require": r"\||\((?:19|20)\d\d\)|directed by"},
    {"key": "korean-classics", "name": "Korean Classic Film", "group": "classics",
     "handle": "KoreanFilm", "id": "UCvH6u_Qzn5RQdz9W198umDw",
     "require": r"/"},  # films carry a Korean and an English title

    {"key": "blender", "name": "Blender Open Movies", "group": "animation",
     "peertube": "blender_open_movies", "exclude": r"\bmaking[ -]of\b"},
]
_BY_KEY = {channel["key"]: channel for channel in CHANNELS}
_BY_HANDLE = {c["handle"].lower(): c for c in CHANNELS if c.get("handle")}

BLENDER_HOST = "https://video.blender.org"
BLENDER_MIN_SECONDS = 240

REFRESH_SECONDS = 3 * 3600   # how often a channel is checked for new films
RETRY_SECONDS = 15 * 60      # sooner when the last check failed
FETCH_TIMEOUT = 8
MAX_BYTES = 3_000_000
KEEP_PER_CHANNEL = 60
LOOKUP_SECONDS = 3600
MAX_LOOKUPS = 500

YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")
PEERTUBE_ID = re.compile(r"[1-9A-HJ-NP-Za-km-z]{20,24}")
SEED_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "data", "new_movies_seed.json")

# Uploads that are not the film itself: clips, episodes and adverts for a film.
_NOT_A_FILM = re.compile(
    r"\b(?:trailer|teaser|promo|clips?|scenes?|fragment|episodes?|ep\.?\s*\d+"
    r"|season\s*\d+|season finale|vlog|bts|behind the scenes|interview|reaction"
    r"|commentary|brand film|music video)\b"
    r"|सीन|코멘터리",
    re.IGNORECASE)
_ANNOUNCEMENT = re.compile(
    r"\bdropping\b|\bdrops (?:at|on|today|tomorrow)\b|\bnew movie alert\b|\bare (?:you )?ready\b"
    r"|\bshowing (?:soon|next|now|today|tomorrow|on)\b"
    r"|\bcoo?ming (?:soon|today|tomorrow|tonight|next|on|to you|to the channel|\d"
    r"|this (?:week|weekend|month|\w+day)"
    r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d)",
    re.IGNORECASE)

_ATOM = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def is_full_film(title, channel):
    """Judge from the title whether an upload is a whole film (feeds give no length)."""
    if not title or _NOT_A_FILM.search(title) or _ANNOUNCEMENT.search(title):
        return False
    if channel.get("exclude") and re.search(channel["exclude"], title, re.IGNORECASE):
        return False
    return not channel.get("require") or bool(re.search(channel["require"], title, re.IGNORECASE))


def _youtube_film(channel, video_id, title, published=""):
    return {
        "id": video_id, "title": title, "published": published,
        "channel": channel["name"], "group": channel["group"], "player": "YouTube",
        "channel_url": "https://www.youtube.com/@" + channel["handle"],
        "thumb": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
        "embed_url": f"https://www.youtube.com/embed/{video_id}?rel=0&playsinline=1",
        "source_url": f"https://www.youtube.com/watch?v={video_id}",
    }


def _blender_film(channel, video_id, title, published="", thumb=""):
    return {
        "id": video_id, "title": title, "published": published,
        "channel": channel["name"], "group": channel["group"], "player": "Blender",
        "channel_url": f"{BLENDER_HOST}/c/{channel['peertube']}",
        "thumb": thumb if thumb.startswith(BLENDER_HOST + "/") else "",
        "embed_url": f"{BLENDER_HOST}/videos/embed/{video_id}",
        "source_url": f"{BLENDER_HOST}/w/{video_id}",
    }


def _get(url):
    """GET ``url`` as bytes. Raises HTTPError as is and ProviderError for the rest."""
    try:
        with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=FETCH_TIMEOUT) as response:
            body = response.read(MAX_BYTES + 1)
    except HTTPError:
        raise
    except (URLError, TimeoutError, OSError) as exc:
        raise ProviderError(f"request failed: {exc}") from exc
    if len(body) > MAX_BYTES:
        raise ProviderError("response too large")
    return body


# ---------------------------------------------------------------- reading a channel

def parse_youtube_feed(body, channel):
    """Films in a YouTube Atom feed, newest first."""
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise ProviderError("invalid feed") from exc
    films, titles = [], set()
    for entry in root.findall("a:entry", _ATOM):
        video_id = (entry.findtext("yt:videoId", "", _ATOM) or "").strip()
        title = " ".join((entry.findtext("a:title", "", _ATOM) or "").split())
        if not YOUTUBE_ID.fullmatch(video_id) or not is_full_film(title, channel):
            continue
        if channel.get("one_per_title"):
            name = title.split("|")[0].strip().casefold()
            if name in titles:
                continue
            titles.add(name)
        published = (entry.findtext("a:published", "", _ATOM) or "").strip()
        films.append(_youtube_film(channel, video_id, title[:200], published))
    return films


def parse_peertube_list(body, channel):
    """Films in a PeerTube channel listing. Lengths are known here, so shorts are dropped."""
    try:
        rows = json.loads(body)["data"]
        films = []
        for row in rows:
            video_id = str(row.get("shortUUID") or "")
            title = " ".join(str(row.get("name") or "").split())
            if (not PEERTUBE_ID.fullmatch(video_id) or not is_full_film(title, channel)
                    or int(row.get("duration") or 0) < BLENDER_MIN_SECONDS):
                continue
            wide = [t for t in row.get("thumbnails") or [] if t.get("aspectRatio") == "16:9"]
            wide.sort(key=lambda t: abs(int(t.get("width") or 0) - 850))
            thumb = str(wide[0].get("fileUrl") or "") if wide else ""
            films.append(_blender_film(channel, video_id, title[:200],
                                       str(row.get("publishedAt") or ""), thumb))
        return films
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ProviderError("invalid PeerTube response") from exc


def fetch_channel(channel):
    if channel.get("peertube"):
        url = f"{BLENDER_HOST}/api/v1/video-channels/{channel['peertube']}/videos?count=50&sort=-publishedAt"
        return parse_peertube_list(_get(url), channel)
    # "UULF" + the id without "UC" is the channel's long uploads, leaving out Shorts.
    url = "https://www.youtube.com/feeds/videos.xml?playlist_id=UULF" + channel["id"][2:]
    return parse_youtube_feed(_get(url), channel)


# ---------------------------------------------------------------- the catalogue

def _load_seed():
    """Films that shipped with the site, so the page has something before the first check."""
    try:
        with open(SEED_FILE, encoding="utf-8") as handle:
            seed = json.load(handle)
    except (OSError, ValueError):
        return {}
    films = {}
    for key, rows in seed.items():
        channel = _BY_KEY.get(key)
        if channel:
            make = _blender_film if channel.get("peertube") else _youtube_film
            films[key] = [make(channel, **row) for row in rows]
    return films


_SEED = _load_seed()
_live = {}         # channel key -> films seen since the server started, newest first
_next_check = {}   # channel key -> time of the next check
_lookups = {}      # film id -> (time, film or None)
_lock = threading.Lock()
_worker = None
_first_check_done = threading.Event()


def _check_channel(channel):
    try:
        found = fetch_channel(channel)
    except Exception:  # one broken channel must not stop the others
        _next_check[channel["key"]] = time.time() + RETRY_SECONDS
        return
    new_ids = {film["id"] for film in found}
    older = [film for film in _live.get(channel["key"], []) if film["id"] not in new_ids]
    _live[channel["key"]] = (found + older)[:KEEP_PER_CHANNEL]
    _next_check[channel["key"]] = time.time() + REFRESH_SECONDS


def _check_all(channels):
    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(_check_channel, channels))
    finally:
        _first_check_done.set()


def refresh(wait=0):
    """Check channels that are due, in the background.

    ``wait`` is how many seconds a visitor may be held up for, and only applies
    until the first check after the server starts has finished.
    """
    global _worker
    now = time.time()
    with _lock:
        if _worker is None or not _worker.is_alive():
            due = [c for c in CHANNELS if (c.get("id") or c.get("peertube"))
                   and _next_check.get(c["key"], 0) <= now]
            if due:
                _worker = threading.Thread(target=_check_all, args=(due,), daemon=True)
                _worker.start()
    if wait:
        _first_check_done.wait(wait)


def films(group="", query="", wait=0):
    """Films to show, newest first, optionally for one group and/or a search."""
    refresh(wait)
    found, seen = [], set()
    for channel in CHANNELS:
        if group and channel["group"] != group:
            continue
        for film in _live.get(channel["key"], []) + _SEED.get(channel["key"], []):
            if film["id"] not in seen:
                seen.add(film["id"])
                found.append(film)
    words = query.casefold().split()
    if words:
        patterns = [re.compile(r"(?<!\w)" + re.escape(word)) for word in words]
        found = [film for film in found if all(
            p.search(f"{film['title']} {film['channel']}".casefold()) for p in patterns)]
    # Undated films (the ones that shipped with the site) stay in order after dated ones.
    return sorted(found, key=lambda film: film["published"], reverse=True)


def grouped(limit):
    """``[(group key, label, films)]`` for the landing page, skipping empty groups."""
    sections = []
    for key, label in GROUPS.items():
        rows = films(group=key)
        if rows:
            sections.append((key, label, rows[:limit]))
    return sections


def highlights(limit):
    """A mix that takes one film from each group in turn. Never waits for the network."""
    queues = [rows for _, _, rows in grouped(limit)]
    mix = [queue[i] for i in range(limit) for queue in queues if i < len(queue)]
    return mix[:limit]


# ---------------------------------------------------------------- one film

def _look_up(film_id):
    """Ask the host who posted a film that is no longer in the catalogue.

    Links people saved or shared keep working, and films from any channel that is
    not listed above are refused.
    """
    if YOUTUBE_ID.fullmatch(film_id):
        page = quote("https://www.youtube.com/watch?v=" + film_id, safe="")
        data = json.loads(_get("https://www.youtube.com/oembed?format=json&url=" + page))
        owner = urlsplit(str(data.get("author_url") or "")).path.lstrip("/@").lower()
        channel, title = _BY_HANDLE.get(owner), " ".join(str(data.get("title") or "").split())
        if channel and is_full_film(title, channel):
            return _youtube_film(channel, film_id, title[:200])
        return None
    row = json.loads(_get(f"{BLENDER_HOST}/api/v1/videos/{film_id}"))
    owner = (row.get("channel") or {}).get("name")
    channel = next((c for c in CHANNELS if c.get("peertube") and c["peertube"] == owner), None)
    if not channel:
        return None
    rows = parse_peertube_list(json.dumps({"data": [row]}), channel)
    return rows[0] if rows else None


def find(film_id):
    """The film with this id, or None. Raises ProviderError when its host is unreachable."""
    if not (YOUTUBE_ID.fullmatch(film_id) or PEERTUBE_ID.fullmatch(film_id)):
        return None
    for film in films():
        if film["id"] == film_id:
            return film
    cached = _lookups.get(film_id)
    if cached and time.time() - cached[0] < LOOKUP_SECONDS:
        return cached[1]
    try:
        film = _look_up(film_id)
    except HTTPError as exc:
        if exc.code not in (400, 401, 403, 404):
            raise ProviderError(f"lookup failed: {exc.code}") from exc
        film = None  # removed, private, or the owner turned embedding off
    except (ValueError, AttributeError) as exc:
        raise ProviderError("invalid lookup response") from exc
    if len(_lookups) >= MAX_LOOKUPS:
        _lookups.clear()
    _lookups[film_id] = (time.time(), film)
    return film
