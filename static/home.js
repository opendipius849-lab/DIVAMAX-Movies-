/* DIVAMAX home dashboard — rows, hero and arrows.
 *
 * Server-rendered rows are left alone; rows marked data-autofill="1"
 * (server could not reach YTS) are filled with a direct browser call to
 * list_movies.json — the same request JohnMwendwa/react-movies-app makes
 * from its SearchMoviesContext, which YTS serves with permissive CORS.
 * The hero placeholder is filled from the trending fetch, like the
 * spotlight banners on real movie sites.
 */

(function () {
  "use strict";

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatRating(rating) {
    return rating != null && !isNaN(Number(rating))
      ? Number(rating).toFixed(1) + " / 10"
      : "NR / 10";
  }

  function ytsCardHtml(movie) {
    const id = Number(movie.id) || 0;
    const imdb = String(movie.imdb_code || "");
    const title = String(movie.title || movie.title_english || "Untitled");
    const year = movie.year || "YTS";
    const genres = Array.isArray(movie.genres) ? movie.genres : [];
    const poster = movie.medium_cover_image || movie.small_cover_image || "";

    const posterInner = poster
      ? `<img src="${escapeHtml(poster)}" alt="${escapeHtml(title)} poster" loading="lazy">`
      : `<div class="poster-placeholder"><span>DIVAMAX</span><b>${escapeHtml(title)}</b></div>`;

    const overlayGenres = genres.slice(0, 3)
      .map((g) => `<span class="overlay-genre">${escapeHtml(g)}</span>`)
      .join("");

    const watchLink = imdb
      ? `<a class="card-watch" href="/stream/${encodeURIComponent(imdb)}?type=movie&title=${encodeURIComponent(title).replace(/%20/g, "_")}">&#9654; Watch</a>`
      : "";

    return `<article class="movie-card browse-card row-card">
      <a class="poster" href="/browse/movie/${id}">
        ${posterInner}
        <span class="poster-tag">${escapeHtml(year)}</span>
        <span class="card-overlay">
          <span class="overlay-star">&#10022;</span>
          <span class="overlay-rating">${formatRating(movie.rating)}</span>
          ${overlayGenres}
          <span class="overlay-cta">View details</span>
        </span>
      </a>
      <div class="movie-card-info">
        <a class="movie-title" href="/browse/movie/${id}">${escapeHtml(title)}</a>
        <div class="card-meta">${escapeHtml(year)} <span>&#8226;</span> ${escapeHtml(genres[0] || "Movie")}</div>
        ${watchLink}
      </div>
    </article>`;
  }

  function fillHero(movie) {
    const hero = document.getElementById("cinemaHero");
    if (!hero || hero.dataset.heroAutofill !== "1" || !movie) return;
    const title = String(movie.title || movie.title_english || "");
    const backdrop = movie.background_image_original || movie.background_image || "";
    const poster = movie.medium_cover_image || "";
    const genres = Array.isArray(movie.genres) ? movie.genres.slice(0, 2).join(", ") : "";
    const overview = String(movie.description_full || movie.summary || "")
      .replace(/\s+/g, " ")
      .slice(0, 400);
    const imdb = String(movie.imdb_code || "");
    const watchUrl = imdb
      ? `/stream/${encodeURIComponent(imdb)}?type=movie&title=${encodeURIComponent(title).replace(/%20/g, "_")}`
      : "/stream";
    const detailUrl = `/browse/movie/${Number(movie.id) || 0}`;

    hero.classList.remove("hero-empty");
    hero.classList.add("cinema-hero");
    hero.removeAttribute("data-hero-autofill");
    if (backdrop) {
      hero.style.backgroundImage =
        `linear-gradient(90deg,rgba(5,5,5,.97) 4%,rgba(5,5,5,.78) 46%,rgba(5,5,5,.25) 100%),url('${backdrop.replace(/'/g, "%27")}')`;
    }
    hero.innerHTML = `
      <div class="cinema-hero-copy">
        <span class="slide-kicker">DIVAMAX SPOTLIGHT <i></i> LIVE PICK</span>
        <h2>${escapeHtml(title)}</h2>
        <div class="meta">
          ${movie.year ? `<span>${escapeHtml(movie.year)}</span>` : ""}
          ${genres ? `<span>${escapeHtml(genres)}</span>` : ""}
          ${movie.rating != null ? `<span>${Number(movie.rating).toFixed(1)}/10</span>` : ""}
        </div>
        <p>${escapeHtml(overview || "Stream this pick instantly on DIVAMAX.")}</p>
        <div class="button-row">
          <a class="btn btn-gold" href="${watchUrl}">&#9654; Watch now</a>
          <a class="btn btn-outline" href="${detailUrl}">More details</a>
        </div>
      </div>
      ${poster ? `<a class="slide-poster" href="${detailUrl}" aria-label="View ${escapeHtml(title)}"><img src="${escapeHtml(poster)}" alt="${escapeHtml(title)} poster" loading="lazy"></a>` : ""}`;
  }

  function skeletonCards(count) {
    let html = "";
    for (let i = 0; i < count; i++) {
      html += '<div class="browse-skeleton"><div class="sk-poster"></div><div class="sk-line"></div><div class="sk-line short"></div></div>';
    }
    return html;
  }

  async function fillRow(row) {
    const sort = row.dataset.sort || "";
    const url = "https://yts.mx/api/v2/list_movies.json?limit=18" +
      (sort ? "&sort_by=" + encodeURIComponent(sort) : "");
    try {
      const response = await fetch(url);
      const data = await response.json();
      if (!data || data.status !== "ok" || !Array.isArray(data.movies) || !data.movies.length) {
        throw new Error("empty");
      }
      row.innerHTML = data.movies.map(ytsCardHtml).join("");
      row.dataset.autofill = "0";
      // The default (trending) row also powers the hero placeholder.
      if (!sort) fillHero(data.movies[0]);
      return data.movies;
    } catch (err) {
      row.innerHTML = '<div class="empty-state trending-fallback"><div class="empty-icon">&#10022;</div><h3>This row is offline</h3><p>The live catalogue could not be reached — check your connection.</p><a class="btn btn-outline" href="/browse">Open Browse</a></div>';
      return [];
    }
  }

  async function autofill() {
    const rows = Array.from(document.querySelectorAll("[data-yts-row][data-autofill='1']"));
    const heroPending = document.getElementById("cinemaHero") &&
      document.getElementById("cinemaHero").dataset.heroAutofill === "1";
    if (!rows.length && !heroPending) return;

    if (!rows.length && heroPending) {
      // Only the hero needs data — fetch the default list directly.
      try {
        const response = await fetch("https://yts.mx/api/v2/list_movies.json?limit=18");
        const data = await response.json();
        if (data && data.status === "ok" && Array.isArray(data.movies) && data.movies.length) {
          fillHero(data.movies[0]);
        }
      } catch (err) { /* leave the welcome hero as-is */ }
      return;
    }
    await Promise.all(rows.map(fillRow));
  }

  /* Horizontal row arrows (same pattern as the featured slider). */
  function bindArrows() {
    document.querySelectorAll("[data-row-prev]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const track = document.getElementById(btn.dataset.rowPrev);
        if (track) track.scrollBy({ left: -track.clientWidth * 0.85, behavior: "smooth" });
      });
    });
    document.querySelectorAll("[data-row-next]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const track = document.getElementById(btn.dataset.rowNext);
        if (track) track.scrollBy({ left: track.clientWidth * 0.85, behavior: "smooth" });
      });
    });
  }

  bindArrows();
  autofill();
})();
