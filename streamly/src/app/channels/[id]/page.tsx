import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { LivePlayer } from "@/components/LivePlayer";
import { fetchChannel, fetchChannels } from "@/lib/freetv";
import type { Channel } from "@/lib/types";

export const revalidate = 120;

type Props = { params: { id: string } };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const id = decodeURIComponent(params.id);
  try {
    const channel = await fetchChannel(id);
    if (!channel) return { title: "Channel not found" };
    return {
      title: `${channel.name} — Live TV`,
      description: `Watch ${channel.name} live on Streamly. ${channel.countryName} · ${channel.categories.map((c) => c.name).join(", ")}.`,
    };
  } catch {
    return { title: "Live TV" };
  }
}

export default async function ChannelPage({ params }: Props) {
  const id = decodeURIComponent(params.id);
  const channel = await fetchChannel(id);
  if (!channel) notFound();

  let related: Channel[] = [];
  try {
    const primary = channel.categories[0]?.id;
    const res = await fetchChannels({ country: channel.country, category: primary, online: true, limit: 12, page: 1 });
    related = res.items.filter((c) => c.id !== channel.id).slice(0, 8);
  } catch {
    related = [];
  }

  return (
    <div className="wrap">
      <section className="section" style={{ paddingBottom: 8 }}>
        <Link href="/channels" className="section-link">← All live channels</Link>
      </section>

      <section className="section" style={{ paddingTop: 0, paddingBottom: 20 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center", marginBottom: 12 }}>
          {channel.online ? <span className="badge badge-live">LIVE</span> : <span className="badge badge-off">Offline</span>}
          {channel.flag ? <span className="pill">{channel.flag} {channel.countryName}</span> : null}
          {channel.categories.map((c) => (
            <span key={c.id} className="pill">{c.name}</span>
          ))}
          {channel.number ? <span className="pill">#{channel.number}</span> : null}
        </div>

        <h1 style={{ fontSize: "clamp(28px, 4vw, 44px)", letterSpacing: "-1.2px", margin: "0 0 18px", lineHeight: 1.08 }}>
          {channel.name}
        </h1>

        <LivePlayer streams={channel.streams} channelName={channel.name} />
      </section>

      <section className="section" style={{ paddingTop: 6, paddingBottom: 30 }}>
        <div className="grid grid-3" style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fill, minmax(210px, 1fr))" }}>
          <Meta label="Network" value={channel.network || "—"} />
          <Meta label="Language" value={channel.languages.map((l) => l.name).join(", ") || "—"} />
          <Meta label="Broadcast area" value={channel.countryName || "—"} />
          <Meta label="Feeds" value={String(channel.streams.length)} />
        </div>

        {channel.website ? (
          <p style={{ marginTop: 18 }}>
            <a className="btn btn-sm" href={channel.website} target="_blank" rel="noreferrer noopener">
              Official website ↗
            </a>
          </p>
        ) : null}
      </section>

      {related.length ? (
        <section className="section" style={{ paddingTop: 0 }}>
          <div className="section-head">
            <div>
              <h2>More like this</h2>
              <p>Other channels from the same region and category.</p>
            </div>
            <Link href="/channels" className="section-link">Browse all →</Link>
          </div>
          <div className="grid grid-4">
            {related.map((ch) => (
              <Link key={ch.id} href={`/channels/${encodeURIComponent(ch.id)}`} className="channel-card">
                <div className="channel-logo">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={`/api/channels/${encodeURIComponent(ch.id)}/logo`} alt="" loading="lazy" />
                </div>
                <div>
                  <h3 className="channel-name">{ch.name}</h3>
                  <p className="channel-sub">{ch.flag} {ch.countryName}</p>
                </div>
              </Link>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ padding: 16, borderRadius: 12, border: "1px solid var(--line)", background: "var(--panel)" }}>
      <p className="channel-sub" style={{ margin: 0, textTransform: "uppercase", letterSpacing: "0.7px", fontSize: 11.5 }}>{label}</p>
      <p style={{ margin: "6px 0 0", fontWeight: 700 }}>{value}</p>
    </div>
  );
}
