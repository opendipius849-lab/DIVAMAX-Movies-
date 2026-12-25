import { NextResponse } from "next/server";
import { getMovie, similarTo } from "@/lib/catalog";

export const dynamic = "force-static";

export function GET(_request: Request, { params }: { params: { slug: string } }) {
  const movie = getMovie(params.slug);
  if (!movie) {
    return NextResponse.json({ error: "Film not found" }, { status: 404 });
  }
  return NextResponse.json({ item: movie, similar: similarTo(movie) });
}
