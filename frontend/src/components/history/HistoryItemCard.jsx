import { ExternalLink, Trash2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import Badge from '../common/Badge';

const EVENT_LABELS = {
  analyze: { label: 'Mood Analysis', tone: 'indigo' },
  concept_regenerate: { label: 'Regenerated', tone: 'violet' },
  prompt_refine: { label: 'Refined Prompt', tone: 'cyan' },
  audio_generated: { label: 'Audio Generated', tone: 'emerald' },
};

export default function HistoryItemCard({ item, onDelete }) {
  const meta = EVENT_LABELS[item.event_type] || { label: item.event_type, tone: 'slate' };
  const dateLabel = new Date(item.created_at).toLocaleString();

  return (
    <div className="studio-card flex flex-col gap-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={meta.tone}>{meta.label}</Badge>
            <span className="text-xs text-slate-500">{dateLabel}</span>
          </div>
          <p className="text-sm font-medium text-white">{item.input_summary}</p>
        </div>
        <button
          type="button"
          onClick={() => onDelete(item.id)}
          title="Delete entry"
          className="rounded-lg p-1.5 text-slate-500 transition hover:bg-rose-500/15 hover:text-rose-300"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>

      {item.selected_prompt && (
        <p className="line-clamp-2 rounded-lg bg-studio-950/70 px-3 py-2 font-mono text-xs text-slate-300">
          {item.selected_prompt}
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          {(item.detected_emotions || []).map((em) => (
            <Badge key={em} tone="slate">
              {em}
            </Badge>
          ))}
        </div>
        {item.composition_id && (
          <Link
            to={`/composer?compositionId=${item.composition_id}`}
            className="inline-flex items-center gap-1 text-xs font-medium text-indigo-300 hover:text-indigo-200"
          >
            Reopen in Composer
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        )}
      </div>
    </div>
  );
}
