"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { movies, genres } from "@/lib/catalog";
import type { Movie } from "@/lib/types";
import { MovieCard } from "./MovieCard";

const SORTS: Record<string, (a: Movie, b: Movie) => number> = {
  featured: () => 0,
  title: (a, b) => a.title.localeCompare(b.title),
  year: (a, b) => b.year - a.year,
  rating: (a, b) => b.rating - a.rating,
  runtime: (a, b) => a.runtime - b.runtime,
};

export function MovieFilters() {
  const router = useRouter();
  const params = useSearchParams();
  const initialQ = params.get("q") ?? "";
  const initialGenre = params.get("genre") ?? "";
  const initialSort = params.get("sort") ?? "featured";

  const [q, setQ] = useState(initialQ);
  const [genre, setGenre] = useState(initialGenre);
  const [sort, setSort] = useState(initialSort);

  useEffect(() => setQ(initialQ), [initialQ]);
  useEffect(() => setGenre(initialGenre), [initialGenre]);
  useEffect(() => setSort(initialSort), [initialSort]);

  const allGenres = useMemo(() => genres(), []);

  const sync = (next: { q?: string; genre?: string; sort?: string }) => {
    const p = new URLSearchParams();
    const nq = next.q ?? q;
    const ng = next.genre ?? genre;
    const ns = next.sort ?? sort;
    if (nq.trim()) p.set("q", nq.trim());
    if (ng) p.set("genre", ng);
    if (ns && ns !== "featured") p.set("sort", ns);
    const qs = p.toString();
    router.replace(qs ? `/movies?${qs}` : "/movies", { scroll: false });
  };

  const results = useMemo(() => {
    const needle = q.trim().toLowerCase();
    let list = movies.filter((m) => {
      if (genre && !m.genres.some((g) => g.toLowerCase() === genre.toLowerCase())) return false;
      if (!needle) return true;
      return [m.title, m.director, m.cast, m.blurb, ...m.genres].join(" ").toLowerCase().includes(needle);
    });
    const fn = SORTS[sort] ?? SORTS.featured;
    list = [...list].sort(fn);
    return list;
  }, [q, genre, sort]);

  const reset = () => {
    setQ("");
    setGenre("");
    setSort("featured");
    router.replace("/movies", { scroll: false });
  };

  const dirty = Boolean(q.trim() || genre || (sort && sort !== "featured"));

  return (
    <div>
      <div className="toolbar">
        <input
          type="search"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            sync({ q: e.target.value });
          }}
          placeholder="Search by title, director, cast or genre…"
          aria-label="Search films"
        />
        <div className="field">
          <label htmlFor="sort">Sort</label>
          <select
            id="sort"
            value={sort}
            onChange={(e) => {
              setSort(e.target.value);
              sync({ sort: e.target.value });
            }}
          >
            <option value="featured">Featured</option>
            <option value="title">Title A–Z</option>
            <option value="year">Newest first</option>
            <option value="rating">Highest rated</option>
            <option value="runtime">Shortest first</option>
          </select>
        </div>
      </div>

      <div className="chip-row" style={{ marginBottom: 22 }}>
        <button className={`chip${genre === "" ? " active" : ""}`} onClick={() => { setGenre(""); sync({ genre: "" }); }}>
          All films
        </button>
        {allGenres.map((g) => (
          <button
            key={g}
            className={`chip${genre.toLowerCase() === g.toLowerCase() ? " active" : ""}`}
            onClick={() => { setGenre(g); sync({ genre: g }); }}
          >
            {g}
          </button>
        ))}
      </div>

      <p className="channel-sub" style={{ marginBottom: 18 }} aria-live="polite">
        {results.length} {results.length === 1 ? "film" : "films"}
        {genre ? ` in ${genre}` : ""}
        {q.trim() ? ` matching “${q.trim()}”` : ""}
      </p>

      {results.length ? (
        <div className="grid grid-5">
          {results.map((m) => (
            <MovieCard key={m.slug} movie={m} />
          ))}
        </div>
      ) : (
        <div className="empty">
          <h3>No films match that search</h3>
          <p>Try a shorter title, a different genre, or clear the filters.</p>
          <button className="btn btn-primary" onClick={reset} disabled={!dirty}>
            Reset filters
          </button>
        </div>
      )}
    </div>
  );
}
