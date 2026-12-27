import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Clapperboard, Plus, Trash2 } from 'lucide-react';
import { projectsApi } from '../api/projectsApi';
import { PROJECT_TYPES } from '../utils/constants';
import Badge from '../components/common/Badge';
import Button from '../components/common/Button';
import EmptyState from '../components/common/EmptyState';
import ErrorBanner from '../components/common/ErrorBanner';
import Loader from '../components/common/Loader';
import Modal from '../components/common/Modal';

export default function ProjectsPage() {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({
    title: '',
    project_type: 'film',
    overall_mood: '',
    description: '',
  });

  const loadProjects = async () => {
    setLoading(true);
    try {
      setProjects(await projectsApi.list());
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProjects();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setCreating(true);
    setError('');
    try {
      await projectsApi.create(form);
      setForm({ title: '', project_type: 'film', overall_mood: '', description: '' });
      setModalOpen(false);
      await loadProjects();
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await projectsApi.remove(id);
      setProjects((prev) => prev.filter((p) => p.id !== id));
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6 sm:space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-ocean-accent">
            Storyboard Workspace
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-ink-primary sm:text-3xl">
            Scene-Wise Projects
          </h1>
          <p className="max-w-2xl text-sm leading-relaxed text-ink-secondary">
            Organize multi-scene films, games, or podcasts and score every scene with musical continuity.
          </p>
        </div>
        <Button onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" />
          New Project
        </Button>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {loading ? (
        <Loader label="Loading scene projects..." />
      ) : projects.length === 0 ? (
        <EmptyState
          icon={Clapperboard}
          title="No scene projects yet"
          description="Create a storyboard project to plan scene-by-scene moods, BPM progressions, and audio cues."
          action={
            <Button onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" /> Create Your First Project
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {projects.map((proj) => (
            <div key={proj.id} className="ocean-card-hover flex flex-col gap-3 p-5">
              <div className="flex items-start justify-between gap-2">
                <Badge tone="ocean">{proj.project_type}</Badge>
                <button
                  type="button"
                  onClick={() => handleDelete(proj.id)}
                  title="Delete project"
                  aria-label={`Delete ${proj.title}`}
                  className="rounded-xl p-1.5 text-ink-muted transition hover:bg-rose-50 hover:text-rose-700 dark:hover:bg-rose-500/15 dark:hover:text-rose-300"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
              <Link to={`/projects/${proj.id}`} className="group space-y-1.5">
                <h3 className="text-base font-semibold text-ink-primary transition-colors group-hover:text-ocean-accent">
                  {proj.title}
                </h3>
                {proj.description && (
                  <p className="line-clamp-2 text-xs leading-relaxed text-ink-secondary">
                    {proj.description}
                  </p>
                )}
              </Link>
              <div className="mt-auto flex items-center justify-between border-t border-line-subtle pt-3 text-xs font-medium text-ink-muted">
                <span>{proj.scene_count} scenes</span>
                {proj.overall_mood && <Badge tone="slate">{proj.overall_mood}</Badge>}
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={modalOpen} title="Create Scene Project" onClose={() => setModalOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="ocean-label" htmlFor="proj-title">
              Project Title *
            </label>
            <input
              id="proj-title"
              className="ocean-input"
              placeholder="e.g., Midnight Detective Short Film"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              required
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="ocean-label" htmlFor="proj-type">
                Project Type
              </label>
              <select
                id="proj-type"
                className="ocean-input"
                value={form.project_type}
                onChange={(e) => setForm({ ...form, project_type: e.target.value })}
              >
                {PROJECT_TYPES.map((t) => (
                  <option
                    key={t.value}
                    value={t.value}
                    className="bg-surface-card text-ink-primary"
                  >
                    {t.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="ocean-label" htmlFor="proj-mood">
                Overall Mood
              </label>
              <input
                id="proj-mood"
                className="ocean-input"
                placeholder="e.g., suspenseful noir"
                value={form.overall_mood}
                onChange={(e) => setForm({ ...form, overall_mood: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="ocean-label" htmlFor="proj-desc">
              Description
            </label>
            <textarea
              id="proj-desc"
              rows={3}
              className="ocean-input resize-y"
              placeholder="Brief overview of your story or soundtrack goal..."
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2 border-t border-line-subtle pt-3">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={creating}>
              Create Project
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
