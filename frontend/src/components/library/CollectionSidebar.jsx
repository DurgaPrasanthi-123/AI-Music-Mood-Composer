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
    <div className="studio-card space-y-3 p-4">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Collections</h3>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="rounded-lg p-1 text-indigo-300 hover:bg-indigo-500/15"
          title="Create collection"
        >
          <Plus className="h-4 w-4" />
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="space-y-2 rounded-xl border border-studio-700 bg-studio-950 p-3">
          <input
            className="studio-input py-1.5 text-xs"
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
                className={`h-5 w-5 rounded-full transition ${color === hex ? 'ring-2 ring-white ring-offset-2 ring-offset-studio-950' : ''}`}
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
          className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm transition ${
            !selectedCollectionId && !favoriteOnly
              ? 'bg-indigo-500/20 text-white'
              : 'text-slate-300 hover:bg-studio-800'
          }`}
        >
          <Music className="h-4 w-4 text-indigo-300" />
          All Tracks
        </button>
        <button
          type="button"
          onClick={onSelectFavorites}
          className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm transition ${
            favoriteOnly ? 'bg-rose-500/20 text-white' : 'text-slate-300 hover:bg-studio-800'
          }`}
        >
          <Heart className="h-4 w-4 text-rose-400" />
          Favorites
        </button>
      </div>

      <div className="space-y-1 border-t border-studio-700/70 pt-3">
        {collections.map((col) => (
          <div
            key={col.id}
            className={`group flex items-center gap-1 rounded-xl px-2 py-1.5 transition ${
              selectedCollectionId === col.id ? 'bg-studio-800 text-white' : 'text-slate-300 hover:bg-studio-800/60'
            }`}
          >
            <button
              type="button"
              onClick={() => onSelectCollection(col.id)}
              className="flex min-w-0 flex-1 items-center gap-2 text-left text-sm"
            >
              <Folder className="h-4 w-4 shrink-0" style={{ color: col.color }} />
              <span className="truncate">{col.name}</span>
              <span className="ml-auto text-xs text-slate-500">{col.track_count}</span>
            </button>
            <button
              type="button"
              onClick={() => onDeleteCollection(col.id)}
              title="Delete collection"
              className="hidden rounded p-1 text-slate-500 hover:text-rose-300 group-hover:block"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
        {collections.length === 0 && (
          <p className="px-2 text-xs text-slate-500">No folders yet.</p>
        )}
      </div>
    </div>
  );
}
