/* DIVAMAX stream page — adapted from pulkitpareek18/netflix `script.js`.
 *
 * Ported behaviours:
 *  - 500ms debounced auto-search (searchInput keyup + timer)
 *  - shareable URLs via history.replaceState (updateURL / setUrl)
 *  - provider switching straight into the iframe (setVideo / PLAYER_CONFIG)
 *  - season & episode picking for series (episodeHighlight / printEpisodes),
 *    with the episode list served by DIVAMAX from the Free Movie Series DB
 *    instead of the original TMDB call.
 */

(function () {
  "use strict";

  /* ------------------------------------------------------------------ *
   * Landing page: IMDb suggestion search                                *
   * ------------------------------------------------------------------ */
  const searchInput = document.getElementById("streamSearchInput");
  const searchButton = document.getElementById("streamSearchButton");
  const resultsBox = document.getElementById("streamResults");
  const statusBox = document.getElementById("streamStatus");
  const emptyBox = document.getElementById("streamEmpty");
  const resultsTitle = document.getElementById("streamResultsTitle");

  function setQueryUrl(query) {
    const url = query
      ? window.location.pathname + "?q=" + encodeURIComponent(query).replace(/%20/g, "+")
      : window.location.pathname;
    window.history.replaceState({}, "", url);
  }

  function cardHtml(item) {
    const img = item.image
      ? `<img alt="${escapeHtml(item.title)}" src="${escapeHtml(item.image)}" loading="lazy">`
      : `<span class="poster-placeholder"><span>DIVAMAX</span><b>${escapeHtml(item.title)}</b></span>`;
    const kindLabel = item.kind === "tv" ? "Series" : item.kind === "movie" ? "Movie" : "Title";
    const next = item.kind === "tv"
      ? `/stream/${encodeURIComponent(item.imdb_id)}?type=tv&title=${encodeURIComponent(item.title)}`
      : `/stream/${encodeURIComponent(item.imdb_id)}?type=movie&title=${encodeURIComponent(item.title)}`;
    return `<a class="stream-card" href="${next}" title="${escapeHtml(item.title)}">
      ${img}
      <span class="stream-card-info">
        <h3>${escapeHtml(item.title)}</h3>
        <p>${escapeHtml(item.subtitle || kindLabel)}</p>
        <span class="stream-card-kind">${kindLabel}</span>
      </span>
    </a>`;
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function runSearch() {
    if (!searchInput || !resultsBox) return;
    const query = searchInput.value.trim();
    setQueryUrl(query);
    if (!query) {
      resultsBox.innerHTML = "";
      if (emptyBox) emptyBox.hidden = false;
      if (resultsTitle) resultsTitle.textContent = "Start typing to search";
      if (statusBox) statusBox.textContent = "";
      return;
    }
    if (emptyBox) emptyBox.hidden = true;
    if (statusBox) statusBox.textContent = "Searching IMDb…";
    if (resultsTitle) resultsTitle.textContent = `Results for “${query}”`;
    try {
      const response = await fetch("/api/imdb-search?q=" + encodeURIComponent(query));
      const data = await response.json();
      if (!data.ok) throw new Error(data.error || "search failed");
      if (statusBox) statusBox.textContent = data.results.length ? "" : "No titles matched that search.";
      resultsBox.innerHTML = data.results.map(cardHtml).join("");
      if (!data.results.length && emptyBox) emptyBox.hidden = false;
    } catch (err) {
      if (statusBox) statusBox.textContent = "IMDb search is temporarily unavailable — try again shortly.";
      resultsBox.innerHTML = "";
    }
  }

  if (searchInput) {
    let timer;
    searchInput.addEventListener("keyup", function () {
      clearTimeout(timer);
      timer = setTimeout(runSearch, 500); // same 500ms debounce as the original
    });
    if (searchButton) searchButton.addEventListener("click", runSearch);
    document.getElementById("browseSearchForm"); // no-op guard
    // Pre-fill from ?q= (fillSearchInput in the original)
    const params = new URLSearchParams(window.location.search);
    const preset = params.get("q");
    if (preset) {
      searchInput.value = preset.replace(/\+/g, " ");
      runSearch();
    }
  }

  /* ------------------------------------------------------------------ *
   * Watch page: provider buttons, sharing, episodes                     *
   * ------------------------------------------------------------------ */
  const frame = document.getElementById("streamFrame");
  const templatesBox = document.getElementById("providerTemplates");
  const providerButtons = Array.from(document.querySelectorAll("#playerProviders .provider-btn"));
  const shareBtn = document.getElementById("shareBtn");

  let providerTemplates = [];
  if (templatesBox) {
    try { providerTemplates = JSON.parse(templatesBox.textContent); } catch (e) { providerTemplates = []; }
  }

  function currentEpisodeState() {
    const list = document.getElementById("episodeList");
    const seasonSel = document.getElementById("seasonSelect");
    const episodeInp = document.getElementById("episodeInput");
    return {
      type: list ? list.dataset.type : "movie",
      imdb: list ? list.dataset.imdb : null,
      season: seasonSel ? parseInt(seasonSel.value, 10) || 1 : 1,
      episode: episodeInp ? parseInt(episodeInp.value, 10) || 1 : 1,
      title: list ? list.dataset.title : ""
    };
  }

  function formatTemplate(tpl, vars) {
    return tpl.replace(/\{id\}/g, vars.id).replace(/\{s\}/g, vars.s).replace(/\{e\}/g, vars.e);
  }

  function activeProviderKey() {
    const active = document.querySelector("#playerProviders .provider-btn.active");
    return active ? active.dataset.key : null;
  }

  // setUrl() from the original: keep the address bar shareable.
  function syncUrl(state) {
    const params = new URLSearchParams();
    if (state.type === "tv") {
      params.set("type", "tv");
      params.set("season", state.season);
      params.set("episode", state.episode);
    } else {
      params.set("type", "movie");
    }
    if (state.title) params.set("title", state.title.replace(/\s+/g, "_"));
    window.history.replaceState({}, "", `/stream/${state.imdb}?` + params.toString());
  }

  function loadEpisodeIntoPlayer(state) {
    if (!frame) return;
    const key = activeProviderKey();
    let chosen = providerTemplates.find((p) => p.key === key) || providerTemplates[0];
    if (!chosen) return;
    const vars = { id: state.imdb, s: state.season, e: state.episode };
    frame.src = formatTemplate(state.type === "tv" ? chosen.tv : chosen.movie, vars);
    frame.removeAttribute("title");
    frame.title = `${state.title || state.imdb} player`;
    syncUrl(state);
  }

  providerButtons.forEach((btn) => {
    btn.addEventListener("click", function () {
      providerButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const state = currentEpisodeState();
      if (state.type === "tv") {
        loadEpisodeIntoPlayer(state); // switch provider, keep the episode
      } else {
        frame.src = btn.dataset.url; // simple swap for movies
        syncUrl(state);
      }
    });
  });

  if (shareBtn) {
    shareBtn.addEventListener("click", async function () {
      try {
        await navigator.clipboard.writeText(window.location.href);
        shareBtn.textContent = "Copied!";
      } catch (e) {
        shareBtn.textContent = window.location.href;
      }
      setTimeout(() => { shareBtn.textContent = "Share link"; }, 1600);
    });
  }

  // Enlarge the screen — native fullscreen on the player shell.
  const fullscreenBtn = document.getElementById("fullscreenBtn");
  const playerShell = document.getElementById("streamPlayerShell");
  if (fullscreenBtn && playerShell) {
    fullscreenBtn.addEventListener("click", function () {
      try {
        if (document.fullscreenElement) {
          document.exitFullscreen();
        } else if (playerShell.requestFullscreen) {
          playerShell.requestFullscreen();
        } else if (playerShell.webkitRequestFullscreen) {
          playerShell.webkitRequestFullscreen();
        }
      } catch (e) { /* browser refused — ignore */ }
    });
    document.addEventListener("fullscreenchange", function () {
      fullscreenBtn.textContent = document.fullscreenElement ? "✕ Exit" : "⛶ Fullscreen";
    });
  }

  /* ------------------------------------------------------------------ *
   * Episode list (series) — fetch from DIVAMAX /api/fmdb/episodes       *
   * ------------------------------------------------------------------ */
  const episodeList = document.getElementById("episodeList");
  const seasonSelect = document.getElementById("seasonSelect");
  const episodeInput = document.getElementById("episodeInput");
  const episodeGo = document.getElementById("episodeGo");

  function renderEpisodes(episodes) {
    if (!episodeList) return;
    episodeList.innerHTML = episodes
      .map((ep) => {
        const num = String(ep.episode).padStart(2, "0");
        const active = parseInt(episodeList.dataset.episode, 10) === ep.episode
          && parseInt(episodeList.dataset.season, 10) === parseInt(episodeList.dataset.season, 10);
        return `<button type="button" class="episode-chip${active && ep.episode === parseInt(episodeList.dataset.episode, 10) ? " selected" : ""}" data-episode="${ep.episode}">E${num}<span>${escapeHtml(ep.title)}</span></button>`;
      })
      .join("");
  }

  async function loadEpisodes(season) {
    if (!episodeList) return;
    const imdb = episodeList.dataset.imdb;
    episodeList.innerHTML = '<div class="episode-loading">Loading episode list…</div>';
    try {
      const response = await fetch(`/api/fmdb/episodes?tt=${encodeURIComponent(imdb)}&lsn=${encodeURIComponent(season)}`);
      const data = await response.json();
      if (!data.ok) throw new Error(data.error || "failed");
      episodeList.dataset.season = String(season);
      renderEpisodes(data.episodes);
    } catch (err) {
      episodeList.innerHTML = `<div class="episode-loading">Episode list unavailable — use the season &amp; episode boxes above to play.</div>`;
    }
  }

  if (episodeList) {
    loadEpisodes(episodeList.dataset.season || "1");

    episodeList.addEventListener("click", function (event) {
      const chip = event.target.closest(".episode-chip");
      if (!chip) return;
      const state = currentEpisodeState();
      state.episode = parseInt(chip.dataset.episode, 10) || 1;
      episodeInput.value = state.episode;
      episodeList.dataset.episode = String(state.episode);
      episodeList.querySelectorAll(".episode-chip").forEach((c) => c.classList.remove("selected"));
      chip.classList.add("selected");
      loadEpisodeIntoPlayer(state);
    });
  }

  if (seasonSelect) {
    seasonSelect.addEventListener("change", function () {
      const state = currentEpisodeState();
      state.season = parseInt(seasonSelect.value, 10) || 1;
      state.episode = 1;
      if (episodeInput) episodeInput.value = 1;
      episodeList.dataset.season = String(state.season);
      episodeList.dataset.episode = "1";
      loadEpisodes(state.season);
      loadEpisodeIntoPlayer(state);
    });
  }

  if (episodeGo) {
    episodeGo.addEventListener("click", function () {
      const state = currentEpisodeState();
      loadEpisodeIntoPlayer(state);
    });
  }
})();
