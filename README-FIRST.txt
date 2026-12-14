DIVAMAX MOVIES — COMPLETE UPDATE (ZERO-COST-FIRST)

WHAT IS INCLUDED
- Existing Flask login, registration, admin, movie catalogue, watchlist and progress features.
- Black-and-gold homepage with sliding featured movie banners, arrows, dots and autoplay.
- TMDB movie metadata/poster lookup inside the admin Add/Edit Movie form (optional API key).
- Internet Archive free-film discovery and Archive-hosted embedded playback for records whose metadata states Public Domain, CC BY or CC BY-SA.
- Mobile-friendly layouts and Powered by Pius Tech branding.
- Account Settings page with saved Dark / OLED / Light themes, five accent colours and rounded / sharp corners.
- HLS (.m3u8) playback support through the open-source hls.js project when an admin supplies an authorized HLS stream URL.

IMPORTANT: PRESERVE YOUR LIVE DATABASE
1. This update uses the existing PostgreSQL DATABASE_URL from your current Render service.
2. The update keeps using the existing PostgreSQL `public` schema; it does not drop tables, move data, or recreate the database.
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
The regular admin video URL field supports direct browser-playable video URLs and HLS (.m3u8) streams through hls.js. HLS playback requires the stream host to allow browser requests (CORS) and the stream must not be DRM-protected. Use only streams you own or are licensed to use. Cloudflare Stream is not configured because it can incur usage charges.

DEPLOY
1. Download/unzip this package.
2. Replace/update files in the SAME GitHub repository (do not delete unrelated files).
3. Commit the changes. Render should deploy the existing service automatically.
4. Check https://divamax-movies.onrender.com and sign in with your existing account.
5. Test /free-movies and Admin → Add Movie → Find with TMDB (after setting the key).

If deployment fails, do not delete the database. Send the Render log and we can fix the code while keeping the existing data.
