"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { ChannelStream } from "@/lib/types";

type Props = { streams: ChannelStream[]; channelName: string };

const H264_OK = () => {
  const v = document.createElement("video");
  return v.canPlayType('video/mp4; codecs="avc1.42E01E"') !== "" || v.canPlayType("video/mp4") !== "";
};

export function LivePlayer({ streams, channelName }: Props) {
  const usable = streams.filter((s) => s.url);
  const [index, setIndex] = useState(0);
  const [status, setStatus] = useState<"idle" | "loading" | "playing" | "error">("idle");
  const [message, setMessage] = useState("");
  const videoRef = useRef<HTMLVideoElement>(null);
  const retryRef = useRef<(() => void) | null>(null);

  const current = usable[index];

  const attach = useCallback(async () => {
    const video = videoRef.current;
    if (!video || !current) return;
    setStatus("loading");
    setMessage("");

    if (!H264_OK()) {
      setStatus("error");
      setMessage("This browser cannot decode H.264 video. Try Chrome, Edge, Safari or Firefox — or open the stream source.");
      return;
    }

    const HlsMod = await import("hls.js").catch(() => null);
    const Hls = HlsMod?.default;

    if (Hls?.isSupported() && Hls.isSupported() && !video.canPlayType("application/vnd.apple.mpegurl")) {
      const hls = new Hls({ enableWorker: true, lowLatencyMode: false, backBufferLength: 90 });
      hls.loadSource(current.url);
      hls.attachMedia(video);
      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        void video.play().catch(() => {
          video.muted = true;
          void video.play().catch(() => setStatus("idle"));
        });
      });
      hls.on(Hls.Events.ERROR, (_e, data) => {
        if (data.fatal) {
          setStatus("error");
          setMessage(
            data.type === Hls.ErrorTypes.NETWORK_ERROR
              ? "The channel did not respond. It may be offline or geo-blocked right now."
              : "This channel's feed could not be decoded.",
          );
        }
      });
      retryRef.current = () => {
        hls.stopLoad();
        hls.startLoad();
      };
      return () => hls.destroy();
    }

    // Safari / native HLS
    video.src = current.url;
    retryRef.current = () => {
      video.load();
      void video.play().catch(() => undefined);
    };
    void video.play().catch(() => setStatus("idle"));
    return undefined;
  }, [current]);

  useEffect(() => {
    let cleanup: (() => void) | undefined;
    void attach().then((fn) => {
      cleanup = fn;
    });
    return () => cleanup?.();
  }, [attach]);

  if (!usable.length) {
    return (
      <div className="player-shell">
        <div className="fallback">
          <div>
            <h3>No stream is listed for {channelName}</h3>
            <p>This channel exists in the directory but publishes no playable feed right now.</p>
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
          controls
          playsInline
          muted
          onPlaying={() => setStatus("playing")}
          onWaiting={() => setStatus("loading")}
          onError={() => {
            setStatus("error");
            setMessage("The stream stopped responding.");
          }}
          aria-label={`${channelName} — live stream`}
        />

        {status !== "playing" ? (
          <div
            style={{
              position: "absolute", inset: 0, display: "grid", placeItems: "center", padding: 24,
              background: "linear-gradient(0deg, rgba(7,8,11,.86), rgba(7,8,11,.55))",
              textAlign: "center",
            }}
          >
            <div>
              {status === "error" ? (
                <>
                  <h3 style={{ margin: "0 0 8px" }}>Stream unavailable</h3>
                  <p style={{ color: "var(--muted)", maxWidth: 440, margin: "0 auto 16px", fontSize: 14 }}>{message}</p>
                  <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
                    <button className="btn btn-primary btn-sm" onClick={() => { setStatus("idle"); void attach(); }}>
                      Retry
                    </button>
                    <a className="btn btn-sm" href={current.url} target="_blank" rel="noreferrer noopener">
                      Open stream source
                    </a>
                  </div>
                </>
              ) : (
                <>
                  <span className="badge badge-live" style={{ marginBottom: 10 }}>LIVE</span>
                  <h3 style={{ margin: "6px 0 8px" }}>{channelName}</h3>
                  <p style={{ color: "var(--muted)", fontSize: 14, margin: "0 auto 16px", maxWidth: 420 }}>
                    {status === "loading" ? "Tuning in…" : "Ready to play."}
                  </p>
                  {status === "idle" ? (
                    <button className="btn btn-primary" onClick={() => void attach()}>
                      ▶ Play channel
                    </button>
                  ) : null}
                </>
              )}
            </div>
          </div>
        ) : null}
      </div>

      <div className="player-controls">
        {usable.length > 1 ? (
          <div className="field">
            <label htmlFor="feed">Feed</label>
            <select
              id="feed"
              value={index}
              onChange={(e) => { setIndex(Number(e.target.value)); setStatus("idle"); }}
            >
              {usable.map((s, i) => (
                <option key={`${s.url}-${i}`} value={i}>
                  {s.feed || `Feed ${i + 1}`} · {s.quality || "auto"} {s.online ? "· online" : "· offline"}
                </option>
              ))}
            </select>
          </div>
        ) : null}

        <button className="btn btn-sm" onClick={() => { void navigator.clipboard?.writeText(current.url); }}>
          Copy stream URL
        </button>
        <a className="btn btn-sm" href={current.url} target="_blank" rel="noreferrer noopener">
          Open stream source
        </a>
        <span className="player-note">
          {current.quality || "auto"} · {current.feed || "feed"} · served through hls.js
        </span>
      </div>
    </div>
  );
}
