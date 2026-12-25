import type { Metadata } from "next";
import { WatchlistClient } from "@/components/WatchlistClient";

export const metadata: Metadata = {
  title: "Watchlist",
  description: "Films you have saved to watch later — stored in your browser.",
};

export default function WatchlistPage() {
  return <WatchlistClient />;
}
