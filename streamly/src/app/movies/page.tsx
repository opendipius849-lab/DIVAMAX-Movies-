import type { Metadata } from "next";
import { Suspense } from "react";
import { MovieFilters } from "@/components/MovieFilters";

export const metadata: Metadata = {
  title: "Movies",
  description: "Browse and search every film in the Streamly catalogue.",
};

export default function MoviesPage() {
  return (
    <div className="wrap">
      <section className="section" style={{ paddingBottom: 18 }}>
        <span className="eyebrow">The library</span>
        <h1 style={{ fontSize: "clamp(28px, 4vw, 42px)", letterSpacing: "-1.2px", margin: "10px 0 8px" }}>Movies</h1>
        <p style={{ color: "var(--muted)", maxWidth: 640, margin: 0 }}>
          Every film streams directly from the Internet Archive. Filter by genre, search by director or cast, then press play.
        </p>
      </section>
      <section className="section" style={{ paddingTop: 0 }}>
        <Suspense fallback={<p className="channel-sub">Loading the catalogue…</p>}>
          <MovieFilters />
        </Suspense>
      </section>
    </div>
  );
}
