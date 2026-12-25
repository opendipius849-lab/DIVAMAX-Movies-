import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getMovie, movies, runtimeLabel, similarTo } from "@/lib/catalog";
import { MovieCard } from "@/components/MovieCard";
import { MoviePlayer } from "@/components/MoviePlayer";
import { WatchToggle } from "@/components/WatchToggle";

export const dynamicParams = false;

export function generateStaticParams() {
  return movies.map((m) => ({ slug: m.slug }));
}

export function generateMetadata({ params }: { params: { slug: string } }): Metadata {
  const movie = getMovie(params.slug);
  if (!movie) return { title: "Film not found" };
  return {
    title: `${movie.title} (${movie.year})`,
    description: movie.blurb,
    openGraph: { title: `${movie.title} (${movie.year})`, description: movie.blurb, images: [movie.poster] },
  };
}

export default function MoviePage({ params }: { params: { slug: string } }) {
  const movie = getMovie(params.slug);
  if (!movie) notFound();

  const related = similarTo(movie);

  return (
    <>
      <section className="detail">
        <div className="detail-bg">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={movie.poster} alt="" aria-hidden="true" />
        </div>
        <div className="wrap detail-inner">
          <div>
            <div className="detail-poster">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={movie.poster} alt={`${movie.title} poster`} />
            </div>
            <div style={{ marginTop: 16 }}>
              <WatchToggle slug={movie.slug} />
            </div>
          </div>

          <div style={{ minWidth: 0 }}>
            <span className="eyebrow">Film</span>
            <h1>{movie.title}</h1>
            <div className="meta-row">
              <span className="pill pill-accent">★ {movie.rating.toFixed(1)}</span>
              <span className="pill">{movie.year}</span>
              <span className="pill">{runtimeLabel(movie.runtime)}</span>
              {movie.genres.map((g) => (
                <span key={g} className="pill">{g}</span>
              ))}
            </div>
            <p className="synopsis">{movie.blurb}</p>

            <dl className="credits">
              <div><dt>Director</dt><dd>{movie.director}</dd></div>
              <div><dt>Cast</dt><dd>{movie.cast}</dd></div>
              <div><dt>Licence</dt><dd>{movie.license}</dd></div>
              <div>
                <dt>Source</dt>
                <dd>
                  <a href={movie.sourcePage} target="_blank" rel="noreferrer noopener" style={{ color: "var(--accent)" }}>
                    {movie.source} ↗
                  </a>
                </dd>
              </div>
            </dl>

            <MoviePlayer src={movie.streamUrl} title={movie.title} poster={movie.poster} />
          </div>
        </div>
      </section>

      {related.length ? (
        <div className="wrap">
          <section className="section">
            <div className="section-head">
              <div>
                <h2>You might also like</h2>
                <p>Films that share a genre or a shelf.</p>
              </div>
              <Link href="/movies" className="section-link">All films →</Link>
            </div>
            <div className="grid grid-5">
              {related.map((m) => (
                <MovieCard key={m.slug} movie={m} />
              ))}
            </div>
          </section>
        </div>
      ) : null}
    </>
  );
}
