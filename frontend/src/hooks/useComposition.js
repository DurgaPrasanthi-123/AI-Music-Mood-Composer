import { useCallback, useState } from 'react';
import { composeApi } from '../api/composeApi';

export function useComposition() {
  const [composition, setComposition] = useState(null);
  const [activeConceptId, setActiveConceptId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [refining, setRefining] = useState(false);
  const [error, setError] = useState('');

  const applyComposition = useCallback((data) => {
    setComposition(data);
    if (data?.concepts?.length) {
      setActiveConceptId(data.concepts[0].concept_id);
    }
  }, []);

  const analyze = useCallback(
    async (payload) => {
      setLoading(true);
      setError('');
      try {
        const data = await composeApi.analyze(payload);
        applyComposition(data);
        return data;
      } catch (err) {
        setError(err.message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [applyComposition]
  );

  const loadById = useCallback(
    async (id) => {
      setLoading(true);
      setError('');
      try {
        const data = await composeApi.getById(id);
        applyComposition(data);
        return data;
      } catch (err) {
        setError(err.message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [applyComposition]
  );

  const regenerate = useCallback(
    async (payload) => {
      if (!composition) return null;
      setLoading(true);
      setError('');
      try {
        const data = await composeApi.regenerateConcepts(composition.id, payload);
        applyComposition(data);
        return data;
      } catch (err) {
        setError(err.message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [composition, applyComposition]
  );

  const refine = useCallback(
    async (conceptId, feedback) => {
      if (!composition) return null;
      setRefining(true);
      setError('');
      try {
        const data = await composeApi.refinePrompt(composition.id, { concept_id: conceptId, feedback });
        setComposition(data);
        setActiveConceptId(conceptId);
        return data;
      } catch (err) {
        setError(err.message);
        throw err;
      } finally {
        setRefining(false);
      }
    },
    [composition]
  );

  const activeConcept =
    composition?.concepts?.find((c) => c.concept_id === activeConceptId) ||
    composition?.concepts?.[0] ||
    null;

  return {
    composition,
    activeConcept,
    activeConceptId,
    setActiveConceptId,
    loading,
    refining,
    error,
    setError,
    analyze,
    loadById,
    regenerate,
    refine,
  };
}
