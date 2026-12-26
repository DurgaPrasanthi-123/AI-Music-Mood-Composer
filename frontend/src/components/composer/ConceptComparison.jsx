import { RefreshCw } from 'lucide-react';
import Button from '../common/Button';
import ConceptCard from './ConceptCard';

export default function ConceptComparison({ concepts, activeConceptId, onSelect, onRegenerate, loading }) {
  if (!concepts?.length) return null;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-white">
            Alternative Music Concepts ({concepts.length})
          </h3>
          <p className="text-xs text-slate-400">
            Compare directions and select one to inspect parameters, refine the prompt, or generate audio.
          </p>
        </div>
        {onRegenerate && (
          <Button variant="secondary" size="sm" onClick={onRegenerate} loading={loading}>
            <RefreshCw className="h-3.5 w-3.5" />
            Fresh Concepts
          </Button>
        )}
      </div>

      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {concepts.map((concept) => (
          <ConceptCard
            key={concept.concept_id}
            concept={concept}
            active={concept.concept_id === activeConceptId}
            onSelect={onSelect}
          />
        ))}
      </div>
    </div>
  );
}
