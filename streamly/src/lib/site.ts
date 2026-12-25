/**
 * The public address of this site, used for metadata, the sitemap and robots.
 *
 * Order of preference:
 *   1. NEXT_PUBLIC_SITE_URL — set this in Render if you use a custom domain.
 *   2. RENDER_EXTERNAL_URL — set automatically by Render on every service, so
 *      the sitemap and share links work with no configuration at all.
 *   3. A placeholder, for local development.
 */
const FALLBACK = "https://streamly.example";

export const SITE_URL = (
  process.env.NEXT_PUBLIC_SITE_URL ||
  process.env.RENDER_EXTERNAL_URL ||
  FALLBACK
).replace(/\/+$/, "");
