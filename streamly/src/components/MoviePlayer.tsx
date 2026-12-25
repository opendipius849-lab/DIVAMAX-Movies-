"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Props = { src: string; title: string; poster?: string; autoplay?: boolean };

export function MoviePlayer({ src, title, poster, autoplay = false }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [failed, setFailed] = useState(false);
  const [started, setStarted] = useState(false);

  useEffect(() => {
    setFailed(false);
    setStarted(false);
  }, [src]);

  const start = useCallback(() => {
    const v = videoRef.current;
    if (!v) return;
    setStarted(true);
    if (autoplay) {
      v.muted = true;
      void v.play().catch(() => {
        /* autoplay may be blocked; user can press play */
      });
    }
  }, [autoplay]);

  useEffect(() => {
    if (autoplay) start();
  }, [autoplay, start]);

  if (failed) {
    return (
      <div className="player-shell" style={{ aspectRatio: "16 / 9" }}>
        <div className="fallback">
          <div>
            <h3>This browser can&apos;t decode the film</h3>
            <p>
              Streamly plays MP4 (H.264/AAC). Your browser reported that it can&apos;t decode that format, or the connection
              dropped. Try Chrome, Edge, Safari or Firefox — or open the source file directly.
            </p>
            <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
              <a className="btn btn-primary" href={src} target="_blank" rel="noreferrer noopener">
                Open film in a new tab
              </a>
              <button className="btn" onClick={() => { setFailed(false); setStarted(false); }}>
                Try again
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="player-shell">
        <video
          ref={videoRef}
          src={src}
          poster={poster}
          controls
          playsInline
          preload="metadata"
          onPlay={() => setStarted(true)}
          onError={() => setFailed(true)}
          aria-label={`${title} — video player`}
        />
        {!started ? (
          <button
            type="button"
            onClick={start}
            aria-label={`Play ${title}`}
            style={{
              position: "absolute", inset: 0, display: "grid", placeItems: "center",
              background: "linear-gradient(0deg, rgba(7,8,11,.72), rgba(7,8,11,.30))",
              border: 0, cursor: "pointer", color: "var(--text)",
            }}
          >
            <span
              style={{
                width: 78, height: 78, borderRadius: "50%", display: "grid", placeItems: "center",
                background: "var(--accent)", color: "#17120a", fontSize: 28, fontWeight: 900,
                boxShadow: "0 12px 40px rgba(240,180,41,.35)",
              }}
            >
              ▶
            </span>
          </button>
        ) : null}
      </div>

      <div className="player-controls">
        <button className="btn btn-sm" onClick={() => { const v = videoRef.current; if (v) { v.currentTime = Math.max(0, v.currentTime - 10); } }}>
          ↺ 10s
        </button>
        <button className="btn btn-sm" onClick={() => { const v = videoRef.current; if (v) { v.currentTime += 10; } }}>
          10s ↻
        </button>
        <button
          className="btn btn-sm"
          onClick={() => {
            const v = videoRef.current;
            if (!v) return;
            if (document.fullscreenElement) void document.exitFullscreen();
            else void v.requestFullscreen?.();
          }}
        >
          ⛶ Fullscreen
        </button>
        <span className="player-note">
          Streamed straight from the Internet Archive. If playback stalls, press play again or open the film in a new tab.
        </span>
      </div>
    </div>
  );
}
