"use client";

import { useEffect, useState } from "react";
import { useWatchlist } from "./WatchlistProvider";

export function WatchToggle({ slug, size = "md" }: { slug: string; size?: "sm" | "md" }) {
  const { has, toggle, ready } = useWatchlist();
  const [note, setNote] = useState("");
  const saved = ready && has(slug);

  useEffect(() => {
    if (!note) return;
    const t = setTimeout(() => setNote(""), 2200);
    return () => clearTimeout(t);
  }, [note]);

  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
      <button
        type="button"
        className={`btn ${size === "sm" ? "btn-sm" : ""} ${saved ? "btn-primary" : ""}`}
        aria-pressed={saved}
        onClick={() => {
          const added = toggle(slug);
          setNote(added ? "Added to watchlist" : "Removed from watchlist");
        }}
      >
        {saved ? "✓ In watchlist" : "+ Watchlist"}
      </button>
      {note ? (
        <span role="status" style={{ color: "var(--accent)", fontSize: 13, fontWeight: 600 }}>
          {note}
        </span>
      ) : null}
    </span>
  );
}
