"use client";

import Link from "next/link";
import { movies } from "@/lib/catalog";
import { MovieCard } from "./MovieCard";
import { useWatchlist } from "./WatchlistProvider";

export function WatchlistClient() {
  const { slugs, ready } = useWatchlist();
  const saved = slugs
    .map((s) => movies.find((m) => m.slug === s))
    .filter((m): m is (typeof movies)[number] => Boolean(m));

  return (
    <div className="wrap">
      <section className="section">
        <span className="eyebrow">Your shelf</span>
        <h1 style={{ fontSize: "clamp(28px, 4vw, 42px)", letterSpacing: "-1.2px", margin: "10px 0 8px" }}>Watchlist</h1>
        <p style={{ color: "var(--muted)", maxWidth: 620, margin: 0 }}>
          Saved in this browser only — nothing leaves your device.
        </p>
      </section>

      <section className="section" style={{ paddingTop: 0 }}>
        {!ready ? (
          <p className="channel-sub">Loading your watchlist…</p>
        ) : saved.length ? (
          <>
            <p className="channel-sub" style={{ marginBottom: 18 }}>
              {saved.length} {saved.length === 1 ? "film" : "films"} on your shelf
            </p>
            <div className="grid grid-5">
              {saved.map((m) => (
                <MovieCard key={m.slug} movie={m} />
              ))}
            </div>
          </>
        ) : (
          <div className="empty">
            <h3>Your watchlist is empty</h3>
            <p>Press “+ Watchlist” on any film and it will wait for you right here.</p>
            <Link href="/movies" className="btn btn-primary">Browse films</Link>
          </div>
        )}
      </section>
    </div>
  );
}
