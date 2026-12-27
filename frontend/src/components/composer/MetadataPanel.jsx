import { Download, FileJson, Tags } from 'lucide-react';
import { composeApi } from '../../api/composeApi';
import { downloadBlobFile, exportMetadataJson } from '../../utils/exportMetadata';
import Badge from '../common/Badge';
import Button from '../common/Button';

export default function MetadataPanel({ composition }) {
  if (!composition) return null;
  const meta = composition.metadata || {};

  const handleExportCsv = async () => {
    try {
      const csv = await composeApi.exportMetadataCsv(composition.id);
      const slug = (meta.suggested_title || 'composition').toLowerCase().replace(/[^a-z0-9]+/g, '-');
      downloadBlobFile(csv, `${slug}-metadata.csv`, 'text/csv;charset=utf-8;');
    } catch {
      // Fallback: silent or handled cleanly
    }
  };

  return (
    <div className="ocean-card space-y-4 p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl border border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-400/30 dark:bg-emerald-500/15 dark:text-emerald-300">
            <Tags className="h-4 w-4" />
          </span>
          <h3 className="text-base font-semibold text-ink-primary">Composition Metadata</h3>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => exportMetadataJson(composition)}>
            <FileJson className="h-3.5 w-3.5" />
            Export JSON
          </Button>
          <Button variant="secondary" size="sm" onClick={handleExportCsv}>
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </Button>
        </div>
      </div>

      <div className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-line-subtle bg-surface-card-alt/80 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            Suggested Title
          </p>
          <p className="mt-1 font-semibold text-ink-primary">{meta.suggested_title}</p>
        </div>
        <div className="rounded-2xl border border-line-subtle bg-surface-card-alt/80 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            LLM Model
          </p>
          <p className="mt-1 font-mono text-ocean-accent">{meta.model_used}</p>
        </div>
        <div className="rounded-2xl border border-line-subtle bg-surface-card-alt/80 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            Embedding Model
          </p>
          <p className="mt-1 font-mono text-sky-700 dark:text-sky-300">{meta.embedding_model}</p>
        </div>
        <div className="rounded-2xl border border-line-subtle bg-surface-card-alt/80 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            RAG Mode
          </p>
          <p className="mt-1 font-semibold uppercase text-emerald-700 dark:text-emerald-300">
            {meta.rag_mode}
          </p>
        </div>
      </div>

      {meta.mood_summary && (
        <p className="rounded-xl border border-line-subtle bg-surface-card-alt/60 px-4 py-2.5 text-xs italic leading-relaxed text-ink-secondary">
          “{meta.mood_summary}”
        </p>
      )}

      <div className="flex flex-wrap gap-1.5">
        {(meta.tags || []).map((tag) => (
          <Badge key={tag} tone="slate">
            #{tag}
          </Badge>
        ))}
        {(meta.use_cases || []).map((uc) => (
          <Badge key={uc} tone="ocean">
            {uc}
          </Badge>
        ))}
      </div>
    </div>
  );
}
