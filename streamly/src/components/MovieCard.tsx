import Link from "next/link";
import type { Movie } from "@/lib/types";

export function MovieCard({ movie, badge }: { movie: Movie; badge?: string }) {
  return (
    <Link href={`/movies/${movie.slug}`} className="card" aria-label={`${movie.title} (${movie.year})`}>
      <div className="card-art">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={movie.poster} alt={`${movie.title} poster`} loading="lazy" />
        {badge ? <span className="card-badge">{badge}</span> : null}
        <span className="card-year">{movie.year}</span>
        <span className="card-play" aria-hidden="true">▶</span>
      </div>
      <h3 className="card-title">{movie.title}</h3>
      <p className="card-sub">
        {movie.genres[0]} · {movie.runtime}m · ★ {movie.rating.toFixed(1)}
      </p>
    </Link>
  );
}
