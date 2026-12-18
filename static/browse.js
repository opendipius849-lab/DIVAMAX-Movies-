/* DIVAMAX browse page — ported from JohnMwendwa/react-movies-app.
 *
 * The React app swapped lists without a full reload (searchMoviesContext
 * fetches list_movies.json on every debounced query/page change).  This
 * module reproduces that feel against the server-rendered page: debounced
 * search + pagination fetch the next HTML fragment and swap it in place,
 * with a skeleton (HomePageSkeleton) shown while loading.  Without JS the
 * form and links still work as plain server renders.
 */

(function () {
  "use strict";

  const form = document.getElementById("browseSearchForm");
  const input = document.getElementById("browseSearchInput");
  const grid = document.getElementById("browseGrid");
  if (!form || !input) return;

  const section = form.closest(".catalog-section") || document;

  function skeletonHtml(count) {
    let cards = "";
    for (let i = 0; i < count; i++) {
      cards += '<div class="browse-skeleton"><div class="sk-poster"></div><div class="sk-line"></div><div class="sk-line short"></div></div>';
    }
    return cards;
  }

  function swapFromDocument(doc) {
    const newGrid = doc.querySelector("#browseGrid");
    const newCount = doc.querySelector(".browse-count");
    const newPagination = doc.querySelector(".browse-pagination");
    const oldCount = section.querySelector(".browse-count");
    const oldPagination = section.querySelector(".browse-pagination");

    if (newCount && oldCount) oldCount.replaceWith(newCount.cloneNode(true));
    else if (newCount && !oldCount) form.insertAdjacentElement("afterend", newCount.cloneNode(true));

    if (newGrid) {
      const gridContainer = section.querySelector("#browseGrid");
      if (gridContainer) gridContainer.replaceWith(newGrid);
      else form.insertAdjacentElement("afterend", newGrid);
    }

    if (oldPagination) {
      if (newPagination) oldPagination.replaceWith(newPagination.cloneNode(true));
      else oldPagination.remove();
    } else if (newPagination) {
      const anchor = section.querySelector("#browseGrid");
      if (anchor) anchor.insertAdjacentElement("afterend", newPagination.cloneNode(true));
    }
    return Boolean(newGrid);
  }

  async function navigate(url, pushSearch) {
    const gridBox = section.querySelector("#browseGrid");
    if (gridBox) {
      gridBox.dataset.loading = "true";
      gridBox.innerHTML = skeletonHtml(10);
    }
    try {
      const response = await fetch(url, { headers: { "X-Requested-With": "fetch" } });
      if (!response.ok) throw new Error("bad status");
      const html = await response.text();
      const doc = new DOMParser().parseFromString(html, "text/html");
      if (!swapFromDocument(doc)) throw new Error("layout changed");
      if (pushSearch) {
        const next = new URL(url, window.location.origin);
        window.history.replaceState({}, "", next.pathname + next.search);
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      window.location.assign(url); // graceful fallback = plain navigation
    }
  }

  // Current filter state lives in the form's hidden inputs (genre/sort)
  // plus the visible search box — mirrors Movie_Finder's URL-preserved
  // filter/sort params.
  function buildUrl() {
    const params = new URLSearchParams();
    const q = input.value.trim();
    const genre = (form.querySelector('input[name="genre"]') || {}).value || "";
    const sort = (form.querySelector('input[name="sort"]') || {}).value || "";
    if (q) params.set("q", q);
    if (genre) params.set("genre", genre);
    if (sort) params.set("sort", sort);
    const qs = params.toString();
    return "/browse" + (qs ? "?" + qs : "");
  }

  let debounceTimer;
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    navigate(buildUrl(), true);
  });

  input.addEventListener("input", function () {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(function () {
      navigate(buildUrl(), true);
    }, 500); // same 500ms debounce as the React useDebounce hook
  });

  // Sort dropdown (Movie_Finder sort control) — apply immediately.
  const sortSelect = document.getElementById("browseSort");
  if (sortSelect) {
    sortSelect.addEventListener("change", function () {
      const hidden = form.querySelector('input[name="sort"]');
      if (hidden) hidden.value = sortSelect.value;
      navigate(buildUrl(), true);
    });
  }

  // Intercept pagination clicks for the same no-reload behaviour.
  document.addEventListener("click", function (event) {
    const link = event.target.closest(".browse-pagination a");
    if (!link) return;
    event.preventDefault();
    navigate(link.getAttribute("href"), true);
  });
})();
