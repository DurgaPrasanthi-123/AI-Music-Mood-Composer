import { Search } from 'lucide-react';
import { EMOTION_FILTER_OPTIONS } from '../../utils/constants';

export default function FilterBar({ search, onSearchChange, emotion, onEmotionChange, sort, onSortChange }) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row">
      <div className="relative flex-1">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
        <input
          className="studio-input pl-9"
          placeholder="Search tracks by title, tag, genre, or prompt..."
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
        />
      </div>
      <select
        className="studio-input sm:w-44"
        value={emotion}
        onChange={(e) => onEmotionChange(e.target.value)}
        aria-label="Filter by emotion"
      >
        <option value="">All Emotions</option>
        {EMOTION_FILTER_OPTIONS.map((em) => (
          <option key={em} value={em}>
            {em}
          </option>
        ))}
      </select>
      <select
        className="studio-input sm:w-40"
        value={sort}
        onChange={(e) => onSortChange(e.target.value)}
        aria-label="Sort tracks"
      >
        <option value="newest">Newest First</option>
        <option value="oldest">Oldest First</option>
        <option value="title">Title (A–Z)</option>
        <option value="bpm_asc">BPM (Low–High)</option>
        <option value="bpm_desc">BPM (High–Low)</option>
      </select>
    </div>
  );
}
