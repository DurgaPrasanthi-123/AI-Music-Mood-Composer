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
      className={`studio-card flex flex-col gap-3 p-4 transition ${
        active ? 'border-indigo-400/70 ring-1 ring-indigo-400/30' : 'hover:border-studio-600'
      }`}
    >
      <div className="flex items-start gap-3">
        <button
          type="button"
          onClick={() => playTrack(track)}
          aria-label={active && isPlaying ? `Pause ${track.title}` : `Play ${track.title}`}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-500 text-white shadow-lg shadow-indigo-500/20 transition hover:scale-105"
        >
          {active && isPlaying ? <Pause className="h-4 w-4" /> : <Play className="ml-0.5 h-4 w-4" />}
        </button>

        <div className="min-w-0 flex-1">
          <h4 className="truncate text-sm font-semibold text-white">{track.title}</h4>
          <p className="mt-0.5 text-xs text-slate-400">
            {track.metadata?.primary_emotion} • {track.metadata?.bpm} BPM •{' '}
            {track.metadata?.key_signature} • {track.metadata?.duration_sec}s
          </p>
        </div>

        <button
          type="button"
          onClick={() => onToggleFavorite(track)}
          aria-label="Toggle favorite"
          className={`rounded-lg p-1.5 transition ${
            track.is_favorite ? 'text-rose-400' : 'text-slate-500 hover:text-rose-300'
          }`}
        >
          <Heart className={`h-4 w-4 ${track.is_favorite ? 'fill-current' : ''}`} />
        </button>
      </div>

      <p className="line-clamp-2 text-xs leading-relaxed text-slate-400">{track.prompt_used}</p>

      <div className="flex flex-wrap gap-1.5">
        {track.metadata?.track_kind === 'final_soundtrack' && (
          <Badge tone="emerald">Final Soundtrack</Badge>
        )}
        {track.metadata?.project_title && track.metadata?.track_kind === 'final_soundtrack' && (
          <Badge tone="indigo">{track.metadata.project_title}</Badge>
        )}
        {(track.metadata?.genres || []).map((g) => (
          <Badge key={g} tone="violet">
            {g}
          </Badge>
        ))}
        <Badge tone="cyan">{track.metadata?.provider}</Badge>
      </div>

      <div className="mt-auto flex items-center justify-between gap-2 border-t border-studio-700/60 pt-3">
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onOpenCollections(track)}
            title="Organize into collections"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-studio-800 hover:text-indigo-300"
          >
            <FolderPlus className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => exportTrackMetadataJson(track)}
            title="Export track metadata JSON"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-studio-800 hover:text-emerald-300"
          >
            <FileJson className="h-4 w-4" />
          </button>
          {track.download_url && (
            <a
              href={resolveBackendUrl(track.download_url)}
              download
              title="Download audio file"
              className="rounded-lg p-1.5 text-slate-400 transition hover:bg-studio-800 hover:text-cyan-300"
            >
              <Download className="h-4 w-4" />
            </a>
          )}
        </div>
        <button
          type="button"
          onClick={() => onDelete(track.id)}
          title="Delete track"
          className="rounded-lg p-1.5 text-slate-500 transition hover:bg-rose-500/15 hover:text-rose-300"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
