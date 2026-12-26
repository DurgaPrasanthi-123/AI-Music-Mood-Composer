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
    <div className="studio-card space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Tags className="h-4 w-4 text-emerald-400" />
          <h3 className="text-sm font-semibold text-white">Composition Metadata</h3>
        </div>
        <div className="flex items-center gap-2">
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

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
        <div className="rounded-xl border border-studio-700/70 bg-studio-950/70 p-3">
          <p className="text-slate-400">Suggested Title</p>
          <p className="mt-0.5 font-semibold text-white">{meta.suggested_title}</p>
        </div>
        <div className="rounded-xl border border-studio-700/70 bg-studio-950/70 p-3">
          <p className="text-slate-400">LLM Model</p>
          <p className="mt-0.5 font-mono text-indigo-200">{meta.model_used}</p>
        </div>
        <div className="rounded-xl border border-studio-700/70 bg-studio-950/70 p-3">
          <p className="text-slate-400">Embedding Model</p>
          <p className="mt-0.5 font-mono text-cyan-200">{meta.embedding_model}</p>
        </div>
        <div className="rounded-xl border border-studio-700/70 bg-studio-950/70 p-3">
          <p className="text-slate-400">RAG Mode</p>
          <p className="mt-0.5 font-semibold uppercase text-emerald-300">{meta.rag_mode}</p>
        </div>
      </div>

      {meta.mood_summary && <p className="text-xs italic text-slate-300">“{meta.mood_summary}”</p>}

      <div className="flex flex-wrap gap-1.5">
        {(meta.tags || []).map((tag) => (
          <Badge key={tag} tone="slate">
            #{tag}
          </Badge>
        ))}
        {(meta.use_cases || []).map((uc) => (
          <Badge key={uc} tone="cyan">
            {uc}
          </Badge>
        ))}
      </div>
    </div>
  );
}
