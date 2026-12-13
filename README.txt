DIVAMAX MOVIES — GITHUB + RENDER SETUP

IMPORTANT
Every downloaded .txt file contains the code for a real project file. When uploading to GitHub, rename it to the target filename shown below and remove the final .txt suffix. Example: app.py.txt becomes app.py.

GITHUB ROOT FILES
- app.py.txt              -> app.py
- requirements.txt.txt    -> requirements.txt
- render.yaml.txt         -> render.yaml
- .gitignore.txt          -> .gitignore

TEMPLATES FOLDER
Create a folder named templates and upload:
- base.html.txt           -> templates/base.html
- _movie_card.html.txt    -> templates/_movie_card.html
- index.html.txt          -> templates/index.html
- movies.html.txt         -> templates/movies.html
- movie.html.txt          -> templates/movie.html
- watch.html.txt          -> templates/watch.html
- auth.html.txt           -> templates/auth.html
- watchlist.html.txt      -> templates/watchlist.html
- profile.html.txt        -> templates/profile.html
- admin.html.txt          -> templates/admin.html
- movie_form.html.txt     -> templates/movie_form.html

STATIC FOLDER
Create a folder named static and upload:
- style.css.txt           -> static/style.css
- app.js.txt              -> static/app.js

RENDER
1. Push all files and folders to the GitHub repository root.
2. In Render choose New + -> Blueprint and select this repository. Alternatively create a Python Web Service with build command `pip install -r requirements.txt` and start command `gunicorn app:app`.
3. Add ADMIN_EMAIL and ADMIN_PASSWORD when Render asks. Use a strong unique password.
4. Deploy. Open the site and sign in using the admin email and password.
5. In Admin Dashboard choose Add Movie. Add poster/trailer links and a direct video URL for a stream you own or are licensed to use.

DATABASE
The Render blueprint creates a PostgreSQL database. Do not remove it if you want user accounts and watchlists to persist. SQLite is used automatically for local testing if DATABASE_URL is not set.

VIDEO URL
The player currently supports direct browser-playable video URLs, such as an authorized MP4 URL. HLS playback support varies by browser and can be added in a later upgrade.

SECURITY
Set a strong SECRET_KEY and ADMIN_PASSWORD in Render. Never put passwords or private API keys in GitHub.


SLIDING DASHBOARD UPDATE
The homepage includes a featured movie slider with autoplay, arrows and dots.
Upload this complete project as-is; no separate CSS patch is needed.
