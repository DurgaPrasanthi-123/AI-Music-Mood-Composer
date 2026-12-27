import { AudioWaveform, Download, Pause, Play, Repeat, Volume2, VolumeX, X } from 'lucide-react';
import { useAudioPlayer } from '../../context/AudioPlayerContext';
import { resolveBackendUrl } from '../../utils/constants';
import { formatDuration } from '../../utils/formatDuration';
import WaveformScrubber from '../common/WaveformScrubber';

export default function GlobalAudioPlayer() {
  const {
    currentTrack,
    isPlaying,
    currentTime,
    duration,
    volume,
    isMuted,
    isLooping,
    togglePlay,
    seek,
    setVolume,
    toggleMute,
    toggleLoop,
    closePlayer,
  } = useAudioPlayer();

  if (!currentTrack) return null;

  const metaParts = [
    currentTrack.metadata?.primary_emotion,
    currentTrack.metadata?.bpm ? `${currentTrack.metadata.bpm} BPM` : null,
    currentTrack.metadata?.key_signature,
  ].filter(Boolean);

  return (
    <div
      role="region"
      aria-label="Audio player"
      className="pointer-events-none fixed inset-x-0 bottom-0 z-40 px-3 pb-3 sm:px-5 sm:pb-4"
    >
      <div className="pointer-events-auto mx-auto max-w-6xl rounded-2xl border border-line-subtle bg-surface-player/92 px-3.5 py-3 shadow-player backdrop-blur-xl transition-colors duration-200 dark:border-ocean-400/20 dark:bg-surface-player/92 dark:shadow-player-dark sm:px-5 sm:py-3.5">
        <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center lg:gap-5">
          {/* Track Info + Mobile Actions */}
          <div className="flex min-w-0 items-center justify-between gap-3 lg:w-64 lg:shrink-0">
            <div className="flex min-w-0 items-center gap-3">
              <span
                className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-ocean-600 to-sky-400 text-white shadow-ocean transition-transform duration-300 ${
                  isPlaying ? 'scale-105' : ''
                }`}
              >
                <AudioWaveform className={`h-5 w-5 ${isPlaying ? 'animate-pulse' : ''}`} />
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-ink-primary">
                  {currentTrack.title}
                </p>
                {metaParts.length > 0 && (
                  <p className="truncate text-xs text-ink-secondary">{metaParts.join(' • ')}</p>
                )}
              </div>
            </div>

            {/* Mobile & Tablet Volume/Mute, Download & Close */}
            <div className="flex shrink-0 items-center gap-1.5 lg:hidden">
              <button
                type="button"
                onClick={toggleMute}
                aria-label={isMuted ? 'Unmute' : 'Mute'}
                className="rounded-xl p-2 text-ink-secondary transition hover:bg-ocean-soft/60 hover:text-ink-primary"
              >
                {isMuted || volume === 0 ? (
                  <VolumeX className="h-4 w-4" />
                ) : (
                  <Volume2 className="h-4 w-4" />
                )}
              </button>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={isMuted ? 0 : volume}
                onChange={(e) => setVolume(Number(e.target.value))}
                aria-label="Volume"
                className="ocean-slider hidden h-1.5 w-20 sm:block"
              />
              {currentTrack.download_url && (
                <a
                  href={resolveBackendUrl(currentTrack.download_url)}
                  download
                  title="Download audio"
                  aria-label="Download audio"
                  className="rounded-xl border border-line-subtle bg-surface-card-alt p-2 text-ink-secondary transition hover:border-ocean-400/60 hover:text-ocean-accent"
                >
                  <Download className="h-4 w-4" />
                </a>
              )}
              <button
                type="button"
                onClick={closePlayer}
                aria-label="Close audio player"
                className="rounded-xl p-2 text-ink-muted transition hover:bg-ocean-soft/60 hover:text-ink-primary"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Transport + Interactive Waveform */}
          <div className="flex min-w-0 flex-1 items-center gap-2.5 sm:gap-3.5">
            <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
              <button
                type="button"
                onClick={toggleLoop}
                title="Loop track"
                aria-label="Toggle loop"
                aria-pressed={isLooping}
                className={`rounded-xl border p-2 transition-all duration-200 ${
                  isLooping
                    ? 'border-ocean-400/60 bg-ocean-soft text-ocean-accent dark:bg-ocean-500/20 dark:text-ocean-200'
                    : 'border-transparent text-ink-muted hover:bg-ocean-soft/60 hover:text-ink-primary'
                }`}
              >
                <Repeat className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={togglePlay}
                aria-label={isPlaying ? 'Pause' : 'Play'}
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-ocean-600 to-ocean-500 text-white shadow-ocean transition-all duration-200 hover:scale-105 hover:from-ocean-500 hover:to-sky-400 active:scale-95 dark:from-ocean-500 dark:to-sky-500"
              >
                {isPlaying ? (
                  <Pause className="h-4 w-4 fill-current" />
                ) : (
                  <Play className="ml-0.5 h-4 w-4 fill-current" />
                )}
              </button>
            </div>

            <div className="flex min-w-0 flex-1 items-center gap-1.5 sm:gap-3">
              <span className="w-8 shrink-0 text-right text-[11px] font-medium tabular-nums text-ink-secondary sm:w-9">
                {formatDuration(currentTime)}
              </span>
              <WaveformScrubber
                trackKey={String(currentTrack.id || currentTrack.title || '')}
                bpm={currentTrack.metadata?.bpm}
                currentTime={currentTime}
                duration={duration}
                isPlaying={isPlaying}
                onSeek={seek}
              />
              <span className="w-8 shrink-0 text-[11px] font-medium tabular-nums text-ink-muted sm:w-9">
                {formatDuration(duration)}
              </span>
            </div>
          </div>

          {/* Desktop Volume, Download & Close */}
          <div className="hidden shrink-0 items-center gap-2.5 lg:flex">
            <button
              type="button"
              onClick={toggleMute}
              aria-label={isMuted ? 'Unmute' : 'Mute'}
              className="rounded-xl p-2 text-ink-secondary transition hover:bg-ocean-soft/60 hover:text-ink-primary"
            >
              {isMuted || volume === 0 ? (
                <VolumeX className="h-4 w-4" />
              ) : (
                <Volume2 className="h-4 w-4" />
              )}
            </button>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={isMuted ? 0 : volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              aria-label="Volume"
              className="ocean-slider h-1.5 w-20"
            />
            {currentTrack.download_url && (
              <a
                href={resolveBackendUrl(currentTrack.download_url)}
                download
                title="Download audio"
                aria-label="Download audio"
                className="rounded-xl border border-line-subtle bg-surface-card-alt p-2 text-ink-secondary transition hover:border-ocean-400/60 hover:text-ocean-accent"
              >
                <Download className="h-4 w-4" />
              </a>
            )}
            <button
              type="button"
              onClick={closePlayer}
              aria-label="Close audio player"
              className="rounded-xl p-2 text-ink-muted transition hover:bg-ocean-soft/60 hover:text-ink-primary"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
