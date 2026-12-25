import { NextResponse } from "next/server";
import { FALLBACK_LOGO, fetchLogo, sanitizeId } from "@/lib/freetv";

export const runtime = "nodejs";
export const revalidate = 86400;

export async function GET(_request: Request, { params }: { params: { id: string } }) {
  const id = sanitizeId(decodeURIComponent(params.id));
  const fallback = () => {
    const url = new URL(FALLBACK_LOGO);
    return NextResponse.redirect(url, 307);
  };
  if (!id) return fallback();

  try {
    const logo = await fetchLogo(id);
    if (!logo) return fallback();
    return new NextResponse(logo.body, {
      headers: {
        "Content-Type": logo.contentType,
        "Cache-Control": "public, s-maxage=86400, stale-while-revalidate=604800",
      },
    });
  } catch {
    return fallback();
  }
}
