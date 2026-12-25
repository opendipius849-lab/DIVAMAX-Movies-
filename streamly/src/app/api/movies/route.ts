import { NextRequest, NextResponse } from "next/server";
import { genres, movies } from "@/lib/catalog";

export const dynamic = "force-static";

export function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  const q = (params.get("q") || "").trim().toLowerCase().slice(0, 60);
  const genre = (params.get("genre") || "").trim();
  const collection = (params.get("collection") || "").trim();

  let items = movies;
  if (q) {
    items = items.filter((m) =>
      [m.title, m.director, m.cast, m.blurb, ...m.genres].join(" ").toLowerCase().includes(q),
    );
  }
  if (genre) items = items.filter((m) => m.genres.some((g) => g.toLowerCase() === genre.toLowerCase()));
  if (collection) items = items.filter((m) => m.collection === collection);

  return NextResponse.json({
    total: items.length,
    genres: genres(),
    items: items.map(({ streamUrl, ...rest }) => rest),
  });
}
