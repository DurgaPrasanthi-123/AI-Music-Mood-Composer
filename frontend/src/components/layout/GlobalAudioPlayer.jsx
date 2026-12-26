import { Download, Pause, Play, Repeat, Volume2, VolumeX, X } from 'lucide-react';
import { useAudioPlayer } from '../../context/AudioPlayerContext';
import { resolveBackendUrl } from '../../utils/constants';
import { formatDuration } from '../../utils/formatDuration';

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

  const progressMax = duration > 0 ? duration : 1;

  return (
    <div className="fixed inset-x-0 bottom-0 z-40 border-t border-studio-700/80 bg-studio-950/95 px-4 py-3 backdrop-blur-xl shadow-2xl shadow-black/60">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4">
        {/* Track Info */}
        <div className="min-w-0 flex-1 sm:max-w-xs">
          <p className="truncate text-sm font-semibold text-white">{currentTrack.title}</p>
          <p className="truncate text-xs text-slate-400">
            {currentTrack.metadata?.primary_emotion} • {currentTrack.metadata?.bpm} BPM •{' '}
            {currentTrack.metadata?.key_signature}
          </p>
        </div>

        {/* Transport & Scrub Bar */}
        <div className="flex w-full flex-1 flex-col items-center gap-1.5 sm:w-auto sm:max-w-xl">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleLoop}
              title="Loop track"
              aria-label="Toggle loop"
              className={`rounded-lg p-1.5 transition ${
                isLooping ? 'bg-indigo-500/20 text-indigo-300' : 'text-slate-400 hover:text-white'
              }`}
            >
              <Repeat className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={togglePlay}
              aria-label={isPlaying ? 'Pause' : 'Play'}
              className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-r from-indigo-500 to-violet-500 text-white shadow-lg shadow-indigo-500/30 transition hover:scale-105"
            >
              {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="ml-0.5 h-4 w-4" />}
            </button>
          </div>
          <div className="flex w-full items-center gap-2.5 text-[11px] tabular-nums text-slate-400">
            <span>{formatDuration(currentTime)}</span>
            <input
              type="range"
              min={0}
              max={progressMax}
              step={0.1}
              value={Math.min(currentTime, progressMax)}
              onChange={(e) => seek(Number(e.target.value))}
              aria-label="Seek track position"
              className="h-1.5 flex-1 cursor-pointer appearance-none rounded-full bg-studio-700 accent-indigo-500"
            />
            <span>{formatDuration(duration)}</span>
          </div>
        </div>

        {/* Volume, Download & Close */}
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={toggleMute}
            aria-label={isMuted ? 'Unmute' : 'Mute'}
            className="text-slate-300 hover:text-white"
          >
            {isMuted || volume === 0 ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
          </button>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={isMuted ? 0 : volume}
            onChange={(e) => setVolume(Number(e.target.value))}
            aria-label="Volume"
            className="hidden h-1.5 w-20 cursor-pointer appearance-none rounded-full bg-studio-700 accent-cyan-400 sm:block"
          />
          {currentTrack.download_url && (
            <a
              href={resolveBackendUrl(currentTrack.download_url)}
              download
              title="Download audio"
              className="rounded-lg border border-studio-700 bg-studio-800 p-2 text-slate-200 transition hover:border-cyan-400/40 hover:text-cyan-200"
            >
              <Download className="h-4 w-4" />
            </a>
          )}
          <button
            type="button"
            onClick={closePlayer}
            aria-label="Close audio player"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-studio-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
