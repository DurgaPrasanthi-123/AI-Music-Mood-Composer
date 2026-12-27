import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Music2, Sparkles } from 'lucide-react';
import { libraryApi } from '../api/libraryApi';
import { useDebounce } from '../hooks/useDebounce';
import EmptyState from '../components/common/EmptyState';
import ErrorBanner from '../components/common/ErrorBanner';
import Loader from '../components/common/Loader';
import CollectionSidebar from '../components/library/CollectionSidebar';
import FilterBar from '../components/library/FilterBar';
import SaveToCollectionModal from '../components/library/SaveToCollectionModal';
import TrackCard from '../components/library/TrackCard';

export default function LibraryPage() {
  const [tracks, setTracks] = useState([]);
  const [collections, setCollections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [emotion, setEmotion] = useState('');
  const [sort, setSort] = useState('newest');
  const [selectedCollectionId, setSelectedCollectionId] = useState(null);
  const [favoriteOnly, setFavoriteOnly] = useState(false);

  const [organizeTrack, setOrganizeTrack] = useState(null);

  const loadCollections = useCallback(async () => {
    try {
      setCollections(await libraryApi.listCollections());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const loadTracks = useCallback(async () => {
    setLoading(true);
    try {
      const data = await libraryApi.listTracks({
        q: debouncedSearch || undefined,
        emotion: emotion || undefined,
        collection_id: selectedCollectionId || undefined,
        favorite: favoriteOnly ? true : undefined,
        sort,
        page_size: 40,
      });
      setTracks(data.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, emotion, selectedCollectionId, favoriteOnly, sort]);

  useEffect(() => {
    loadCollections();
  }, [loadCollections]);

  useEffect(() => {
    loadTracks();
  }, [loadTracks]);

  const handleToggleFavorite = async (track) => {
    try {
      const updated = await libraryApi.updateTrack(track.id, { is_favorite: !track.is_favorite });
      setTracks((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSaveCollections = async (trackId, collectionIds) => {
    try {
      const updated = await libraryApi.updateTrack(trackId, { collection_ids: collectionIds });
      setTracks((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
      setOrganizeTrack(null);
      loadCollections();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteTrack = async (trackId) => {
    try {
      await libraryApi.deleteTrack(trackId);
      setTracks((prev) => prev.filter((t) => t.id !== trackId));
      loadCollections();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreateCollection = async (payload) => {
    try {
      await libraryApi.createCollection(payload);
      await loadCollections();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteCollection = async (id) => {
    try {
      await libraryApi.deleteCollection(id);
      if (selectedCollectionId === id) setSelectedCollectionId(null);
      await loadCollections();
      await loadTracks();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6 sm:space-y-8">
      <div className="space-y-1.5">
        <p className="text-xs font-semibold uppercase tracking-wider text-ocean-accent">
          Saved Tracks &amp; Collections
        </p>
        <h1 className="text-2xl font-bold tracking-tight text-ink-primary sm:text-3xl">
          Music Library
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-ink-secondary">
          Play, organize into collections, favorite, export metadata, and download your generated tracks.
        </p>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      <div className="grid gap-6 lg:grid-cols-[248px_1fr]">
        <CollectionSidebar
          collections={collections}
          selectedCollectionId={selectedCollectionId}
          favoriteOnly={favoriteOnly}
          onSelectAll={() => {
            setSelectedCollectionId(null);
            setFavoriteOnly(false);
          }}
          onSelectFavorites={() => {
            setSelectedCollectionId(null);
            setFavoriteOnly(true);
          }}
          onSelectCollection={(id) => {
            setFavoriteOnly(false);
            setSelectedCollectionId(id);
          }}
          onCreateCollection={handleCreateCollection}
          onDeleteCollection={handleDeleteCollection}
        />

        <div className="space-y-4">
          <FilterBar
            search={search}
            onSearchChange={setSearch}
            emotion={emotion}
            onEmotionChange={setEmotion}
            sort={sort}
            onSortChange={setSort}
          />

          {loading ? (
            <Loader label="Loading your tracks..." />
          ) : tracks.length === 0 ? (
            <EmptyState
              icon={Music2}
              title="No matching tracks found"
              description="Generate background audio in the AI Composer to start building your music library."
              action={
                <Link
                  to="/composer"
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-ocean-600 to-ocean-500 px-4 py-2.5 text-sm font-semibold text-white shadow-ocean transition hover:from-ocean-500 hover:to-ocean-400"
                >
                  <Sparkles className="h-4 w-4" /> Go to Composer
                </Link>
              }
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {tracks.map((track) => (
                <TrackCard
                  key={track.id}
                  track={track}
                  onToggleFavorite={handleToggleFavorite}
                  onOpenCollections={setOrganizeTrack}
                  onDelete={handleDeleteTrack}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      <SaveToCollectionModal
        open={Boolean(organizeTrack)}
        track={organizeTrack}
        collections={collections}
        onClose={() => setOrganizeTrack(null)}
        onSave={handleSaveCollections}
      />
    </div>
  );
}
