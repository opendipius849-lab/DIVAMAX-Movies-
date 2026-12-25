import { NextResponse } from "next/server";
import { fetchMeta } from "@/lib/freetv";

export const runtime = "nodejs";
export const revalidate = 600;

export async function GET() {
  try {
    const meta = await fetchMeta();
    return NextResponse.json(meta, { headers: { "Cache-Control": "public, s-maxage=600, stale-while-revalidate=1200" } });
  } catch {
    return NextResponse.json({ error: "Channel directory is temporarily unavailable" }, { status: 502 });
  }
}
