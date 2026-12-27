import { ExternalLink, Trash2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import Badge from '../common/Badge';

const EVENT_LABELS = {
  analyze: { label: 'Mood Analysis', tone: 'ocean' },
  concept_regenerate: { label: 'Regenerated', tone: 'violet' },
  prompt_refine: { label: 'Refined Prompt', tone: 'cyan' },
  audio_generated: { label: 'Audio Generated', tone: 'emerald' },
};

export default function HistoryItemCard({ item, onDelete }) {
  const meta = EVENT_LABELS[item.event_type] || { label: item.event_type, tone: 'slate' };
  const dateLabel = new Date(item.created_at).toLocaleString();

  return (
    <div className="ocean-card-hover flex flex-col gap-3 p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={meta.tone}>{meta.label}</Badge>
            <span className="text-xs text-ink-muted">{dateLabel}</span>
          </div>
          <p className="text-sm font-semibold text-ink-primary">{item.input_summary}</p>
        </div>
        <button
          type="button"
          onClick={() => onDelete(item.id)}
          title="Delete entry"
          aria-label={`Delete history item: ${item.input_summary}`}
          className="rounded-xl p-1.5 text-ink-muted transition hover:bg-rose-50 hover:text-rose-700 dark:hover:bg-rose-500/15 dark:hover:text-rose-300"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>

      {item.selected_prompt && (
        <p className="line-clamp-2 rounded-xl border border-line-subtle bg-surface-card-alt px-3.5 py-2.5 font-mono text-xs leading-relaxed text-ink-secondary">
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
            className="inline-flex items-center gap-1 text-xs font-semibold text-ocean-accent transition hover:underline"
          >
            Reopen in Composer
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        )}
      </div>
    </div>
  );
}
