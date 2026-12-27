import { useMemo, useRef, useState } from 'react';
import { formatDuration } from '../../utils/formatDuration';

const BAR_COUNT = 56;

function hashString(input) {
  let hash = 2166136261;
  for (let i = 0; i < input.length; i += 1) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function generateWaveformBars(seedKey, count = BAR_COUNT) {
  const rand = mulberry32(hashString(seedKey || 'moodscore-default'));
  const raw = [];

  for (let i = 0; i < count; i += 1) {
    const pos = i / (count - 1);
    // Natural musical phrase envelope: gentle intro, expressive middle, soft outro
    const intro = Math.min(1, pos / 0.12);
    const outro = Math.min(1, (1 - pos) / 0.14);
    const envelope = 0.42 + 0.58 * Math.min(intro, outro);
    const phraseWave = 0.72 + 0.28 * Math.sin(pos * Math.PI * (3 + (rand() * 1.4)));
    const peak = 0.35 + rand() * 0.65;
    raw.push(peak * envelope * phraseWave);
  }

  // Smooth slightly with neighbors so bars look organic
  const smoothed = raw.map((val, i) => {
    const prev = raw[Math.max(0, i - 1)];
    const next = raw[Math.min(count - 1, i + 1)];
    return prev * 0.2 + val * 0.6 + next * 0.2;
  });

  const max = Math.max(...smoothed, 0.001);
  return smoothed.map((val) => {
    const normalized = val / max;
    return Math.round(22 + normalized * 74); // 22% to 96% bar height
  });
}

export default function WaveformScrubber({
  trackKey = '',
  bpm = null,
  currentTime = 0,
  duration = 0,
  isPlaying = false,
  onSeek,
}) {
  const containerRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [hoverRatio, setHoverRatio] = useState(null);
  const [dragRatio, setDragRatio] = useState(null);

  const safeDuration = duration > 0 && Number.isFinite(duration) ? duration : 0;
  const playbackRatio = safeDuration > 0 ? Math.max(0, Math.min(1, currentTime / safeDuration)) : 0;
  const activeRatio = isDragging && dragRatio !== null ? dragRatio : playbackRatio;

  const bars = useMemo(
    () => generateWaveformBars(`${trackKey}|${bpm ?? 100}`, BAR_COUNT),
    [trackKey, bpm]
  );

  const getRatioFromClientX = (clientX) => {
    const el = containerRef.current;
    if (!el) return 0;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0) return 0;
    return Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
  };

  const commitSeek = (ratio) => {
    if (!onSeek || safeDuration <= 0) return;
    onSeek(ratio * safeDuration);
  };

  const handlePointerDown = (e) => {
    if (safeDuration <= 0) return;
    e.preventDefault();
    const ratio = getRatioFromClientX(e.clientX);
    setIsDragging(true);
    setDragRatio(ratio);
    setHoverRatio(ratio);
    e.currentTarget.setPointerCapture?.(e.pointerId);
    commitSeek(ratio);
  };

  const handlePointerMove = (e) => {
    const ratio = getRatioFromClientX(e.clientX);
    setHoverRatio(ratio);
    if (isDragging && safeDuration > 0) {
      setDragRatio(ratio);
      commitSeek(ratio);
    }
  };

  const handlePointerEnd = (e) => {
    if (!isDragging) return;
    const ratio = getRatioFromClientX(e.clientX);
    setIsDragging(false);
    setDragRatio(null);
    commitSeek(ratio);
    if (e.currentTarget.hasPointerCapture?.(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
  };

  const handlePointerLeave = () => {
    if (!isDragging) {
      setHoverRatio(null);
    }
  };

  const handleKeyDown = (e) => {
    if (safeDuration <= 0 || !onSeek) return;
    const step = 5;
    if (e.key === 'ArrowLeft') {
      e.preventDefault();
      onSeek(Math.max(0, currentTime - step));
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      onSeek(Math.min(safeDuration, currentTime + step));
    } else if (e.key === 'Home') {
      e.preventDefault();
      onSeek(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      onSeek(safeDuration);
    }
  };

  const previewRatio = isDragging ? dragRatio : hoverRatio;
  const clampedTooltipLeft =
    previewRatio !== null ? Math.max(6, Math.min(94, previewRatio * 100)) : 50;

  return (
    <div
      ref={containerRef}
      role="slider"
      tabIndex={0}
      aria-label="Seek track position"
      aria-valuemin={0}
      aria-valuemax={Math.round(safeDuration)}
      aria-valuenow={Math.round(Math.min(currentTime, safeDuration))}
      aria-valuetext={`${formatDuration(currentTime)} of ${formatDuration(safeDuration)}`}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerEnd}
      onPointerCancel={handlePointerEnd}
      onPointerLeave={handlePointerLeave}
      onKeyDown={handleKeyDown}
      className="group relative flex h-11 w-full cursor-pointer touch-none select-none items-center gap-[2px] rounded-xl px-1 py-1.5 outline-none transition focus-visible:ring-2 focus-visible:ring-ocean-500/50 sm:gap-[3px]"
    >
      {/* Hover / scrub timestamp pill */}
      {previewRatio !== null && safeDuration > 0 && (
        <span
          className="pointer-events-none absolute -top-6 z-10 -translate-x-1/2 rounded-md border border-line-subtle bg-surface-elevated px-1.5 py-0.5 text-[10px] font-semibold tabular-nums text-ocean-accent shadow-sm"
          style={{ left: `${clampedTooltipLeft}%` }}
        >
          {formatDuration(previewRatio * safeDuration)}
        </span>
      )}

      {bars.map((heightPct, index) => {
        const barCenterRatio = (index + 0.5) / bars.length;
        const isPlayed = barCenterRatio <= activeRatio;
        const isHoveredAhead =
          !isPlayed &&
          previewRatio !== null &&
          barCenterRatio <= previewRatio &&
          barCenterRatio > activeRatio;
        const isNearPlayhead = Math.abs(barCenterRatio - activeRatio) < 0.085;
        const shouldAnimate = isPlaying && !isDragging && (isPlayed || isNearPlayhead);

        let barTone = 'bg-ocean-200/85 dark:bg-navy-700/85';
        if (isPlayed) {
          barTone =
            'bg-gradient-to-t from-ocean-600 via-ocean-500 to-sky-400 dark:from-ocean-500 dark:via-ocean-400 dark:to-sky-300';
        } else if (isHoveredAhead) {
          barTone = 'bg-ocean-300 dark:bg-ocean-700/80';
        }

        return (
          <span
            key={index}
            className={`relative flex-1 origin-center rounded-full transition-colors duration-150 ${barTone} ${
              index % 2 === 1 ? 'hidden sm:block' : ''
            } ${shouldAnimate ? 'waveform-bar-playing' : ''}`}
            style={{
              height: `${heightPct}%`,
              animationDelay: shouldAnimate ? `${(index % 10) * 90}ms` : undefined,
              opacity: isPlayed || isHoveredAhead ? 1 : 0.85,
            }}
          />
        );
      })}

      {/* Active playhead line */}
      <span
        aria-hidden="true"
        className={`pointer-events-none absolute inset-y-1 w-[2px] -translate-x-1/2 rounded-full bg-ocean-700 shadow-ocean transition-opacity dark:bg-sky-300 ${
          safeDuration > 0 ? 'opacity-90' : 'opacity-0'
        }`}
        style={{ left: `${activeRatio * 100}%` }}
      />
    </div>
  );
}
