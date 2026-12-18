/* DIVAMAX home dashboard — trending row browser-side loader.
 *
 * The server renders the row itself when YTS is reachable.  When it is not
 * (or the render is behind a restricted network), this script fills the
 * grid with a direct browser call to YTS — the exact same
 * `list_movies.json?page=1` request JohnMwendwa/react-movies-app makes from
 * its SearchMoviesContext, which the YTS API serves with permissive CORS.
 */

(function () {
  "use strict";

  const grid = document.getElementById("homeTrendingGrid");
  if (!grid || grid.dataset.autofill !== "1") return;

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function cardHtml(movie) {
    const id = Number(movie.id) || 0;
    const imdb = String(movie.imdb_code || "");
    const title = String(movie.title || movie.title_english || "Untitled");
    const year = movie.year || "YTS";
    const genres = Array.isArray(movie.genres) ? movie.genres : [];
    const poster = movie.medium_cover_image || movie.small_cover_image || "";
    const rating = movie.rating != null && !isNaN(Number(movie.rating))
      ? Number(movie.rating).toFixed(1) + " / 10"
      : "NR / 10";

    const posterInner = poster
      ? `<img src="${escapeHtml(poster)}" alt="${escapeHtml(title)} poster" loading="lazy">`
      : `<div class="poster-placeholder"><span>DIVAMAX</span><b>${escapeHtml(title)}</b></div>`;

    const overlayGenres = genres.slice(0, 3)
      .map((g) => `<span class="overlay-genre">${escapeHtml(g)}</span>`)
      .join("");

    const watchLink = imdb
      ? `<a class="card-watch" href="/stream/${encodeURIComponent(imdb)}?type=movie&title=${encodeURIComponent(title).replace(/%20/g, "_")}">&#9654; Watch</a>`
      : "";

    return `<article class="movie-card browse-card">
      <a class="poster" href="/browse/movie/${id}">
        ${posterInner}
        <span class="poster-tag">${escapeHtml(year)}</span>
        <span class="card-overlay">
          <span class="overlay-star">✦</span>
          <span class="overlay-rating">${rating}</span>
          ${overlayGenres}
          <span class="overlay-cta">View details</span>
        </span>
      </a>
      <div class="movie-card-info">
        <a class="movie-title" href="/browse/movie/${id}">${escapeHtml(title)}</a>
        <div class="card-meta">${escapeHtml(year)} <span>•</span> ${escapeHtml(genres[0] || "Movie")}</div>
        ${watchLink}
      </div>
    </article>`;
  }

  function showFallback(message) {
    grid.innerHTML = `<div class="empty-state trending-fallback">
      <div class="empty-icon">✦</div>
      <h3>Trending titles are offline</h3>
      <p>${escapeHtml(message)}</p>
      <a class="btn btn-outline" href="/browse">Open Browse</a>
    </div>`;
  }

  async function loadTrending() {
    try {
      const response = await fetch("https://yts.mx/api/v2/list_movies.json?page=1");
      const data = await response.json();
      if (!data || data.status !== "ok" || !Array.isArray(data.movies)) {
        throw new Error("unexpected payload");
      }
      const movies = data.movies.slice(0, 12);
      if (!movies.length) throw new Error("empty catalogue");
      grid.innerHTML = movies.map(cardHtml).join("");
      grid.dataset.autofill = "0";
    } catch (err) {
      showFallback("The live catalogue could not be reached — check your connection and try again.");
    }
  }

  loadTrending();
})();
