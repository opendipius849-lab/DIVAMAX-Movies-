import os
from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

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


@app.context_processor
def inject_globals():
    genres = [
        "Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary",
        "Drama", "Family", "Fantasy", "Horror", "Romance", "Sci-Fi", "Thriller"
    ]
    return {"site_name": "DIVAMAX Movies", "genres": genres}


@app.route("/")
def index():
    featured = Movie.query.filter_by(featured=True).order_by(Movie.created_at.desc()).first()
    movies = Movie.query.order_by(Movie.created_at.desc()).all()
    return render_template("index.html", featured=featured, movies=movies)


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
            login_user(user)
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


@app.route("/admin")
@admin_required
def admin():
    return render_template("admin.html", movies=Movie.query.order_by(Movie.created_at.desc()).all())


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


initialize_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
