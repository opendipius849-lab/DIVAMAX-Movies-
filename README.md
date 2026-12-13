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
