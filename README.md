DATABASE FIX: This build uses the existing PostgreSQL public schema. It does not create or delete schemas/tables. Keep your existing DATABASE_URL. The unused divamax schema, if present, is deliberately left untouched.

DIVAMAX MOVIES — COMPLETE UPDATE (ZERO-COST-FIRST)

WHAT IS INCLUDED
- Existing Flask login, registration, admin, movie catalogue, watchlist and progress features.
- Black-and-gold homepage with sliding featured movie banners, arrows, dots and autoplay.
- TMDB movie metadata/poster lookup inside the admin Add/Edit Movie form (optional API key).
- Internet Archive free-film discovery and Archive-hosted embedded playback for records whose metadata states Public Domain, CC BY or CC BY-SA.
- Mobile-friendly layouts and Powered by Pius Tech branding.

IMPORTANT: PRESERVE YOUR LIVE DATABASE
1. This update uses the existing PostgreSQL DATABASE_URL from your current Render service.
2. The app uses the existing PostgreSQL `public` schema and does not create, drop, rename, or migrate schemas or tables. Any unused `divamax` schema is left untouched.
3. Do NOT delete your Render database, change DATABASE_URL, or create a new database.
4. Upload these files to the SAME GitHub repository and keep the existing Render service. Do not create a new Render Blueprint/database.
5. Keep your existing SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD and DATABASE_URL values in Render.

GITHUB FILES
- app.py
- requirements.txt
- render.yaml (included for reference; keep your existing Render service configuration)
- .gitignore
- templates/ (all HTML files)
- static/ (style.css and app.js)

TMDB POSTERS AND METADATA
TMDB lookup is optional and requires your TMDB API credential. In Render → your existing DIVAMAX service → Environment, add either:
- TMDB_API_KEY = your TMDB API v3 key, OR
- TMDB_READ_ACCESS_TOKEN = your TMDB API Read Access Token
Save and redeploy. Do not put credentials in GitHub. Then open Admin → Add Movie (or Edit Movie), type a title, press “Find with TMDB”, choose the correct match, review the fields and Save. TMDB supplies metadata and poster/backdrop artwork only; it does NOT provide movie streams.

TMDB ATTRIBUTION
This product uses the TMDB API but is not endorsed or certified by TMDB. TMDB artwork and metadata are subject to TMDB's terms and attribution requirements.

INTERNET ARCHIVE
Open /free-movies. Search results are filtered for an explicit Public Domain, CC BY or CC BY-SA licence URL. Licence metadata is supplied by uploaders; always review the original item rights page. DIVAMAX embeds the Internet Archive player and does not download, host, or re-stream those files. Not all Archive films will play in every region/device.

VIDEO HOSTING
The regular admin video URL field remains for streams you own or are licensed to use. Cloudflare Stream is not configured in this package because it can incur usage charges; no paid video service is required for the Internet Archive catalogue.

DEPLOY
1. Download/unzip this package.
2. Replace/update files in the SAME GitHub repository (do not delete unrelated files).
3. Commit the changes. Render should deploy the existing service automatically.
4. Check https://divamax-movies.onrender.com and sign in with your existing account.
5. Test /free-movies and Admin → Add Movie → Find with TMDB (after setting the key).

If deployment fails, do not delete the database. Send the Render log and we can fix the code while keeping the existing data.

=======================================================================
FREE-ONLY PLAYBACK (current behaviour — see INSTALL.txt, APP_PY_PATCH.txt)
=======================================================================
- /free-movies/<item> plays the Internet Archive MP4 in the DIVAMAX player,
  with the official Archive embed as a switchable, automatic backup.
- /new-movies lists full films from selected YouTube channels and Blender
  Studio, and plays them in YouTube's or Blender's own player. No API key is
  needed. Each channel is checked for new films about every 3 hours while the
  site is being visited. To add or remove a channel, edit CHANNELS in
  services/film_channels.py; only add channels that own or license their films.
  VJ Emmy and Free Films Uganda are exceptions, added at the site owner's
  request: neither states that it has the film producers' permission. If a
  producer objects, remove the channel from CHANNELS and from the seed file.
  data/new_movies_seed.json is the starter list shown before the first check.
- /stream and /stream/<imdb_id> now search /new-movies for the title, and
  /api/modules/play returns 410. The third-party servers and the MovieDB
  player described further down are therefore switched off.
- /modules remains as an information-only page.

=======================================================================
DASHBOARD & ADMIN UPGRADE (integrated from four more open-source repos)
=======================================================================

1) https://github.com/Wbggzade/Movie_Finder
   - Genre filter bar with active-underline chips + sort control
     (title / release year / popularity / rating), filters preserved
     in URLs, loading skeletons, empty/error retry states.
   - Movie tile design (poster, title, year, genres, rating overlay)
     and the admin-role model (admin sees management controls).
   Files: templates/browse.html filter panel, static/browse.js,
   static/stream.css (.genre-bar/.browse-panel), admin role logic.

2) https://github.com/Tueti/MMM-MovieListings
   - "In theaters" dashboard row from TMDB movie/now_playing (the
     exact endpoint in its node_helper.js). Shown when TMDB_API_KEY or
     TMDB_READ_ACCESS_TOKEN is configured; otherwise the row falls back
     to YTS "Fresh releases".
   Files: tmdb_now_playing() in app.py.

3) https://github.com/Morfly/MultiModuleMovies
   - Feature-module separation (movie-search vs movie-details) maps to
     the Browse (catalogue) vs Stream (player) split of this site;
     its search-grid + details flow informed the row/card layout.
   Files: architecture credit — Browse/Stream routes and row cards.

4) https://github.com/kursatkumsuz/movie
   - TMDB base-URL client pattern and the Home/Search/Watchlist/Profile
     navigation set reflected in the nav and mobile layout.
   Files: nav structure (templates/base.html).

HOME DASHBOARD (real movie-website layout)
- Cinematic hero banner: admin-featured slider when present, otherwise
  a live "spotlight" pick with backdrop, overview and Watch/Details
  buttons (server-rendered, browser-filled when offline).
- Sticky genre bar → /browse?genre=...
- Horizontal scrolling rows with arrows: Trending now, Top rated,
  Most loved, In theaters / Fresh releases (each row is filled
  server-side when YTS is reachable, else browser-side by home.js).
- "Your collection" row keeps admin catalogue movies.

ADMIN / MONITORING FIXES
- The FIRST registered account automatically becomes admin (also at
  startup when no admin exists) — so a fresh preview or deployment is
  always manageable. Env ADMIN_EMAIL/ADMIN_PASSWORD still works.
- Gold "⚙ Admin" button in the top bar for admins (previously easy to
  miss in the nav) + admin banner on the Settings page.
- Admin dashboard now monitors the site: catalogue/streams/featured
  counts, registered users, watchlist saves, saved playback positions,
  database engine, TMDB/OMDB key status, provider list and quick
  actions.

PLAYER, SETTINGS & ADMIN POLISH
- Ad-popup fix: the stream iframe is sandboxed (allow-scripts,
  allow-same-origin, allow-forms, allow-presentation only) so embeds
  cannot open ad tabs or navigate the DIVAMAX page — "tap video → ad
  closes the app" is blocked, with a visible 🛡 Ads blocked chip.
- Five English servers in the player toolbar (SERVERS · EN):
  Vidsrc, Vidsrc.to, Vidsrc.xyz, Embed.su, 2Embed.
- Full-screen button (⛶ Fullscreen) enlarges the player natively;
  the watch page is widened to 1560px.
- Settings now actually apply: base.html renders
  <body class="theme-… corners-…" style="--gold:…"> from the saved
  preference; light / OLED themes and sharp corners have real CSS.
- "Add licensed movie" page (/admin/movies/new) reworked with clear
  licensing guidance for content you own or are licensed to stream.

SYNTHETIQ MODULES — FIT SOURCES (kas021/Synthetiq-Modules)
- The fit-module catalogue for DIVAMAX (English & original-audio
  Movies & TV + Documentaries) is snapshotted in data/synthetiq_fit.json
  with icons bundled under static/icons/modules/ — nothing is fetched
  from third-party CDNs at runtime (raw.githubusercontent is not used).
- New Sources page (/modules, also in the top nav) presents the six
  selected modules: YFlix, Alpha-Movies, DocumentaryArea, MovieDB,
  Movy and X-Stream — with version, category, purpose, language and the
  latest changelog note. Language-mismatched (DE/IT/ES/AR) and
  anime/manga/music modules were excluded on purpose.
- MovieDB is ported natively (services/synthetiq.py): server-side title
  discovery on moviedb.wiki + one-call resolve on api.vidlove.cc with the
  module's exact header fingerprint, played in a plain <video> through
  vendored hls.js (static/hls.min.js) — the first server on every watch
  page is now "★ MovieDB · ad-free" (no iframe, no ad popups).
- API: /api/modules/search, /api/modules/play (search-by-title -> HLS
  master + subtitles), /api/modules/sub (subtitle proxy with a host
  allowlist — vidlove.cc / vidzen.fun / moviedb.wiki only, WebVTT/SRT
  content check, 2 MB cap).
- Failures are graceful: if MovieDB is unreachable the watch page shows
  a status message and falls back to the five embedded servers.

TESTING
./venv/bin/python tests/test_providers.py   (44 checks)
./venv/bin/python tests/test_routes.py      (75 checks)
./venv/bin/python tests/test_synthetiq.py   (53 checks)

=======================================================================
STREAMING & BROWSE UPGRADE (integrated from four open-source repos)
=======================================================================

The app now streams movies in the browser and adds a rated, searchable
catalogue. Useful files and logic were taken from these repositories:

1) https://github.com/pulkitpareek18/netflix
   - IMDb instant-search (v3.sg.media-imdb.com/suggestion) — now proxied
     server-side at /api/imdb-search (no CORS proxy needed).
   - PLAYER_CONFIG embed players (Vidsrc + 2Embed) for movies and series.
   - Shareable stream URLs, 500ms debounced search, hover-expand result
     cards, episode picking.
   - PWA files: static/sw.js, static/manifest.json, static/icons/*.
   Files: services/imdb_suggest.py, services/embeds.py, static/stream.js,
   static/stream.css (cards/search), static/sw.js, static/manifest.json.

2) https://github.com/JohnMwendwa/react-movies-app
   - YTS catalogue API: list_movies.json (grid + search + pagination) and
     movie_details.json (details, trailer, qualities).
   - MovieCard rating overlay, debounced search, pagination window,
     loading skeletons — ported from the React components to server
     templates + vanilla JS.
   Files: services/yts.py, templates/browse.html, templates/browse_movie.html,
   static/browse.js.

3) https://github.com/TelegramPlayground/Free-Movie-Series-DB-API
   - Free key-less FM-DB / IMDbOT REST API (imdb.iamidiotareyoutoo.com):
     /search?q=, /search?tt=&lsn= (details + season episodes), /photo/{id},
     /media/{id} (trailer).
   - Powers stream-page metadata, posters, trailers and series episode
     lists.
   Files: services/fmdb.py, /api/fmdb/episodes route.

4) https://github.com/jayrambhia/MovieRatings
   - OMDb ratings client ported from the app's Retrofit MovieApi
     (search, info by id/title, season episodes, multi-source Ratings).
   - Optional: set OMDB_API_KEY (free at http://www.omdbapi.com/apikey.aspx)
     in Render → Environment to show the ratings panel on stream pages.
     Without a key the panel is simply hidden.
   Files: services/omdb.py.

NEW PAGES
- Home dashboard: "Trending now" row of live YTS titles (server-rendered
  when YTS is reachable, otherwise filled browser-side by static/home.js
  using the same direct list_movies.json call as react-movies-app), each
  card linking to details and a one-click ▶ Watch player link.
- /browse          YTS catalogue: search, ratings overlay, pagination.
- /browse/movie/N  Details: synopsis, trailer, qualities, Watch now.
- /stream          Instant IMDb search landing page.
- /stream/<ttid>   Embedded player with provider switcher, share link,
                   series season/episode picker, metadata and ratings.
                   Shareable: /stream/tt0133093?type=movie or
                   /stream/tt0944947?type=tv&season=1&episode=1
- /api/imdb-search, /api/fmdb/episodes (JSON endpoints).

NEW FILES
- services/            __init__.py, http_json.py, embeds.py,
                       imdb_suggest.py, yts.py, fmdb.py, omdb.py
- templates/           browse.html, browse_movie.html, stream.html,
                       stream_watch.html
- static/              stream.css, stream.js, browse.js, home.js, sw.js,
                       manifest.json, icons/*
- tests/               test_providers.py, test_routes.py (offline test
                       suites; run with ./venv/bin/python tests/...)

PLAYBACK RESPONSIBILITY
DIVAMAX does not host, upload or store any video file. Stream pages embed
third-party players (Vidsrc / 2Embed); availability and content are
controlled by those providers. The admin video_url field remains for
content you own or are licensed to stream. Stream responsibly.

TESTING
./venv/bin/python tests/test_providers.py   (42 checks)
./venv/bin/python tests/test_routes.py      (45 checks)

STREAMLY (SEPARATE SITE IN ./streamly)
A second, independent Next.js site that lives in the streamly/ folder: 27
public-domain and openly licensed films streamed from the Internet Archive,
plus a live TV browser. It shares no code or database with the Flask app.
render.yaml declares it as a Node web service (root directory streamly, build
"npm install && npm run build", start "npm start", Free plan). See
streamly/README.md for details and for the by-hand Render steps.
