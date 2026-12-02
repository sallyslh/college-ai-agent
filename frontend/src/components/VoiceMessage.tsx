import { useEffect, useRef, useState } from "react";

interface VoiceMessageProps {
  url: string;
}

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds)) return "0:00";
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

// A fixed pseudo-waveform (real amplitude analysis is more than this needs)
// -- same bar pattern for every voice bubble, just visually reading as a
// waveform the way WhatsApp's voice notes do.
const BAR_HEIGHTS = [40, 65, 30, 80, 50, 90, 35, 60, 45, 75, 55, 30, 85, 40, 65, 50, 70, 35, 60, 45, 80, 40, 55, 30];

export default function VoiceMessage({ url }: VoiceMessageProps) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [duration, setDuration] = useState(0);
  const [currentTime, setCurrentTime] = useState(0);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    const onLoadedMetadata = () => setDuration(audio.duration || 0);
    const onTimeUpdate = () => setCurrentTime(audio.currentTime);
    const onEnded = () => {
      setIsPlaying(false);
      setCurrentTime(0);
    };
    audio.addEventListener("loadedmetadata", onLoadedMetadata);
    audio.addEventListener("timeupdate", onTimeUpdate);
    audio.addEventListener("ended", onEnded);
    return () => {
      audio.removeEventListener("loadedmetadata", onLoadedMetadata);
      audio.removeEventListener("timeupdate", onTimeUpdate);
      audio.removeEventListener("ended", onEnded);
    };
  }, []);

  const togglePlay = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (isPlaying) {
      audio.pause();
      setIsPlaying(false);
    } else {
      audio.play();
      setIsPlaying(true);
    }
  };

  const progress = duration > 0 ? currentTime / duration : 0;
  const playedBars = Math.round(progress * BAR_HEIGHTS.length);

  return (
    <span className="voice-player">
      {/* eslint-disable-next-line jsx-a11y/media-has-caption -- a voice note, not a captioned media clip */}
      <audio ref={audioRef} src={url} preload="metadata" />
      <button type="button" className="voice-play-button" onClick={togglePlay} aria-label={isPlaying ? "Pause" : "Play"}>
        {isPlaying ? (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <rect x="6" y="5" width="4" height="14" />
            <rect x="14" y="5" width="4" height="14" />
          </svg>
        ) : (
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <path d="M8 5v14l11-7z" />
          </svg>
        )}
      </button>
      <span className="voice-waveform" aria-hidden="true">
        {BAR_HEIGHTS.map((height, i) => (
          <span
            key={i}
            className={`voice-waveform-bar${i < playedBars ? " played" : ""}`}
            style={{ height: `${height}%` }}
          />
        ))}
      </span>
      <span className="voice-duration">{formatTime(isPlaying || currentTime > 0 ? currentTime : duration)}</span>
    </span>
  );
}
