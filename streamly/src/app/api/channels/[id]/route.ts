import { NextRequest, NextResponse } from "next/server";
import { fetchChannel, sanitizeId } from "@/lib/freetv";

export const runtime = "nodejs";
export const revalidate = 120;

export async function GET(_request: NextRequest, { params }: { params: { id: string } }) {
  const id = sanitizeId(decodeURIComponent(params.id));
  if (!id) return NextResponse.json({ error: "Invalid channel id" }, { status: 400 });

  const channel = await fetchChannel(id);
  if (!channel) return NextResponse.json({ error: "Channel not found" }, { status: 404 });

  return NextResponse.json(
    { item: channel },
    { headers: { "Cache-Control": "public, s-maxage=120, stale-while-revalidate=300" } },
  );
}
