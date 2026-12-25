import Link from "next/link";

export default function NotFound() {
  return (
    <div className="wrap">
      <section className="section" style={{ textAlign: "center", padding: "80px 0" }}>
        <span className="eyebrow">404</span>
        <h1 style={{ fontSize: "clamp(30px, 5vw, 48px)", letterSpacing: "-1.5px", margin: "12px 0 10px" }}>
          This showing has ended
        </h1>
        <p style={{ color: "var(--muted)", maxWidth: 520, margin: "0 auto 24px" }}>
          The film or channel you were looking for isn&apos;t here. It may have been moved, or the link may be wrong.
        </p>
        <div style={{ display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap" }}>
          <Link href="/" className="btn btn-primary">Go home</Link>
          <Link href="/movies" className="btn">Browse films</Link>
          <Link href="/channels" className="btn">Live TV</Link>
        </div>
      </section>
    </div>
  );
}
