import { useCallback, useEffect, useState } from 'react';
import { Clock, Search, Trash2 } from 'lucide-react';
import { historyApi } from '../api/historyApi';
import { useDebounce } from '../hooks/useDebounce';
import Button from '../components/common/Button';
import EmptyState from '../components/common/EmptyState';
import ErrorBanner from '../components/common/ErrorBanner';
import Loader from '../components/common/Loader';
import HistoryItemCard from '../components/history/HistoryItemCard';

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [eventType, setEventType] = useState('');

  const loadHistory = useCallback(async () => {
    setLoading(true);
    try {
      const data = await historyApi.list({
        q: debouncedSearch || undefined,
        event_type: eventType || undefined,
        page_size: 40,
      });
      setItems(data.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, eventType]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleDelete = async (id) => {
    try {
      await historyApi.remove(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(err.message);
    }
  };

  const handleClearAll = async () => {
    if (!window.confirm('Clear all prompt and generation history?')) return;
    try {
      await historyApi.clearAll();
      setItems([]);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6 sm:space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-ocean-accent">
            Activity Log
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-ink-primary sm:text-3xl">
            Prompt &amp; Generation History
          </h1>
          <p className="max-w-2xl text-sm leading-relaxed text-ink-secondary">
            Audit your past mood analyses, refined prompts, and generated audio tracks.
          </p>
        </div>
        {items.length > 0 && (
          <Button variant="danger" size="sm" onClick={handleClearAll}>
            <Trash2 className="h-3.5 w-3.5" />
            Clear History
          </Button>
        )}
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
          <input
            className="ocean-input pl-10"
            placeholder="Search prompts, emotions, or summaries..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          className="ocean-input sm:w-52"
          value={eventType}
          onChange={(e) => setEventType(e.target.value)}
          aria-label="Filter history event type"
        >
          <option value="" className="bg-surface-card text-ink-primary">
            All Events
          </option>
          <option value="analyze" className="bg-surface-card text-ink-primary">
            Mood Analyses
          </option>
          <option value="concept_regenerate" className="bg-surface-card text-ink-primary">
            Regenerated Concepts
          </option>
          <option value="prompt_refine" className="bg-surface-card text-ink-primary">
            Prompt Refinements
          </option>
          <option value="audio_generated" className="bg-surface-card text-ink-primary">
            Generated Audio
          </option>
        </select>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {loading ? (
        <Loader label="Loading history..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Clock}
          title="No history entries yet"
          description="Every scene analysis, prompt refinement, and audio generation will automatically appear here."
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <HistoryItemCard key={item.id} item={item} onDelete={handleDelete} />
          ))}
        </div>
      )}
    </div>
  );
}
