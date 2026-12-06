import React, { useEffect, useRef, useState } from 'react';
import { Loader2, Pause, Play, RotateCw } from 'lucide-react';
import { fmtClock } from './placementLabels';

const MAX_RETRIES = 2;

interface Props {
  src: string;
  title?: string | null;
}

/** Custom player over a native <audio>. Remount (key = stimulus id) to switch clips; unmount stops playback. */
export const PlacementAudioPlayer: React.FC<Props> = ({ src, title }) => {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [ready, setReady] = useState(false);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [failed, setFailed] = useState(false);
  const [retries, setRetries] = useState(0);
  const [blocked, setBlocked] = useState(false);

  // The src is owned by this effect, not by JSX: React never re-applies an unchanged src prop, so after a
  // cleanup (StrictMode's dev remount, or a src change) the clip would stay unloaded. Cleanup releases it.
  useEffect(() => {
    const el = audioRef.current;
    if (!el) return;
    el.src = src;
    el.load();
    return () => {
      el.pause();
      el.removeAttribute('src');
      el.load();
    };
  }, [src]);

  const toggle = () => {
    const el = audioRef.current;
    if (!el || failed) return;
    if (!el.paused) return el.pause();
    setBlocked(false);
    el.play().catch((e: unknown) => {
      const name = e instanceof DOMException ? e.name : '';
      // AbortError: the play request was interrupted by pause()/load(), the clip itself is fine.
      if (name === 'AbortError') return;
      // NotAllowedError: the browser blocked playback; pressing play again usually works.
      if (name === 'NotAllowedError') return setBlocked(true);
      setFailed(true);
    });
  };

  const retry = () => {
    const el = audioRef.current;
    if (!el) return;
    setFailed(false);
    setReady(false);
    setRetries((n) => n + 1);
    el.load();
  };

  const seek = (t: number) => {
    const el = audioRef.current;
    if (!el) return;
    el.currentTime = t;
    setCurrent(t);
  };

  return (
    <div className="uc01-audio" role="group" aria-label={title ? `Audio: ${title}` : 'Audio'}>
      <audio
        ref={audioRef}
        preload="metadata"
        onLoadedMetadata={(e) => {
          setDuration(e.currentTarget.duration || 0);
          setReady(true);
        }}
        onTimeUpdate={(e) => setCurrent(e.currentTarget.currentTime)}
        onPlay={() => {
          setPlaying(true);
          setBlocked(false);
        }}
        onPause={() => setPlaying(false)}
        onEnded={() => setPlaying(false)}
        onError={() => {
          setFailed(true);
          setPlaying(false);
        }}
      />
      <button
        type="button"
        className="uc01-audio-btn"
        onClick={toggle}
        disabled={!ready || failed}
        aria-label={playing ? 'Tạm dừng audio' : 'Phát audio'}
      >
        {!ready && !failed ? <Loader2 size={20} className="uc01-spin animate-spin" /> : playing ? <Pause size={20} /> : <Play size={20} />}
      </button>
      <input
        type="range"
        className="uc01-audio-seek"
        min={0}
        max={duration || 0}
        step={0.1}
        value={Math.min(current, duration || 0)}
        disabled={!ready || failed}
        style={{ ['--uc01-p' as string]: `${duration ? Math.min(100, (current / duration) * 100) : 0}%` }}
        onChange={(e) => seek(Number(e.target.value))}
        aria-label="Tua audio"
        aria-valuetext={`${fmtClock(current)} trên ${fmtClock(duration)}`}
      />
      <span className="uc01-audio-time">
        {fmtClock(current)}/{fmtClock(duration)}
      </span>
      {blocked && !failed && (
        <p className="uc01-audio-hint" role="status">
          Trình duyệt chưa cho phát audio. Hãy bấm play lại.
        </p>
      )}
      {failed && (
        <div className="uc01-audio-error" role="alert">
          Không tải được audio.
          {retries < MAX_RETRIES ? (
            <button type="button" className="uc01-link" onClick={retry}>
              <RotateCw size={14} aria-hidden="true" /> Thử lại
            </button>
          ) : (
            <span> Bạn có thể bỏ qua câu này.</span>
          )}
        </div>
      )}
    </div>
  );
};
