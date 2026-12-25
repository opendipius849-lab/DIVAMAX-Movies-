import type { MetadataRoute } from "next";
import { collections, movies } from "@/lib/catalog";
import { SITE_URL } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  const base = SITE_URL;
  const staticRoutes = ["", "/movies", "/collections", "/channels", "/watchlist"].map((path) => ({
    url: `${base}${path}`,
    lastModified: new Date(),
    changeFrequency: "daily" as const,
    priority: path === "" ? 1 : 0.8,
  }));
  const movieRoutes = movies.map((m) => ({
    url: `${base}/movies/${m.slug}`,
    lastModified: new Date(),
    changeFrequency: "monthly" as const,
    priority: 0.6,
  }));
  const collectionRoutes = Object.keys(collections).map((slug) => ({
    url: `${base}/collections/${slug}`,
    lastModified: new Date(),
    changeFrequency: "weekly" as const,
    priority: 0.5,
  }));
  return [...staticRoutes, ...movieRoutes, ...collectionRoutes];
}
