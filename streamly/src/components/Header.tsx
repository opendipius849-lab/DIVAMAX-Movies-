"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

const NAV = [
  { href: "/", label: "Home" },
  { href: "/movies", label: "Movies" },
  { href: "/collections", label: "Collections" },
  { href: "/channels", label: "Live TV" },
  { href: "/watchlist", label: "Watchlist" },
];

export function Header() {
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const isChannels = pathname?.startsWith("/channels");

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const query = q.trim();
    setOpen(false);
    if (!query) return;
    router.push(isChannels ? `/channels?q=${encodeURIComponent(query)}` : `/movies?q=${encodeURIComponent(query)}`);
  };

  const active = (href: string) =>
    href === "/" ? pathname === "/" : pathname === href || pathname?.startsWith(`${href}/`) || (href === "/movies" && pathname?.startsWith("/movies"));

  return (
    <header className="site-header">
      <div className="wrap header-inner">
        <Link href="/" className="brand" onClick={() => setOpen(false)}>
          <span className="brand-mark" aria-hidden="true">S</span>
          Streamly
        </Link>

        <nav className="nav" aria-label="Primary">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} className={active(item.href) ? "active" : ""}>
              {item.label}
            </Link>
          ))}
        </nav>

        <form className="header-search" role="search" onSubmit={submit}>
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={isChannels ? "Search live channels…" : "Search films…"}
            aria-label={isChannels ? "Search live channels" : "Search films"}
          />
        </form>

        <button className="menu-btn" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label="Menu">
          {open ? "Close" : "Menu"}
        </button>
      </div>

      <div className={`mobile-nav${open ? " open" : ""}`}>
        {NAV.map((item) => (
          <Link key={item.href} href={item.href} className={active(item.href) ? "active" : ""} onClick={() => setOpen(false)}>
            {item.label}
          </Link>
        ))}
        <form onSubmit={submit} style={{ marginTop: 10 }}>
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={isChannels ? "Search live channels…" : "Search films…"}
            aria-label="Search"
            style={{ width: "100%", padding: "11px 14px", borderRadius: 10, border: "1px solid var(--line)", background: "var(--panel)" }}
          />
        </form>
      </div>
    </header>
  );
}
