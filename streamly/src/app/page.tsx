import Link from "next/link";
import { collections, featured, inCollection, movies, runtimeLabel } from "@/lib/catalog";
import { MovieCard } from "@/components/MovieCard";

export default function HomePage() {
  const hero = featured()[0] ?? movies[0];
  const picks = movies.filter((m) => m.slug !== hero.slug).slice(0, 5);
  const noir = inCollection("film-noir").slice(0, 6);
  const openMovies = inCollection("open-movie").slice(0, 6);
  const quick = [...movies].sort((a, b) => a.runtime - b.runtime).slice(0, 6);

  return (
    <>
      <section className="hero">
        <div className="hero-bg">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={hero.poster} alt="" aria-hidden="true" />
        </div>
        <div className="wrap hero-inner">
          <span className="eyebrow">● Featured tonight</span>
          <h1>{hero.title}</h1>
          <div className="hero-meta">
            <span>{hero.year}</span>
            <span>·</span>
            <span>{runtimeLabel(hero.runtime)}</span>
            <span>·</span>
            <span>★ {hero.rating.toFixed(1)}</span>
            <span>·</span>
            <span>{hero.genres.join(", ")}</span>
          </div>
          <p>{hero.blurb}</p>
          <div className="hero-actions">
            <Link href={`/movies/${hero.slug}`} className="btn btn-primary">
              ▶ Watch now
            </Link>
            <Link href="/movies" className="btn btn-ghost">
              Browse all films
            </Link>
          </div>
        </div>
      </section>

      <div className="wrap">
        <section className="section">
          <div className="section-head">
            <div>
              <h2>Trending this week</h2>
              <p>Hand-picked from the public-domain and open-cinema shelves.</p>
            </div>
            <Link href="/movies" className="section-link">View all →</Link>
          </div>
          <div className="grid grid-5">
            {picks.map((m) => (
              <MovieCard key={m.slug} movie={m} />
            ))}
          </div>
        </section>

        <section className="section">
          <div className="section-head">
            <div>
              <h2>Film noir</h2>
              <p>Rain-slick streets, bad luck and worse company.</p>
            </div>
            <Link href="/collections/film-noir" className="section-link">See collection →</Link>
          </div>
          <div className="rail">
            {noir.map((m) => (
              <MovieCard key={m.slug} movie={m} />
            ))}
          </div>
        </section>

        <section className="section">
          <div className="section-head">
            <div>
              <h2>Open movies by Blender Studio</h2>
              <p>Made with open tools, released under open licences.</p>
            </div>
            <Link href="/collections/open-movie" className="section-link">See collection →</Link>
          </div>
          <div className="grid grid-6">
            {openMovies.map((m) => (
              <MovieCard key={m.slug} movie={m} badge="CC" />
            ))}
          </div>
        </section>

        <section className="section">
          <div className="section-head">
            <div>
              <h2>Quick watch</h2>
              <p>Short features and shorts you can finish in one sitting.</p>
            </div>
            <Link href="/movies?sort=runtime" className="section-link">Shortest first →</Link>
          </div>
          <div className="grid grid-6">
            {quick.map((m) => (
              <MovieCard key={m.slug} movie={m} />
            ))}
          </div>
        </section>

        <section className="section">
          <div
            style={{
              display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between",
              gap: 20, padding: 26, borderRadius: 16, border: "1px solid var(--line)",
              background: "linear-gradient(120deg, rgba(255,93,93,.10), rgba(240,180,41,.06))",
            }}
          >
            <div style={{ maxWidth: 620 }}>
              <span className="eyebrow" style={{ color: "#ff8b8b" }}>● Live television</span>
              <h2 style={{ margin: "8px 0 6px", fontSize: 26, letterSpacing: "-0.6px" }}>
                10,000+ live channels, in the same player
              </h2>
              <p style={{ color: "var(--muted)", margin: 0 }}>
                News, sport, movies and music from 200+ countries — browse by category and country, then watch without ever
                leaving Streamly.
              </p>
            </div>
            <Link href="/channels" className="btn btn-primary">
              Open Live TV →
            </Link>
          </div>
        </section>

        <section className="section">
          <div className="section-head">
            <div>
              <h2>Collections</h2>
              <p>Curated ways into the catalogue.</p>
            </div>
          </div>
          <div className="grid grid-5">
            {Object.entries(collections).map(([slug, c]) => (
              <Link key={slug} href={`/collections/${slug}`} className="channel-card">
                <h3 className="channel-name">{c.title}</h3>
                <p className="channel-sub">{c.tagline}</p>
                <span className="section-link">Explore →</span>
              </Link>
            ))}
          </div>
        </section>
      </div>
    </>
  );
}
