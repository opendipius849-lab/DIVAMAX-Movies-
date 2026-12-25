import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { collections, inCollection } from "@/lib/catalog";
import { MovieCard } from "@/components/MovieCard";

export const dynamicParams = false;

export function generateStaticParams() {
  return Object.keys(collections).map((slug) => ({ slug }));
}

export function generateMetadata({ params }: { params: { slug: string } }): Metadata {
  const c = collections[params.slug];
  if (!c) return { title: "Collection not found" };
  return { title: c.title, description: c.tagline };
}

export default function CollectionPage({ params }: { params: { slug: string } }) {
  const c = collections[params.slug];
  if (!c) notFound();
  const films = inCollection(params.slug);

  return (
    <div className="wrap">
      <section className="section">
        <span className="eyebrow">Collection</span>
        <h1 style={{ fontSize: "clamp(28px, 4vw, 42px)", letterSpacing: "-1.2px", margin: "10px 0 8px" }}>{c.title}</h1>
        <p style={{ color: "var(--muted)", maxWidth: 620, margin: 0 }}>{c.tagline}</p>
      </section>

      <section className="section" style={{ paddingTop: 0 }}>
        <div className="grid grid-5">
          {films.map((m) => (
            <MovieCard key={m.slug} movie={m} />
          ))}
        </div>
      </section>
    </div>
  );
}
