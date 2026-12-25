import type { Metadata } from "next";
import { ChannelsBrowser } from "@/components/ChannelsBrowser";
import { fetchFacets, fetchMeta } from "@/lib/freetv";

export const metadata: Metadata = {
  title: "Live TV",
  description: "Browse thousands of live TV channels by category and country, and watch them in the Streamly player.",
};

export const revalidate = 300;

export default async function ChannelsPage() {
  let facets: { categories: { id: string; name: string; count: number }[]; countries: { id: string; name: string; count: number }[] } = {
    categories: [],
    countries: [],
  };
  let meta = { channels: 0, streams: 0, channelsWithStreams: 0, online: 0 };

  try {
    const [f, m] = await Promise.all([fetchFacets(), fetchMeta()]);
    facets = f;
    meta = { channels: m.channels, streams: m.streams, channelsWithStreams: m.channelsWithStreams, online: m.online ?? 0 };
  } catch {
    /* directory unreachable — the client shows its own error state */
  }

  return (
    <div className="wrap">
      <section className="section" style={{ paddingBottom: 16 }}>
        <span className="eyebrow" style={{ color: "#ff8b8b" }}>● Live television</span>
        <h1 style={{ fontSize: "clamp(28px, 4vw, 42px)", letterSpacing: "-1.2px", margin: "10px 0 8px" }}>Live TV</h1>
        <p style={{ color: "var(--muted)", maxWidth: 660, margin: "0 0 16px" }}>
          Public broadcast streams indexed by the FreeTV directory. Pick a category or country, then open a channel to watch it
          in the Streamly player.
        </p>
        <div className="stat-row">
          <span><b>{meta.channels.toLocaleString()}</b> channels indexed</span>
          <span><b>{meta.channelsWithStreams.toLocaleString()}</b> with a published stream</span>
          <span><b>{meta.online.toLocaleString()}</b> recently online</span>
        </div>
      </section>

      <section className="section" style={{ paddingTop: 0 }}>
        <ChannelsBrowser categories={facets.categories} countries={facets.countries} />
      </section>
    </div>
  );
}
