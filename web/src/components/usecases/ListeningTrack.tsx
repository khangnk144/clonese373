import { useLayoutEffect, useRef, useState } from "react";
import { Play, Pause } from "lucide-react";

export function audioKey(session: string, group: string) {
  return "mock-audio-" + session + group;
}

function timestamp(seconds: number) {
  const whole = Math.floor(seconds);
  return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
}

export function ListeningTrack({
  src,
  storageKey,
  saved,
  part,
}: {
  src: string;
  storageKey: string;
  saved: number;
  part: number;
}) {
  const element = useRef<HTMLAudioElement>(null);
  const furthest = useRef(
    Math.max(saved, Number(localStorage.getItem(storageKey)) || 0),
  );
  const [position, display] = useState(furthest.current);
  const [duration, setDuration] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState("");
  const finished = duration > 0 && position >= duration;
  function record(t: number) {
    if (!Number.isFinite(t) || t < furthest.current) return;
    furthest.current = t;
    localStorage.setItem(storageKey, String(t));
    display(t);
  }
  useLayoutEffect(() => {
    const track = element.current;
    return () => {
      if (track && track.currentTime > furthest.current) {
        localStorage.setItem(storageKey, String(track.currentTime));
      }
    };
  }, [storageKey]);

  async function toggle() {
    const a = element.current;
    if (!a || finished) return;
    if (!a.paused) {
      a.pause();
      record(a.currentTime);
      return;
    }
    try {
      await a.play();
      setError("");
    } catch {
      setError("Không phát được audio. Kiểm tra kết nối rồi thử lại.");
    }
  }
  return (
    <div className="mock-player">
      <audio
        ref={element}
        src={src}
        preload="metadata"
        onLoadedMetadata={(e) => {
          const a = e.currentTarget;
          setDuration(a.duration);
          a.currentTime = Math.min(a.duration, furthest.current);
        }}
        onSeeking={(e) => {
          const a = e.currentTarget;
          if (a.currentTime < furthest.current - 0.03)
            a.currentTime = Math.min(furthest.current, a.duration);
        }}
        onTimeUpdate={(e) => {
          const a = e.currentTarget;
          if (!a.seeking) record(a.currentTime);
        }}
        onPlay={() => setPlaying(true)}
        onPause={(e) => {
          setPlaying(false);
          record(e.currentTarget.currentTime);
        }}
        onEnded={(e) => {
          record(e.currentTarget.duration);
          setPlaying(false);
        }}
        onError={() => setError("Không tải được audio của phần này.")}
      />
      <button
        type="button"
        aria-label={(playing ? "Dừng nghe" : "Phát audio") + " phần " + part}
        disabled={finished || !duration}
        onClick={toggle}
      >
        {playing ? <Pause size={18} /> : <Play size={18} />}
      </button>
      <div>
        <strong>{finished ? "Đã nghe hết" : "Audio phần " + part}</strong>
        <progress
          aria-label="Tiến độ nghe"
          max={duration || 1}
          value={Math.min(position, duration)}
        />
      </div>
      <span>
        {timestamp(position)} / {timestamp(duration)}
      </span>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
