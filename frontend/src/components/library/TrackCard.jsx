import { Download, FileJson, FolderPlus, Heart, Pause, Play, Trash2 } from 'lucide-react';
import { useAudioPlayer } from '../../context/AudioPlayerContext';
import { resolveBackendUrl } from '../../utils/constants';
import { exportTrackMetadataJson } from '../../utils/exportMetadata';
import Badge from '../common/Badge';

export default function TrackCard({ track, onToggleFavorite, onOpenCollections, onDelete }) {
  const { currentTrack, isPlaying, playTrack } = useAudioPlayer();
  const active = currentTrack?.id === track.id;

  return (
    <div
      className={`ocean-card-hover flex flex-col gap-3 p-4 sm:p-5 ${
        active
          ? 'border-ocean-500 ring-2 ring-ocean-500/20 dark:border-ocean-400 dark:ring-ocean-400/25'
          : ''
      }`}
    >
      <div className="flex items-start gap-3">
        <button
          type="button"
          onClick={() => playTrack(track)}
          aria-label={active && isPlaying ? `Pause ${track.title}` : `Play ${track.title}`}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-ocean-600 to-sky-400 text-white shadow-ocean transition hover:scale-105 active:scale-95"
        >
          {active && isPlaying ? (
            <Pause className="h-4 w-4 fill-current" />
          ) : (
            <Play className="ml-0.5 h-4 w-4 fill-current" />
          )}
        </button>

        <div className="min-w-0 flex-1">
          <h4 className="truncate text-sm font-semibold text-ink-primary">{track.title}</h4>
          <p className="mt-0.5 text-xs text-ink-secondary">
            {track.metadata?.primary_emotion} • {track.metadata?.bpm} BPM •{' '}
            {track.metadata?.key_signature} • {track.metadata?.duration_sec}s
          </p>
        </div>

        <button
          type="button"
          onClick={() => onToggleFavorite(track)}
          aria-label="Toggle favorite"
          className={`rounded-xl p-1.5 transition ${
            track.is_favorite
              ? 'text-rose-500 dark:text-rose-400'
              : 'text-ink-muted hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/15 dark:hover:text-rose-300'
          }`}
        >
          <Heart className={`h-4 w-4 ${track.is_favorite ? 'fill-current' : ''}`} />
        </button>
      </div>

      <p className="line-clamp-2 text-xs leading-relaxed text-ink-secondary">{track.prompt_used}</p>

      <div className="flex flex-wrap gap-1.5">
        {track.metadata?.track_kind === 'final_soundtrack' && (
          <Badge tone="emerald">Final Soundtrack</Badge>
        )}
        {track.metadata?.project_title && track.metadata?.track_kind === 'final_soundtrack' && (
          <Badge tone="ocean">{track.metadata.project_title}</Badge>
        )}
        {(track.metadata?.genres || []).map((g) => (
          <Badge key={g} tone="ocean">
            {g}
          </Badge>
        ))}
        <Badge tone="cyan">{track.metadata?.provider}</Badge>
      </div>

      <div className="mt-auto flex items-center justify-between gap-2 border-t border-line-subtle pt-3">
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onOpenCollections(track)}
            title="Organize into collections"
            aria-label={`Organize ${track.title} into collections`}
            className="rounded-xl p-1.5 text-ink-muted transition hover:bg-ocean-soft/60 hover:text-ocean-accent"
          >
            <FolderPlus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => exportTrackMetadataJson(track)}
            title="Export track metadata JSON"
            aria-label={`Export metadata for ${track.title}`}
            className="rounded-xl p-1.5 text-ink-muted transition hover:bg-emerald-50 hover:text-emerald-700 dark:hover:bg-emerald-500/15 dark:hover:text-emerald-300"
          >
            <FileJson className="h-4 w-4" />
          </button>
          {track.download_url && (
            <a
              href={resolveBackendUrl(track.download_url)}
              download
              title="Download audio file"
              aria-label={`Download ${track.title}`}
              className="rounded-xl p-1.5 text-ink-muted transition hover:bg-ocean-soft/60 hover:text-ocean-accent"
            >
              <Download className="h-4 w-4" />
            </a>
          )}
        </div>
        <button
          type="button"
          onClick={() => onDelete(track.id)}
          title="Delete track"
          aria-label={`Delete ${track.title}`}
          className="rounded-xl p-1.5 text-ink-muted transition hover:bg-rose-50 hover:text-rose-700 dark:hover:bg-rose-500/15 dark:hover:text-rose-300"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
