import { useState } from 'react';
import { Folder, Heart, Music, Plus, Trash2 } from 'lucide-react';
import { COLLECTION_COLORS } from '../../utils/constants';
import Button from '../common/Button';

export default function CollectionSidebar({
  collections,
  selectedCollectionId,
  favoriteOnly,
  onSelectAll,
  onSelectFavorites,
  onSelectCollection,
  onCreateCollection,
  onDeleteCollection,
}) {
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState('');
  const [color, setColor] = useState(COLLECTION_COLORS[0]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    await onCreateCollection({ name: name.trim(), color });
    setName('');
    setShowForm(false);
  };

  return (
    <div className="ocean-card h-fit space-y-3.5 p-4">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
          Collections
        </h3>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="rounded-lg p-1.5 text-ocean-accent transition hover:bg-ocean-soft/70"
          title="Create collection"
          aria-label="Create collection"
        >
          <Plus className="h-4 w-4" />
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="space-y-2.5 rounded-xl border border-line-subtle bg-surface-card-alt p-3"
        >
          <input
            className="ocean-input py-1.5 text-xs"
            placeholder="Collection name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <div className="flex items-center gap-1.5">
            {COLLECTION_COLORS.map((hex) => (
              <button
                key={hex}
                type="button"
                onClick={() => setColor(hex)}
                aria-label={`Select color ${hex}`}
                className={`h-5 w-5 rounded-full transition ${
                  color === hex
                    ? 'ring-2 ring-ocean-500 ring-offset-2 ring-offset-surface-card-alt'
                    : 'hover:scale-110'
                }`}
                style={{ backgroundColor: hex }}
              />
            ))}
          </div>
          <Button type="submit" size="sm" className="w-full">
            Save Folder
          </Button>
        </form>
      )}

      <div className="space-y-1">
        <button
          type="button"
          onClick={onSelectAll}
          className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm font-medium transition ${
            !selectedCollectionId && !favoriteOnly
              ? 'bg-gradient-to-r from-ocean-600 to-ocean-500 text-white shadow-ocean dark:from-ocean-500 dark:to-sky-500'
              : 'text-ink-secondary hover:bg-ocean-soft/60 hover:text-ink-primary'
          }`}
        >
          <Music
            className={`h-4 w-4 shrink-0 ${
              !selectedCollectionId && !favoriteOnly ? 'text-white' : 'text-ocean-accent'
            }`}
          />
          All Tracks
        </button>
        <button
          type="button"
          onClick={onSelectFavorites}
          className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm font-medium transition ${
            favoriteOnly
              ? 'bg-rose-50 text-rose-700 ring-1 ring-rose-200 dark:bg-rose-500/20 dark:text-rose-200 dark:ring-rose-500/30'
              : 'text-ink-secondary hover:bg-ocean-soft/60 hover:text-ink-primary'
          }`}
        >
          <Heart
            className={`h-4 w-4 shrink-0 ${
              favoriteOnly ? 'fill-current text-rose-500 dark:text-rose-400' : 'text-rose-500 dark:text-rose-400'
            }`}
          />
          Favorites
        </button>
      </div>

      <div className="space-y-1 border-t border-line-subtle pt-3">
        {collections.map((col) => (
          <div
            key={col.id}
            className={`group flex items-center gap-1 rounded-xl px-2.5 py-1.5 transition ${
              selectedCollectionId === col.id
                ? 'bg-ocean-soft text-ocean-800 dark:bg-ocean-500/20 dark:text-ocean-100'
                : 'text-ink-secondary hover:bg-surface-card-alt hover:text-ink-primary'
            }`}
          >
            <button
              type="button"
              onClick={() => onSelectCollection(col.id)}
              className="flex min-w-0 flex-1 items-center gap-2 text-left text-sm font-medium"
            >
              <Folder className="h-4 w-4 shrink-0" style={{ color: col.color }} />
              <span className="truncate">{col.name}</span>
              <span className="ml-auto text-xs tabular-nums text-ink-muted">
                {col.track_count}
              </span>
            </button>
            <button
              type="button"
              onClick={() => onDeleteCollection(col.id)}
              title="Delete collection"
              aria-label={`Delete ${col.name}`}
              className="inline-flex rounded-lg p-1 text-ink-muted transition hover:bg-rose-50 hover:text-rose-700 lg:opacity-0 lg:group-hover:opacity-100 lg:group-focus-within:opacity-100 dark:hover:bg-rose-500/15 dark:hover:text-rose-300"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
        {collections.length === 0 && (
          <p className="px-2 text-xs text-ink-muted">No folders yet.</p>
        )}
      </div>
    </div>
  );
}
