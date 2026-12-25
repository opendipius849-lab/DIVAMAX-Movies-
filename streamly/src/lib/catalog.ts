import { CATALOG_TSV } from "./catalog-data";
import type { Movie } from "./types";

/**
 * Films are stored as one tab-separated line each (see catalog-data.ts) so the
 * catalogue stays small in the repository. Stream and poster URLs are built
 * from the verified Internet Archive identifier + file name.
 */
function build(): Movie[] {
  return CATALOG_TSV.split("\n")
    .map((line) => line.trimEnd())
    .filter(Boolean)
    .map((line) => {
      const cols = line.split("\t");
      const [
        slug, title, year, director, cast, genres, runtime, rating, collection,
        identifier, file, sizeMb, license, blurb,
      ] = cols;
      const encoded = encodeURIComponent(file);
      return {
        slug,
        title,
        year: Number(year),
        director,
        cast,
        genres: genres.split(";").filter(Boolean),
        runtime: Number(runtime),
        rating: Number(rating),
        collection,
        blurb,
        source: "Internet Archive",
        identifier,
        file,
        streamUrl: `https://archive.org/download/${identifier}/${encoded}`,
        license,
        sourcePage: `https://archive.org/details/${identifier}`,
        poster: `https://archive.org/services/img/${identifier}`,
        sizeMb: Number(sizeMb),
      } satisfies Movie;
    });
}

export const movies: Movie[] = build();

export const collections: Record<string, { title: string; tagline: string }> = {
  "public-domain": {
    title: "Public Domain Classics",
    tagline: "Landmarks of cinema that anyone may watch, share and remix.",
  },
  "film-noir": {
    title: "Film Noir",
    tagline: "Rain-slick streets, bad luck and worse company.",
  },
  "late-night": {
    title: "Late Night",
    tagline: "Horror, dread and gloriously strange double features.",
  },
  "open-movie": {
    title: "Open Movies",
    tagline: "Blender Studio's open films, made with open tools and open licences.",
  },
  "quick-watch": {
    title: "Quick Watch",
    tagline: "Under 90 minutes. No excuses.",
  },
};

export function getMovie(slug: string): Movie | undefined {
  return movies.find((m) => m.slug === slug);
}

export function genres(): string[] {
  return Array.from(new Set(movies.flatMap((m) => m.genres))).sort();
}

export function inCollection(slug: string): Movie[] {
  return movies.filter((m) => m.collection === slug);
}

export function similarTo(movie: Movie, limit = 4): Movie[] {
  return movies
    .filter((m) => m.slug !== movie.slug)
    .map((m) => ({
      movie: m,
      score: m.genres.filter((g) => movie.genres.includes(g)).length * 2 + (m.collection === movie.collection ? 1 : 0),
    }))
    .filter((s) => s.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((s) => s.movie);
}

export function featured(): Movie[] {
  return ["charade-1963", "metropolis-1927", "night-of-the-living-dead-1968", "sintel-2010", "the-general-1926"]
    .map(getMovie)
    .filter((m): m is Movie => Boolean(m));
}

export function runtimeLabel(mins: number): string {
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return h ? `${h}h ${m}m` : `${m}m`;
}
