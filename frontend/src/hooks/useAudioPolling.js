import { useCallback, useEffect, useRef, useState } from 'react';
import { audioApi } from '../api/audioApi';

export function useAudioPolling(onComplete) {
  const [job, setJob] = useState(null);
  const [isPolling, setIsPolling] = useState(false);
  const [pollError, setPollError] = useState('');
  const timerRef = useRef(null);

  const stopPolling = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    setIsPolling(false);
  }, []);

  const startPolling = useCallback(
    (initialJob) => {
      stopPolling();
      setPollError('');
      setJob(initialJob);
      setIsPolling(true);

      let attempts = 0;
      timerRef.current = setInterval(async () => {
        attempts += 1;
        try {
          const latest = await audioApi.getJob(initialJob.id);
          setJob(latest);
          if (latest.status === 'completed') {
            stopPolling();
            if (onComplete) onComplete(latest);
          } else if (latest.status === 'failed') {
            stopPolling();
            setPollError(latest.error_message || 'Audio generation failed.');
          } else if (attempts > 60) {
            stopPolling();
            setPollError('Generation timed out. Check your Library in a moment.');
          }
        } catch (err) {
          stopPolling();
          setPollError(err.message || 'Could not poll generation job.');
        }
      }, 2200);
    },
    [onComplete, stopPolling]
  );

  useEffect(() => () => stopPolling(), [stopPolling]);

  return { job, isPolling, pollError, startPolling, stopPolling };
}
