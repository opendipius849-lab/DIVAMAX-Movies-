import type { Channel, ChannelDetail, ChannelListResponse, Facet, Meta } from "./types";

/**
 * Server-side client for the FreeTV public JSON API.
 * The browser never talks to freetv directly: every route below runs on the
 * Next.js server so upstream host rules (CORS, Origin) stay in one place.
 */
const UPSTREAM = process.env.FREETV_API_BASE || "https://freetv.fuckyouthisismywebsite.com";

const UA =
  "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36";

export const LIMITS = [12, 24, 48] as const;
const SORTS = ["relevance", "name", "number", "quality", "country"] as const;

export function sanitizeId(value: string): string | null {
  if (!/^[A-Za-z0-9._-]{1,80}$/.test(value)) return null;
  return value;
}

export function sanitizeLimit(raw: string | null | undefined): number {
  const n = Number(raw);
  return (LIMITS as readonly number[]).includes(n) ? n : 24;
}

export function sanitizePage(raw: string | null | undefined): number {
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 1) return 1;
  return Math.min(Math.floor(n), 500);
}

export function sanitizeSort(raw: string | null | undefined): string {
  return (SORTS as readonly string[]).includes(raw || "") ? (raw as string) : "relevance";
}

export function sanitizeQuery(raw: string | null | undefined): string {
  return (raw || "").trim().slice(0, 60);
}

export function sanitizeCode(raw: string | null | undefined): string {
  const v = (raw || "").trim();
  return /^[A-Za-z]{2,3}$/.test(v) ? v : "";
}

async function upstream<T>(path: string, revalidate = 300): Promise<T> {
  const res = await fetch(`${UPSTREAM}${path}`, {
    headers: {
      Accept: "application/json",
      "User-Agent": UA,
      Origin: UPSTREAM,
      Referer: `${UPSTREAM}/`,
    },
    next: { revalidate },
    signal: AbortSignal.timeout(20_000),
  });
  if (!res.ok) throw new Error(`FreeTV upstream ${res.status} for ${path}`);
  return (await res.json()) as T;
}

export async function fetchMeta(): Promise<Meta> {
  const raw = await upstream<Meta & { health?: { online?: number } }>("/api/meta", 600);
  return {
    channels: raw.channels,
    streams: raw.streams,
    channelsWithStreams: raw.channelsWithStreams,
    online: raw.health?.online,
    version: raw.version,
  };
}

export async function fetchFacets(): Promise<{ categories: Facet[]; countries: Facet[] }> {
  type RawCat = { id: string; name: string; channelCount: number };
  type RawCountry = { code: string; name: string; channelCount: number };
  const [cats, countries] = await Promise.all([
    upstream<RawCat[]>("/api/categories", 3600),
    upstream<RawCountry[]>("/api/countries", 3600),
  ]);
  return {
    categories: cats
      .map((c) => ({ id: c.id, name: c.name, count: c.channelCount }))
      .sort((a, b) => b.count - a.count),
    countries: countries
      .map((c) => ({ id: c.code, name: c.name, count: c.channelCount }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 60),
  };
}

export type ChannelQuery = {
  q?: string;
  category?: string;
  country?: string;
  online?: boolean;
  sort?: string;
  page?: number;
  limit?: number;
};

export function buildChannelQuery(input: ChannelQuery): URLSearchParams {
  const params = new URLSearchParams();
  const q = sanitizeQuery(input.q);
  if (q) params.set("q", q);
  const category = sanitizeCode(input.category);
  if (category) params.set("category", category);
  const country = sanitizeCode(input.country);
  if (country) params.set("country", country);
  if (input.online) params.set("online", "1");
  const sort = sanitizeSort(input.sort);
  if (sort !== "relevance") params.set("sort", sort);
  params.set("page", String(sanitizePage(String(input.page ?? 1))));
  params.set("limit", String(sanitizeLimit(String(input.limit ?? 24))));
  return params;
}

export async function fetchChannels(input: ChannelQuery): Promise<ChannelListResponse> {
  const params = buildChannelQuery(input);
  const data = await upstream<ChannelListResponse>(`/api/channels?${params.toString()}`, 120);
  return {
    total: data.total ?? 0,
    page: data.page ?? 1,
    limit: data.limit ?? 24,
    items: Array.isArray(data.items) ? data.items : [],
  };
}

export async function fetchChannel(id: string): Promise<ChannelDetail | null> {
  const safe = sanitizeId(id);
  if (!safe) return null;
  type Raw = Omit<ChannelDetail, "streams" | "online"> & {
    streams?: ChannelDetail["streams"];
    online?: boolean;
  };
  let raw: Raw;
  try {
    raw = await upstream<Raw>(`/api/channels/${encodeURIComponent(safe)}`, 120);
  } catch {
    return null;
  }
  const streams = Array.isArray(raw.streams) ? raw.streams : [];
  return {
    ...raw,
    streams,
    // The detail endpoint omits a top-level `online` flag, so derive it.
    online: typeof raw.online === "boolean" ? raw.online : streams.some((s) => s.online),
  };
}

export function logoUrl(id: string): string {
  return `/api/channels/${encodeURIComponent(id)}/logo`;
}

export async function fetchLogo(id: string): Promise<{ body: ArrayBuffer; contentType: string } | null> {
  const safe = sanitizeId(id);
  if (!safe) return null;
  const res = await fetch(`${UPSTREAM}/logo/${encodeURIComponent(safe)}`, {
    headers: { "User-Agent": UA, Origin: UPSTREAM, Referer: `${UPSTREAM}/` },
    next: { revalidate: 86_400 },
    signal: AbortSignal.timeout(15_000),
  });
  if (!res.ok) return null;
  const buf = await res.arrayBuffer();
  if (buf.byteLength === 0 || buf.byteLength > 3_000_000) return null;
  return { body: buf, contentType: res.headers.get("content-type") || "image/png" };
}

export const FALLBACK_LOGO =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 90"><rect width="160" height="90" rx="10" fill="#141821"/><text x="80" y="56" font-family="Arial,Helvetica,sans-serif" font-size="26" font-weight="700" fill="#5c6478" text-anchor="middle">LIVE</text></svg>`,
  );

export function normalizeChannel(c: Partial<Channel> & { id: string }): Channel {
  return {
    id: c.id,
    number: c.number ?? 0,
    name: c.name ?? c.id,
    country: c.country ?? "",
    countryName: c.countryName ?? "",
    flag: c.flag ?? "",
    categories: c.categories ?? [],
    languages: c.languages ?? [],
    network: c.network ?? null,
    isNsfw: Boolean(c.isNsfw),
    streamCount: c.streamCount ?? 0,
    bestQuality: c.bestQuality ?? "",
    online: Boolean(c.online),
    browserPlayable: Boolean(c.browserPlayable),
    hasGuide: Boolean(c.hasGuide),
  };
}
