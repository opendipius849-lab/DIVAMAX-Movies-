import Link from "next/link";

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="wrap footer-grid">
        <div style={{ maxWidth: 420 }}>
          <strong style={{ color: "var(--text)" }}>Streamly</strong>
          <p style={{ margin: "8px 0 0" }}>
            Open cinema and live television, gathered in one place. Films come from the Internet Archive&apos;s public-domain and
            openly licensed collections; channels are indexed from the FreeTV public directory. All streams remain the property of
            their respective rights holders.
          </p>
        </div>
        <div className="footer-links">
          <Link href="/movies">Movies</Link>
          <Link href="/collections">Collections</Link>
          <Link href="/channels">Live TV</Link>
          <Link href="/watchlist">Watchlist</Link>
          <Link href="/api/movies">Movies API</Link>
          <Link href="/api/channels">Channels API</Link>
        </div>
      </div>
    </footer>
  );
}
