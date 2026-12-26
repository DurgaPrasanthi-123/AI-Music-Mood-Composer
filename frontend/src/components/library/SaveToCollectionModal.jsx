import { useEffect, useState } from 'react';
import Button from '../common/Button';
import Modal from '../common/Modal';

export default function SaveToCollectionModal({ open, track, collections, onClose, onSave }) {
  const [selectedIds, setSelectedIds] = useState([]);

  useEffect(() => {
    setSelectedIds(track?.collection_ids || []);
  }, [track]);

  const toggle = (id) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  return (
    <Modal open={open} title={`Organize "${track?.title || 'Track'}"`} onClose={onClose}>
      <div className="space-y-4">
        {collections.length === 0 ? (
          <p className="text-sm text-slate-400">
            Create a collection folder in the sidebar first to organize tracks.
          </p>
        ) : (
          <div className="space-y-2">
            {collections.map((col) => (
              <label
                key={col.id}
                className="flex cursor-pointer items-center gap-3 rounded-xl border border-studio-700 bg-studio-950/80 px-3 py-2.5 text-sm text-slate-200 hover:border-indigo-400/40"
              >
                <input
                  type="checkbox"
                  checked={selectedIds.includes(col.id)}
                  onChange={() => toggle(col.id)}
                  className="h-4 w-4 rounded border-studio-600 accent-indigo-500"
                />
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: col.color }} />
                <span>{col.name}</span>
              </label>
            ))}
          </div>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => onSave(track.id, selectedIds)}>Save Changes</Button>
        </div>
      </div>
    </Modal>
  );
}
