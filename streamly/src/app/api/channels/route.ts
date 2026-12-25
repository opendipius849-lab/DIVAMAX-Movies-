import { NextRequest, NextResponse } from "next/server";
import { fetchChannels, sanitizeLimit, sanitizePage, sanitizeQuery, sanitizeCode, sanitizeSort } from "@/lib/freetv";

export const runtime = "nodejs";
export const revalidate = 120;

export async function GET(request: NextRequest) {
  const p = request.nextUrl.searchParams;
  try {
    const data = await fetchChannels({
      q: sanitizeQuery(p.get("q")),
      category: sanitizeCode(p.get("category")),
      country: sanitizeCode(p.get("country")),
      online: p.get("online") === "1",
      sort: sanitizeSort(p.get("sort")),
      page: sanitizePage(p.get("page")),
      limit: sanitizeLimit(p.get("limit")),
    });
    return NextResponse.json(data, { headers: { "Cache-Control": "public, s-maxage=120, stale-while-revalidate=300" } });
  } catch {
    return NextResponse.json({ error: "Channel directory is temporarily unavailable" }, { status: 502 });
  }
}
