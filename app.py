import os
from datetime import datetime
from functools import wraps
from urllib.parse import urlparse, urlencode, quote_plus, quote
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
import json
import time
import re

from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

# Provider clients ported from the reference open-source repos:
#   services.imdb_suggest  <- pulkitpareek18/netflix        (IMDb instant search)
#   services.yts           <- JohnMwendwa/react-movies-app   (YTS catalogue)
#   services.fmdb          <- TelegramPlayground/Free-Movie-Series-DB-API
#   services.omdb          <- jayrambhia/MovieRatings        (OMDb ratings)
#   services.embeds        <- pulkitpareek18/netflix         (PLAYER_CONFIG)
from services import embeds, film_channels, fmdb, imdb_suggest, omdb, synthetiq, yts
from services.http_json import ProviderError

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
database_url = os.environ.get("DATABASE_URL", "sqlite:///divamax.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
# Keep DIVAMAX tables isolated from other apps sharing this PostgreSQL database.
# PostgreSQL search_path sends unqualified table names to the dedicated schema.
is_postgres = database_url.startswith("postgresql+")
if is_postgres:
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "connect_args": {"options": "-csearch_path=divamax,public"}
    }
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class UserPreference(db.Model):
    """Per-account appearance settings. Added safely by db.create_all()."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    theme = db.Column(db.String(20), nullable=False, default="dark")
    accent = db.Column(db.String(20), nullable=False, default="gold")
    corners = db.Column(db.String(20), nullable=False, default="soft")
    user = db.relationship("User", backref=db.backref("appearance", uselist=False, cascade="all, delete-orphan"))


class Movie(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, default="")
    genre = db.Column(db.String(80), default="Drama")
    year = db.Column(db.Integer, nullable=True)
    rating = db.Column(db.String(20), default="NR")
    poster_url = db.Column(db.String(600), default="")
    backdrop_url = db.Column(db.String(600), default="")
    trailer_url = db.Column(db.String(600), default="")
    video_url = db.Column(db.String(1000), default="")
    featured = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Watchlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    movie_id = db.Column(db.Integer, db.ForeignKey("movie.id"), nullable=False)
    movie = db.relationship("Movie")
    __table_args__ = (db.UniqueConstraint("user_id", "movie_id", name="unique_watchlist_item"),)


class WatchProgress(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    movie_id = db.Column(db.Integer, db.ForeignKey("movie.id"), nullable=False)
    seconds = db.Column(db.Float, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint("user_id", "movie_id", name="unique_watch_progress"),)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def safe_external_url(value):
    if not value:
        return True
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


# TMDB metadata lookup (optional; posters/metadata only, never video streams).
_TMDB_CACHE = {}
_TMDB_CACHE_SECONDS = 900

def tmdb_search_movies(title):
    title = (title or "").strip()[:120]
    if not title:
        return {"configured": bool(os.environ.get("TMDB_API_KEY") or os.environ.get("TMDB_READ_ACCESS_TOKEN")), "results": []}
    api_key = os.environ.get("TMDB_API_KEY", "").strip()
    access_token = os.environ.get("TMDB_READ_ACCESS_TOKEN", "").strip()
    if not api_key and not access_token:
        return {"configured": False, "results": []}
    cache_key = title.lower()
    cached = _TMDB_CACHE.get(cache_key)
    if cached and time.time() - cached[0] < _TMDB_CACHE_SECONDS:
        return {"configured": True, "results": cached[1]}
    url = "https://api.themoviedb.org/3/search/movie?query=" + quote_plus(title) + "&include_adult=false&language=en-US&page=1"
    if api_key:
        url += "&api_key=" + quote_plus(api_key)
    headers = {"User-Agent": "DIVAMAX-Movies/1.0"}
    if access_token:
        headers["Authorization"] = "Bearer " + access_token
    req = Request(url, headers=headers)
    with urlopen(req, timeout=10) as response:
        payload = json.loads(response.read().decode("utf-8", errors="replace"))
    results = []
    for item in payload.get("results", [])[:8]:
        poster = item.get("poster_path")
        backdrop = item.get("backdrop_path")
        results.append({
            "title": str(item.get("title") or item.get("original_title") or "")[:180],
            "description": str(item.get("overview") or "")[:2500],
            "year": str(item.get("release_date") or "")[:4],
            "rating": ("%.1f" % float(item.get("vote_average") or 0)) if item.get("vote_average") else "NR",
            "poster_url": "https://image.tmdb.org/t/p/w500" + poster if poster else "",
            "backdrop_url": "https://image.tmdb.org/t/p/w1280" + backdrop if backdrop else "",
        })
    _TMDB_CACHE[cache_key] = (time.time(), results)
    return {"configured": True, "results": results}


@app.get("/admin/tmdb-search")
@admin_required
def admin_tmdb_search():
    title = request.args.get("q", "").strip()
    try:
        return tmdb_search_movies(title)
    except (URLError, HTTPError, TimeoutError, ValueError, KeyError, json.JSONDecodeError):
        return {"configured": True, "results": [], "error": "TMDB is temporarily unavailable. Try again shortly."}, 502


# "In theaters" row — the now_playing listing MMM-MovieListings fetches
# from TMDB (node_helper.js). Optional: requires TMDB_API_KEY or
# TMDB_READ_ACCESS_TOKEN; returns [] when unconfigured or unreachable.
def tmdb_now_playing(limit=14):
    api_key = os.environ.get("TMDB_API_KEY", "").strip()
    access_token = os.environ.get("TMDB_READ_ACCESS_TOKEN", "").strip()
    if not api_key and not access_token:
        return []
    cache_key = ("now_playing", limit)
    cached = _TMDB_CACHE.get(cache_key)
    if cached and time.time() - cached[0] < _TMDB_CACHE_SECONDS:
        return cached[1]
    url = "https://api.themoviedb.org/3/movie/now_playing?language=en-US&page=1"
    if api_key:
        url += "&api_key=" + quote_plus(api_key)
    headers = {"User-Agent": "DIVAMAX-Movies/1.0"}
    if access_token:
        headers["Authorization"] = "Bearer " + access_token
    req = Request(url, headers=headers)
    with urlopen(req, timeout=10) as response:
        payload = json.loads(response.read().decode("utf-8", errors="replace"))
    items = []
    for item in (payload.get("results") or [])[:limit]:
        poster = item.get("poster_path")
        backdrop = item.get("backdrop_path")
        items.append({
            "tmdb_id": item.get("id"),
            "title": str(item.get("title") or "")[:180],
            "overview": str(item.get("overview") or "")[:700],
            "year": str(item.get("release_date") or "")[:4],
            "rating": (float(item.get("vote_average") or 0)) or None,
            "genres": [],  # filled client-side not needed for the row
            "poster": "https://image.tmdb.org/t/p/w500" + poster if poster else "",
            "backdrop": "https://image.tmdb.org/t/p/w1280" + backdrop if backdrop else "",
        })
    _TMDB_CACHE[cache_key] = (time.time(), items)
    return items


def _yts_row(sort_by, limit=18):
    """One horizontal dashboard row of YTS titles (gracefully [])."""
    try:
        return yts.list_movies(page=1, sort_by=sort_by)["movies"][:limit]
    except ProviderError:
        return []


@app.context_processor
def inject_globals():
    genres = [
        "Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary",
        "Drama", "Family", "Fantasy", "Horror", "Romance", "Sci-Fi", "Thriller"
    ]
    preference = None
    if current_user.is_authenticated:
        preference = UserPreference.query.filter_by(user_id=current_user.id).first()
    theme = preference.theme if preference and preference.theme in ("dark", "light", "oled") else "dark"
    accent = preference.accent if preference and preference.accent in ("gold", "red", "blue", "purple", "green") else "gold"
    corners = preference.corners if preference and preference.corners in ("soft", "sharp") else "soft"
    palettes = {
        "gold": ("#d8b45a", "#f2d78d", "rgba(216,180,90,.22)"),
        "red": ("#e34b55", "#ff8990", "rgba(227,75,85,.24)"),
        "blue": ("#4d9de0", "#91c8ff", "rgba(77,157,224,.24)"),
        "purple": ("#a879e8", "#c9a9ff", "rgba(168,121,232,.24)"),
        "green": ("#43b581", "#8ce0b5", "rgba(67,181,129,.24)"),
    }
    primary, secondary, line = palettes[accent]
    return {
        "site_name": "DIVAMAX Movies", "genres": genres,
        "user_theme": theme, "user_accent": accent, "user_corners": corners,
        "theme_style": f"--gold:{primary};--gold2:{secondary};--line:{line};",
    }


@app.route("/")
def index():
    featured = Movie.query.filter_by(featured=True).order_by(Movie.created_at.desc()).first()
    movies = Movie.query.order_by(Movie.created_at.desc()).all()

    # ---- movie-website dashboard rows -------------------------------
    # Trending / Top rated / Most loved come from YTS (no key needed);
    # the "In theaters" row uses TMDB now_playing exactly like
    # MMM-MovieListings, falling back to a YTS "Fresh releases" row when
    # no TMDB key is configured. Fetched concurrently, cached in yts.py.
    row_specs = [
        ("trending", "", "Trending now", "STREAM INSTANTLY"),
        ("top", "rating", "Top rated", "CRITICS' PICKS"),
        ("loved", "like_count", "Most loved", "FAN FAVOURITES"),
    ]
    tmdb_theaters = []
    try:
        tmdb_theaters = tmdb_now_playing()
    except (URLError, HTTPError, TimeoutError, ValueError, KeyError, json.JSONDecodeError):
        tmdb_theaters = []

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:
        fetched = list(pool.map(lambda spec: _yts_row(spec[1]), row_specs))

    rows = []
    for (key, sort, title, eyebrow), movies_list in zip(row_specs, fetched):
        rows.append({"key": key, "sort": sort, "title": title, "eyebrow": eyebrow,
                     "movies": movies_list, "autofill": not movies_list})

    if tmdb_theaters:
        rows.append({"key": "theaters", "sort": "", "title": "In theaters", "eyebrow": "NOW PLAYING",
                     "movies": tmdb_theaters, "autofill": False, "tmdb": True})
    else:
        fresh = _yts_row("year")
        rows.append({"key": "theaters", "sort": "year", "title": "Fresh releases", "eyebrow": "JUST ARRIVED",
                     "movies": fresh, "autofill": not fresh})

    # Hero: admin-featured movie first, otherwise the #1 trending title
    # (cinematic banner like a real movie site). None => home.js fills it.
    hero = None
    if featured is None and rows[0]["movies"]:
        top = rows[0]["movies"][0]
        hero = {
            "title": top.get("title") or "",
            "overview": (top.get("description_full") or top.get("summary") or "")[:400],
            "backdrop": top.get("background") or "",
            "poster": top.get("poster") or "",
            "year": top.get("year"),
            "genres": top.get("genres") or [],
            "rating": top.get("rating"),
            "detail_url": url_for("browse_movie", movie_id=top["id"]) if top.get("id") else url_for("browse"),
            "watch_url": url_for("stream_watch", imdb_id=top["imdb_code"], type="movie",
                                 title=(top.get("title") or "").replace(" ", "_")) if top.get("imdb_code") else url_for("stream"),
        }

    return render_template("index.html", featured=featured, movies=movies,
                           rows=rows, hero=hero, new_films=film_channels.highlights(18))


@app.route("/movies")
def movies():
    q = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()
    query = Movie.query
    if q:
        query = query.filter(Movie.title.ilike(f"%{q}%"))
    if genre:
        query = query.filter_by(genre=genre)
    results = query.order_by(Movie.created_at.desc()).all()
    return render_template("movies.html", movies=results, q=q, selected_genre=genre)


@app.route("/movie/<int:movie_id>")
def movie_detail(movie_id):
    movie = Movie.query.get_or_404(movie_id)
    saved = False
    if current_user.is_authenticated:
        saved = Watchlist.query.filter_by(user_id=current_user.id, movie_id=movie.id).first() is not None
    return render_template("movie.html", movie=movie, saved=saved)


@app.route("/watch/<int:movie_id>")
@login_required
def watch(movie_id):
    movie = Movie.query.get_or_404(movie_id)
    if not movie.video_url or not safe_external_url(movie.video_url):
        flash("A licensed video stream has not been added for this movie yet.", "warning")
        return redirect(url_for("movie_detail", movie_id=movie.id))
    progress = WatchProgress.query.filter_by(user_id=current_user.id, movie_id=movie.id).first()
    return render_template("watch.html", movie=movie, progress=progress)


@app.post("/progress/<int:movie_id>")
@login_required
def save_progress(movie_id):
    movie = Movie.query.get_or_404(movie_id)
    try:
        seconds = max(0, min(float(request.form.get("seconds", 0)), 60 * 60 * 24))
    except (TypeError, ValueError):
        seconds = 0
    item = WatchProgress.query.filter_by(user_id=current_user.id, movie_id=movie.id).first()
    if item is None:
        item = WatchProgress(user_id=current_user.id, movie_id=movie.id, seconds=seconds)
        db.session.add(item)
    else:
        item.seconds = seconds
        item.updated_at = datetime.utcnow()
    db.session.commit()
    return {"ok": True}


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if len(username) < 3 or len(password) < 8 or "@" not in email:
            flash("Use a username of at least 3 characters, a valid email, and a password of at least 8 characters.", "danger")
        elif User.query.filter((User.username == username) | (User.email == email)).first():
            flash("That username or email is already registered.", "danger")
        else:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            # First account on a fresh site becomes the admin automatically
            # (same startup bootstrap also covers env-configured accounts).
            if not User.query.filter(User.id != user.id).filter_by(is_admin=True).first():
                user.is_admin = True
                db.session.commit()
                flash("Your account has full admin access — open ⚙ Admin in the top bar to manage the site.", "success")
            login_user(user)
            if not current_user.is_admin:
                flash("Welcome to DIVAMAX Movies!", "success")
            return redirect(url_for("index"))
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter((User.email == identity.lower()) | (User.username == identity)).first()
        if user and user.check_password(password):
            login_user(user)
            flash("You are now signed in.", "success")
            return redirect(request.args.get("next") or url_for("index"))
        flash("Incorrect username/email or password.", "danger")
    return render_template("auth.html", mode="login")


@app.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("index"))


@app.route("/watchlist")
@login_required
def watchlist():
    items = Watchlist.query.filter_by(user_id=current_user.id).order_by(Watchlist.id.desc()).all()
    return render_template("watchlist.html", items=items)


@app.post("/watchlist/<int:movie_id>")
@login_required
def toggle_watchlist(movie_id):
    movie = Movie.query.get_or_404(movie_id)
    item = Watchlist.query.filter_by(user_id=current_user.id, movie_id=movie.id).first()
    if item:
        db.session.delete(item)
        flash("Removed from your watchlist.", "success")
    else:
        db.session.add(Watchlist(user_id=current_user.id, movie_id=movie.id))
        flash("Added to your watchlist.", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("movie_detail", movie_id=movie.id))


@app.route("/profile")
@login_required
def profile():
    progress = WatchProgress.query.filter_by(user_id=current_user.id).order_by(WatchProgress.updated_at.desc()).all()
    return render_template("profile.html", progress=progress)


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    preference = UserPreference.query.filter_by(user_id=current_user.id).first()
    if preference is None:
        preference = UserPreference(user_id=current_user.id)
        db.session.add(preference)
        db.session.commit()
    if request.method == "POST":
        theme = request.form.get("theme", "dark")
        accent = request.form.get("accent", "gold")
        corners = request.form.get("corners", "soft")
        if theme not in ("dark", "light", "oled") or accent not in ("gold", "red", "blue", "purple", "green") or corners not in ("soft", "sharp"):
            flash("Please choose one of the available appearance options.", "danger")
        else:
            preference.theme = theme
            preference.accent = accent
            preference.corners = corners
            db.session.commit()
            flash("Your DIVAMAX appearance settings have been saved.", "success")
            return redirect(url_for("settings"))
    return render_template("settings.html", preference=preference)


@app.route("/admin")
@admin_required
def admin():
    movies = Movie.query.order_by(Movie.created_at.desc()).all()
    # Monitoring overview for the control centre.
    stats = {
        "movies": len(movies),
        "streams": sum(1 for m in movies if m.video_url),
        "featured": sum(1 for m in movies if m.featured),
        "users": User.query.count(),
        "admins": User.query.filter_by(is_admin=True).count(),
        "watchlist": Watchlist.query.count(),
        "progress": WatchProgress.query.count(),
    }
    system = {
        "database": "PostgreSQL" if is_postgres else "SQLite",
        "tmdb": bool(os.environ.get("TMDB_API_KEY") or os.environ.get("TMDB_READ_ACCESS_TOKEN")),
        "omdb": omdb.available(),
        "admin_env": bool(os.environ.get("ADMIN_EMAIL") and os.environ.get("ADMIN_PASSWORD")),
    }
    return render_template("admin.html", movies=movies, stats=stats, system=system)


@app.route("/admin/movies/new", methods=["GET", "POST"])
@admin_required
def new_movie():
    return movie_form()


@app.route("/admin/movies/<int:movie_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_movie(movie_id):
    return movie_form(Movie.query.get_or_404(movie_id))


def movie_form(movie=None):
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Movie title is required.", "danger")
            return render_template("movie_form.html", movie=movie)
        fields = ["poster_url", "backdrop_url", "trailer_url", "video_url"]
        for field in fields:
            if not safe_external_url(request.form.get(field, "").strip()):
                flash(f"{field.replace('_', ' ').title()} must be a valid http or https URL.", "danger")
                return render_template("movie_form.html", movie=movie)
        if movie is None:
            movie = Movie(title=title)
            db.session.add(movie)
        movie.title = title
        movie.description = request.form.get("description", "").strip()
        movie.genre = request.form.get("genre", "Drama")
        try:
            movie.year = int(request.form.get("year") or 0) or None
        except ValueError:
            movie.year = None
        movie.rating = request.form.get("rating", "NR").strip()[:20]
        for field in fields:
            setattr(movie, field, request.form.get(field, "").strip())
        movie.featured = request.form.get("featured") == "on"
        db.session.commit()
        flash("Movie saved successfully.", "success")
        return redirect(url_for("admin"))
    return render_template("movie_form.html", movie=movie)


@app.post("/admin/movies/<int:movie_id>/delete")
@admin_required
def delete_movie(movie_id):
    movie = Movie.query.get_or_404(movie_id)
    Watchlist.query.filter_by(movie_id=movie.id).delete()
    WatchProgress.query.filter_by(movie_id=movie.id).delete()
    db.session.delete(movie)
    db.session.commit()
    flash("Movie deleted.", "success")
    return redirect(url_for("admin"))



# ---------------------------------------------------------------------------
# FREE MOVIES: Internet Archive catalogue
# Uses the public, unauthenticated Internet Archive Search + Metadata APIs.
# We only surface items with an explicit public-domain or permissive CC licence.
# Full playback remains hosted by Internet Archive's own embedded player.
# ---------------------------------------------------------------------------
_ARCHIVE_SEARCH_URL = "https://archive.org/advancedsearch.php"
_ARCHIVE_METADATA_URL = "https://archive.org/metadata/{}"
_ARCHIVE_CACHE = {}
_ARCHIVE_CACHE_SECONDS = 300


def archive_request(url, timeout=12):
    """Fetch JSON from Internet Archive without adding a third-party dependency."""
    req = Request(url, headers={"User-Agent": "DIVAMAX-Movies/1.0 (movie discovery site)"})
    with urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", errors="replace"))


def archive_cache_get(key):
    cached = _ARCHIVE_CACHE.get(key)
    if cached and time.time() - cached[0] < _ARCHIVE_CACHE_SECONDS:
        return cached[1]
    return None


def archive_cache_set(key, value):
    _ARCHIVE_CACHE[key] = (time.time(), value)


def permitted_archive_license(value):
    """Allow only public-domain or attribution/share-alike CC licences.

    Excludes non-commercial and no-derivatives licences, and items with no
    explicit licence URL. Users should still review the rights statement on
    the original Archive item before relying on it.
    """
    licence = (value or "").strip().lower()
    if not licence:
        return False
    if "creativecommons.org/publicdomain/" in licence:
        return True
    if "creativecommons.org/licenses/by/" in licence:
        return True
    if "creativecommons.org/licenses/by-sa/" in licence:
        return True
    return False


def archive_search_movies(search_term="", page=1):
    search_term = (search_term or "").strip()[:90]
    try:
        page = max(1, min(int(page), 100))
    except (TypeError, ValueError):
        page = 1

    cache_key = (search_term.lower(), page)
    cached = archive_cache_get(cache_key)
    if cached is not None:
        return cached

    # Lucene phrase escaping. Search remains constrained to movie items that
    # advertise a licence URL; results are checked again locally below.
    query = "mediatype:movies AND licenseurl:*"
    if search_term:
        phrase = search_term.replace('\\', ' ').replace('"', ' ').strip()
        if phrase:
            query += ' AND title:"' + phrase + '"'

    params = {
        "q": query,
        "fl[]": ["identifier", "title", "year", "licenseurl", "description", "creator"],
        "rows": 60,
        "page": page,
        "output": "json",
    }
    # urlencode with doseq preserves the repeated fl[] fields expected by IA.
    url = _ARCHIVE_SEARCH_URL + "?" + urlencode(params, doseq=True)
    data = archive_request(url)
    docs = data.get("response", {}).get("docs", [])
    movies_found = []
    for item in docs:
        identifier = str(item.get("identifier", "")).strip()
        licence = item.get("licenseurl", "")
        if isinstance(licence, list):
            licence = licence[0] if licence else ""
        if not identifier or not permitted_archive_license(licence):
            continue
        title = item.get("title") or identifier.replace("_", " ").replace("-", " ")
        year = item.get("year") or ""
        if isinstance(year, list):
            year = year[0] if year else ""
        description = item.get("description") or ""
        if isinstance(description, list):
            description = " ".join(str(x) for x in description[:2])
        creator = item.get("creator") or ""
        if isinstance(creator, list):
            creator = ", ".join(str(x) for x in creator[:2])
        movies_found.append({
            "identifier": identifier,
            "title": str(title)[:180],
            "year": str(year)[:12],
            "description": str(description)[:700],
            "creator": str(creator)[:160],
            "licenseurl": str(licence),
            "poster_url": "https://archive.org/services/img/" + identifier,
            "archive_url": "https://archive.org/details/" + identifier,
        })
        if len(movies_found) >= 24:
            break

    result = {"movies": movies_found, "page": page, "has_next": len(docs) >= 60}
    archive_cache_set(cache_key, result)
    return result


@app.route("/free-movies")
def free_movies():
    search_term = request.args.get("q", "").strip()[:90]
    page = request.args.get("page", 1)
    error = None
    try:
        result = archive_search_movies(search_term, page)
    except (URLError, HTTPError, TimeoutError, ValueError, KeyError, json.JSONDecodeError):
        result = {"movies": [], "page": 1, "has_next": False}
        error = "The free movie catalogue is temporarily unavailable. Please try again shortly."
    return render_template(
        "free_movies.html",
        movies=result["movies"],
        q=search_term,
        page=result["page"],
        has_next=result["has_next"],
        error=error,
    )


def archive_direct_mp4(payload, identifier):
    """Return an official Internet Archive MP4 URL, if one is available."""
    files = payload.get("files", []) if isinstance(payload, dict) else []
    if not isinstance(files, list):
        return ""
    candidates = []
    for item in files:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        fmt = str(item.get("format") or "").strip().lower()
        if not name.lower().endswith(".mp4"):
            continue
        if not any(token in fmt for token in ("mpeg4", "h.264", "h264", "mpeg-4")):
            continue
        if item.get("private") in (True, "true", "1"):
            continue
        candidates.append(item)
    if not candidates:
        return ""
    # Prefer a named original/source file over small derived previews.
    candidates.sort(key=lambda row: (
        "_thumb" in str(row.get("name", "")).lower(),
        "sample" in str(row.get("name", "")).lower(),
        -(int(row.get("size") or 0) if str(row.get("size") or "0").isdigit() else 0)
    ))
    filename = str(candidates[0].get("name") or "").strip()
    if not filename or "/" in filename or "\\" in filename:
        return ""
    return (
        "https://archive.org/download/"
        + quote(identifier, safe="") + "/" + quote(filename, safe="")
    )


@app.route("/free-movies/<string:identifier>")
def free_movie_detail(identifier):
    # IA identifiers contain only letters, digits, underscores and hyphens.
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,100}", identifier):
        abort(404)
    cache_key = ("detail", identifier)
    item = archive_cache_get(cache_key)
    if item is None:
        try:
            payload = archive_request(_ARCHIVE_METADATA_URL.format(identifier))
            metadata = payload.get("metadata", {})
            licence = metadata.get("licenseurl", "")
            if isinstance(licence, list):
                licence = licence[0] if licence else ""
            if not permitted_archive_license(licence):
                abort(404)
            title = metadata.get("title") or identifier.replace("_", " ").replace("-", " ")
            year = metadata.get("year") or metadata.get("date") or ""
            description = metadata.get("description") or "No description was supplied for this film."
            rights = metadata.get("rights") or "See the licence and rights statement on the original Archive item."
            creator = metadata.get("creator") or metadata.get("director") or ""
            item = {
                "identifier": identifier,
                "title": str(title)[:180],
                "year": str(year)[:30],
                "description": str(description)[:2500],
                "rights": str(rights)[:1200],
                "creator": str(creator)[:200],
                "licenseurl": str(licence),
                "poster_url": "https://archive.org/services/img/" + identifier,
                "archive_url": "https://archive.org/details/" + identifier,
                "embed_url": "https://archive.org/embed/" + identifier,
                "direct_url": archive_direct_mp4(payload, identifier),
            }
            archive_cache_set(cache_key, item)
        except (URLError, HTTPError, TimeoutError, ValueError, KeyError, json.JSONDecodeError):
            flash("We could not load this film from the free archive. Please try again.", "warning")
            return redirect(url_for("free_movies"))
    return render_template("free_movie.html", movie=item)


# ---------------------------------------------------------------------------
# NEW MOVIES: full films from selected YouTube channels and Blender Studio's
# PeerTube server, played in their own embeds. See services/film_channels.py.
# ---------------------------------------------------------------------------
@app.route("/new-movies")
def new_movies():
    q = request.args.get("q", "").strip()[:90]
    group = request.args.get("group", "")
    if group not in film_channels.GROUPS:
        group = ""
    found = film_channels.films(group=group, query=q, wait=4)
    # Show the sections when nothing was asked for, or nothing matched the search.
    sections = film_channels.grouped(limit=12) if not found or not (q or group) else []
    return render_template("new_movies.html", films=found, sections=sections, q=q,
                           group=group, groups=film_channels.GROUPS)


@app.route("/new-movies/<string:film_id>")
def new_movie_detail(film_id):
    try:
        film = film_channels.find(film_id)
    except ProviderError:
        flash("We could not load that film right now. Please try again shortly.", "warning")
        return redirect(url_for("new_movies"))
    if film is None:
        abort(404)
    more = [f for f in film_channels.films(group=film["group"]) if f["id"] != film["id"]]
    return render_template("new_movie.html", film=film, more=more[:12],
                           group_label=film_channels.GROUPS[film["group"]])


# ---------------------------------------------------------------------------
# BROWSE: YTS catalogue ported from JohnMwendwa/react-movies-app
# (list/search via list_movies.json, detail via movie_details.json).
# ---------------------------------------------------------------------------
def _pagination_window(current, total, width=5):
    """Page list with ellipsis markers — port of the React usePagination hook."""
    if total <= 1:
        return []
    current = max(1, min(current, total))
    if total <= width:
        return list(range(1, total + 1))
    half = width // 2
    start = max(1, current - half)
    end = min(total, start + width - 1)
    start = max(1, end - width + 1)
    window = list(range(start, end + 1))
    if start > 1:
        window.insert(0, "…")
    if end < total:
        window.append("…")
    return window


@app.route("/browse")
def browse():
    q = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()[:40]
    sort = request.args.get("sort", "").strip().lower()
    if sort not in yts.SORT_KEYS:
        sort = yts.DEFAULT_SORT
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    data = {"movies": [], "page": 1, "total": 0, "limit": yts.LIST_PAGE_SIZE}
    error = None
    try:
        data = yts.list_movies(page=page, query_term=q, genre=genre, sort_by=sort)
    except ProviderError:
        error = "The movie catalogue is temporarily unavailable. Please try again shortly."
    total_pages = max(1, -(-data["total"] // data["limit"])) if data["total"] else 1
    return render_template(
        "browse.html",
        movies=data["movies"],
        q=q,
        genre=genre,
        sort=sort,
        sort_keys=yts.SORT_KEYS,
        page=data["page"],
        total=data["total"],
        total_pages=total_pages,
        window=_pagination_window(data["page"], total_pages),
        error=error,
    )


@app.route("/browse/movie/<int:movie_id>")
def browse_movie(movie_id):
    try:
        movie = yts.movie_details(movie_id)
    except ProviderError:
        flash("This title could not be loaded right now. Please try again shortly.", "warning")
        return redirect(url_for("browse"))
    if not movie or not movie.get("imdb_code"):
        flash("No streaming information is available for this title yet.", "warning")
        return redirect(url_for("browse"))
    return render_template("browse_movie.html", movie=movie)


# ---------------------------------------------------------------------------
# STREAM: retired in free-only mode (see APP_PY_PATCH.txt, section E). The old
# third-party player URLs stay registered: they now search New Movies for the
# title, so existing links, bookmarks and "Watch" buttons still lead to films.
# ---------------------------------------------------------------------------
@app.route("/stream")
def stream():
    return redirect(url_for("new_movies", q=request.args.get("q", "").strip()[:90] or None))


@app.route("/stream/<imdb_id>")
def stream_watch(imdb_id):
    title = request.args.get("title", "").replace("_", " ").strip()[:90]
    return redirect(url_for("new_movies", q=title or None))


@app.get("/api/imdb-search")
def api_imdb_search():
    """Server-side proxy for the IMDb suggestion API used by the netflix repo."""
    q = request.args.get("q", "").strip()
    if not q:
        return {"ok": True, "results": []}
    try:
        results = imdb_suggest.search(q)
    except ProviderError:
        return {"ok": False, "results": [], "error": "IMDb search is temporarily unavailable."}, 502
    return {"ok": True, "results": results}


@app.get("/api/fmdb/episodes")
def api_fmdb_episodes():
    """Season episode list from the Free Movie Series DB (no API key needed)."""
    imdb_id = request.args.get("tt", "")
    if not embeds.valid_imdb_id(imdb_id):
        return {"ok": False, "episodes": [], "error": "Invalid IMDb id."}, 400
    try:
        lsn = max(1, int(request.args.get("lsn", 1) or 1))
    except (TypeError, ValueError):
        lsn = 1
    try:
        episodes = fmdb.season_episodes(imdb_id, lsn)
    except ProviderError:
        return {"ok": False, "episodes": [], "error": "Episode list unavailable."}, 502
    return {"ok": True, "episodes": episodes, "season": lsn}


# ---------------------------------------------------------------------------
# SYNTHETIQ MODULES: fit-module catalogue (kas021/Synthetiq-Modules) shown on
# /modules for information only. Stream resolution is disabled in free-only mode.
# ---------------------------------------------------------------------------
@app.route("/modules")
def modules():
    catalogue = synthetiq.fit_modules()
    return render_template(
        "modules.html",
        catalogue=catalogue,
        module_list=catalogue.get("modules", []),
        source_url=catalogue.get("source", ""),
    )


@app.get("/api/modules/search")
def api_modules_search():
    """Title discovery on MovieDB (moviedb.wiki), server-side."""
    q = request.args.get("q", "").strip()
    if not q:
        return {"ok": True, "results": []}
    try:
        return {"ok": True, "results": synthetiq.search_titles(q)}
    except ProviderError:
        return {"ok": False, "results": [],
                "error": "MovieDB search is temporarily unavailable."}, 502


@app.get("/api/modules/play")
def api_modules_play():
    return {"ok": False, "error": "This resolver is disabled in free-only mode."}, 410


@app.get("/api/modules/sub")
def api_modules_sub():
    """Serve a subtitle file through DIVAMAX (host-allowlisted, WebVTT only)."""
    url = request.args.get("url", "").strip()
    if not synthetiq.sub_proxy_allowed(url):
        return {"ok": False, "error": "Subtitle host is not allowed."}, 400
    try:
        text = synthetiq.fetch_subtitle(url)
    except ProviderError as exc:
        return {"ok": False, "error": str(exc)[:200] or "Subtitle unavailable."}, 502
    return text, 200, {"Content-Type": "text/vtt; charset=utf-8",
                       "Cache-Control": "public, max-age=3600"}


def initialize_app():
    with app.app_context():
        if is_postgres:
            # Create the isolated schema before SQLAlchemy creates its tables.
            with db.engine.connect() as connection:
                connection.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS divamax")
                connection.commit()
        db.create_all()
        admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
        admin_password = os.environ.get("ADMIN_PASSWORD", "")
        if admin_email and admin_password and not User.query.filter_by(email=admin_email).first():
            admin_user = User(username="admin", email=admin_email, is_admin=True)
            admin_user.set_password(admin_password)
            db.session.add(admin_user)
            db.session.commit()
        # No admin configured anywhere? Promote the earliest account so the
        # operator who registered first can always reach /admin to monitor
        # and manage the site (matches Movie_Finder's admin-role model).
        if not User.query.filter_by(is_admin=True).first():
            first_user = User.query.order_by(User.id.asc()).first()
            if first_user is not None:
                first_user.is_admin = True
                db.session.commit()


initialize_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)