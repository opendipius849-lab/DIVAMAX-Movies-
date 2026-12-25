"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Channel, ChannelListResponse, Facet } from "@/lib/types";

type Props = { categories: Facet[]; countries: Facet[] };

const LIMITS = [12, 24, 48];

export function ChannelsBrowser({ categories, countries }: Props) {
  const params = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const [category, setCategory] = useState(params.get("category") ?? "");
  const [country, setCountry] = useState(params.get("country") ?? "");
  const [sort, setSort] = useState("relevance");
  const [onlineOnly, setOnlineOnly] = useState(false);
  const [limit, setLimit] = useState(24);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<ChannelListResponse | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const reqId = useRef(0);

  useEffect(() => {
    setQ(params.get("q") ?? "");
  }, [params]);

  const load = useCallback(async () => {
    const id = ++reqId.current;
    setStatus("loading");
    const qs = new URLSearchParams();
    if (q.trim()) qs.set("q", q.trim());
    if (category) qs.set("category", category);
    if (country) qs.set("country", country);
    if (onlineOnly) qs.set("online", "1");
    if (sort !== "relevance") qs.set("sort", sort);
    qs.set("page", String(page));
    qs.set("limit", String(limit));

    try {
      const res = await fetch(`/api/channels?${qs.toString()}`, { cache: "no-store" });
      if (!res.ok) throw new Error("bad response");
      const json = (await res.json()) as ChannelListResponse;
      if (id !== reqId.current) return;
      setData(json);
      setStatus("ready");
    } catch {
      if (id !== reqId.current) return;
      setStatus("error");
    }
  }, [q, category, country, onlineOnly, sort, page, limit]);

  useEffect(() => {
    const t = setTimeout(() => void load(), q ? 350 : 0);
    return () => clearTimeout(t);
  }, [load, q]);

  const totalPages = useMemo(() => {
    if (!data) return 1;
    return Math.max(1, Math.ceil(data.total / data.limit));
  }, [data]);

  const reset = () => {
    setQ("");
    setCategory("");
    setCountry("");
    setSort("relevance");
    setOnlineOnly(false);
    setPage(1);
  };

  const dirty = Boolean(q.trim() || category || country || onlineOnly || sort !== "relevance");

  return (
    <div>
      <div className="toolbar">
        <input
          type="search"
          value={q}
          onChange={(e) => { setQ(e.target.value); setPage(1); }}
          placeholder="Search channels by name…"
          aria-label="Search channels"
        />
        <div className="field">
          <label htmlFor="ch-limit">Per page</label>
          <select id="ch-limit" value={limit} onChange={(e) => { setLimit(Number(e.target.value)); setPage(1); }}>
            {LIMITS.map((l) => (
              <option key={l} value={l}>{l}</option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="ch-sort">Sort</label>
          <select id="ch-sort" value={sort} onChange={(e) => { setSort(e.target.value); setPage(1); }}>
            <option value="relevance">Relevance</option>
            <option value="name">Name</option>
            <option value="quality">Best quality</option>
            <option value="country">Country</option>
          </select>
        </div>
        <label className="chip" style={{ display: "inline-flex", gap: 8, alignItems: "center", cursor: "pointer" }}>
          <input type="checkbox" checked={onlineOnly} onChange={(e) => { setOnlineOnly(e.target.checked); setPage(1); }} />
          Online only
        </label>
        {dirty ? (
          <button className="chip" onClick={reset}>Reset</button>
        ) : null}
      </div>

      <div style={{ marginBottom: 18 }}>
        <p className="channel-sub" style={{ marginBottom: 10 }}>Categories</p>
        <div className="chip-row">
          <button className={`chip${category === "" ? " active" : ""}`} onClick={() => { setCategory(""); setPage(1); }}>
            All
          </button>
          {categories.slice(0, 18).map((c) => (
            <button
              key={c.id}
              className={`chip${category === c.id ? " active" : ""}`}
              onClick={() => { setCategory(category === c.id ? "" : c.id); setPage(1); }}
            >
              {c.name}<span>{c.count}</span>
            </button>
          ))}
        </div>
      </div>

      <div style={{ marginBottom: 22 }}>
        <p className="channel-sub" style={{ marginBottom: 10 }}>Countries</p>
        <div className="chip-row">
          <button className={`chip${country === "" ? " active" : ""}`} onClick={() => { setCountry(""); setPage(1); }}>
            Everywhere
          </button>
          {countries.slice(0, 16).map((c) => (
            <button
              key={c.id}
              className={`chip${country === c.id ? " active" : ""}`}
              onClick={() => { setCountry(country === c.id ? "" : c.id); setPage(1); }}
            >
              {c.name}<span>{c.count}</span>
            </button>
          ))}
        </div>
      </div>

      {status === "loading" && !data ? (
        <p className="channel-sub">Loading channels…</p>
      ) : status === "error" ? (
        <div className="empty">
          <h3>The channel directory is not responding</h3>
          <p>Upstream may be busy. Try again in a moment.</p>
          <button className="btn btn-primary" onClick={() => void load()}>Retry</button>
        </div>
      ) : data && data.items.length === 0 ? (
        <div className="empty">
          <h3>No channels match those filters</h3>
          <p>Try a different category, country or search term.</p>
          <button className="btn btn-primary" onClick={reset} disabled={!dirty}>Reset filters</button>
        </div>
      ) : data ? (
        <>
          <p className="channel-sub" style={{ marginBottom: 16 }} aria-live="polite">
            {data.total.toLocaleString()} {data.total === 1 ? "channel" : "channels"}
            {category ? ` · ${categories.find((c) => c.id === category)?.name ?? category}` : ""}
            {country ? ` · ${countries.find((c) => c.id === country)?.name ?? country}` : ""}
          </p>
          <div className="grid grid-4">
            {data.items.map((ch) => (
              <ChannelCard key={ch.id} channel={ch} />
            ))}
          </div>

          <div className="pagination">
            <button className="btn btn-sm" disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
              ← Previous
            </button>
            <span>Page {page} of {totalPages.toLocaleString()}</span>
            <button className="btn btn-sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
              Next →
            </button>
          </div>
        </>
      ) : null}
    </div>
  );
}

function ChannelCard({ channel }: { channel: Channel }) {
  return (
    <Link href={`/channels/${encodeURIComponent(channel.id)}`} className="channel-card">
      <div className="channel-logo">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={`/api/channels/${encodeURIComponent(channel.id)}/logo`} alt="" loading="lazy" />
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        {channel.online ? <span className="badge badge-live">LIVE</span> : <span className="badge badge-off">Offline</span>}
        {channel.bestQuality ? <span className="badge badge-off">{channel.bestQuality}</span> : null}
      </div>
      <div>
        <h3 className="channel-name">{channel.name}</h3>
        <p className="channel-sub">
          {channel.flag} {channel.countryName || channel.country} · {channel.categories.slice(0, 2).join(", ") || "General"}
        </p>
      </div>
    </Link>
  );
}
