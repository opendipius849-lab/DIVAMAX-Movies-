import type { Metadata } from "next";
import Link from "next/link";
import { collections, inCollection } from "@/lib/catalog";

export const metadata: Metadata = {
  title: "Collections",
  description: "Curated collections of public-domain classics, film noir, late-night horror and open movies.",
};

export default function CollectionsPage() {
  const entries = Object.entries(collections);
  return (
    <div className="wrap">
      <section className="section">
        <span className="eyebrow">Curated</span>
        <h1 style={{ fontSize: "clamp(28px, 4vw, 42px)", letterSpacing: "-1.2px", margin: "10px 0 8px" }}>Collections</h1>
        <p style={{ color: "var(--muted)", maxWidth: 620, margin: 0 }}>
          Ready-made entry points into the library — each one a mood rather than a genre.
        </p>
      </section>

      <section className="section" style={{ paddingTop: 0 }}>
        <div className="grid grid-3" style={{ display: "grid", gap: 20, gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))" }}>
          {entries.map(([slug, c]) => {
            const count = inCollection(slug).length;
            return (
              <Link key={slug} href={`/collections/${slug}`} className="channel-card" style={{ padding: 22 }}>
                <h2 className="channel-name" style={{ fontSize: 20 }}>{c.title}</h2>
                <p className="channel-sub">{c.tagline}</p>
                <span className="section-link">
                  {count} {count === 1 ? "film" : "films"} →
                </span>
              </Link>
            );
          })}
        </div>
      </section>
    </div>
  );
}
