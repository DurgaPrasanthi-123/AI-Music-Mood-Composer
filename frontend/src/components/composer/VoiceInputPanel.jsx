import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AlertCircle, Mic, MicOff, Plus, Replace, Trash2 } from 'lucide-react';
import { getSpeechCodeForLanguage, SPEECH_LANGUAGES } from '../../utils/languages';
import Badge from '../common/Badge';
import Button from '../common/Button';

const ERROR_MESSAGES = {
  'not-allowed':
    'Microphone permission was denied. Allow microphone access in your browser settings and try again, or switch to the Text tab.',
  'service-not-allowed':
    'Speech recognition is blocked by this browser or context. Try HTTPS/localhost or switch to the Text tab.',
  'audio-capture':
    'No microphone was detected. Connect a microphone and try again, or use the Text tab.',
  'no-speech': 'No speech was detected. Try speaking closer to the microphone.',
  network:
    'A network error interrupted speech recognition. Check your connection and try again.',
  aborted: '',
};

export default function VoiceInputPanel({ values, onChange }) {
  const recognitionRef = useRef(null);

  const SpeechRecognitionCtor = useMemo(() => {
    if (typeof window === 'undefined') return null;
    return window.SpeechRecognition || window.webkitSpeechRecognition || null;
  }, []);

  const isSupported = Boolean(SpeechRecognitionCtor);

  const globalLang = values.language || 'en';
  const [language, setLanguage] = useState(() => getSpeechCodeForLanguage(globalLang));
  const [isRecording, setIsRecording] = useState(false);
  const [interimText, setInterimText] = useState('');
  const [finalText, setFinalText] = useState('');
  const [error, setError] = useState('');

  // Synchronize voice recognition language with global Composer selector
  useEffect(() => {
    const mapped = getSpeechCodeForLanguage(globalLang);
    setLanguage((prev) => {
      if (globalLang === 'en' && (prev === 'en-IN' || prev === 'en-US')) return prev;
      return mapped;
    });
  }, [globalLang]);

  const stopAndCleanup = useCallback((abort = false) => {
    const rec = recognitionRef.current;
    if (rec) {
      rec.onstart = null;
      rec.onresult = null;
      rec.onerror = null;
      rec.onend = null;
      try {
        if (abort) {
          rec.abort();
        } else {
          rec.stop();
        }
      } catch {
        // Ignore errors if recognition has already stopped
      }
      recognitionRef.current = null;
    }
    setIsRecording(false);
    setInterimText('');
  }, []);

  useEffect(() => () => stopAndCleanup(true), [stopAndCleanup]);

  const handleStart = () => {
    if (!SpeechRecognitionCtor) return;
    setError('');
    setInterimText('');
    stopAndCleanup(true);

    try {
      const recognition = new SpeechRecognitionCtor();
      recognition.lang = language;
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.maxAlternatives = 1;

      recognition.onstart = () => {
        setIsRecording(true);
        setError('');
      };

      recognition.onresult = (event) => {
        let interim = '';
        let newlyFinal = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const result = event.results[i];
          const transcript = result[0]?.transcript || '';
          if (result.isFinal) {
            newlyFinal += `${transcript} `;
          } else {
            interim += transcript;
          }
        }
        if (newlyFinal) {
          setFinalText((prev) => `${prev}${prev ? ' ' : ''}${newlyFinal.trim()}`.trim());
        }
        setInterimText(interim.trim());
      };

      recognition.onerror = (event) => {
        const msg =
          ERROR_MESSAGES[event.error] ??
          `Speech recognition error (${event.error || 'unknown'}). Please try again or use the Text tab.`;
        if (msg) setError(msg);
        if (event.error !== 'no-speech') {
          stopAndCleanup(true);
        }
      };

      recognition.onend = () => {
        setIsRecording(false);
        setInterimText('');
        recognitionRef.current = null;
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch (err) {
      setError(
        err?.message ||
          'Could not start speech recognition in this browser. Please switch to the Text tab.'
      );
      stopAndCleanup(true);
    }
  };

  const handleStop = () => {
    stopAndCleanup(false);
  };

  const handleClear = () => {
    setFinalText('');
    setInterimText('');
    setError('');
  };

  const handleAppend = () => {
    const clean = finalText.trim();
    if (!clean) return;
    const existing = (values.description || '').trim();
    onChange({
      ...values,
      description: existing ? `${existing} ${clean}` : clean,
    });
  };

  const handleReplace = () => {
    const clean = finalText.trim();
    if (!clean) return;
    onChange({
      ...values,
      description: clean,
    });
  };

  if (!isSupported) {
    return (
      <div className="space-y-2 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
        <div className="flex items-center gap-2 font-semibold">
          <AlertCircle className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
          Voice input is not supported in this browser
        </div>
        <p className="leading-relaxed text-amber-800 dark:text-amber-100/90">
          This browser does not expose the built-in Web Speech API (<code>SpeechRecognition</code>).
          You can switch to the <strong>Text</strong>, <strong>Mood Picker</strong>, or{' '}
          <strong>Guided Setup</strong> tab instead. Built-in speech recognition is generally
          supported in recent versions of Chrome and Microsoft Edge, and partially in Safari.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4 rounded-2xl border border-line-subtle bg-surface-card-alt/75 p-4 transition-colors duration-200 sm:p-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="w-full sm:w-64">
          <label className="ocean-label" htmlFor="voice-lang">
            Recognition Language
          </label>
          <select
            id="voice-lang"
            className="ocean-input"
            value={language}
            disabled={isRecording}
            onChange={(e) => setLanguage(e.target.value)}
          >
            {SPEECH_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code} className="bg-surface-card text-ink-primary">
                {lang.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!isRecording ? (
            <Button variant="primary" size="sm" onClick={handleStart}>
              <Mic className="h-4 w-4" />
              Start Recording
            </Button>
          ) : (
            <Button variant="danger" size="sm" onClick={handleStop}>
              <MicOff className="h-4 w-4" />
              Stop Recording
            </Button>
          )}
          <Button
            variant="secondary"
            size="sm"
            disabled={!finalText && !interimText}
            onClick={handleClear}
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear
          </Button>
        </div>
      </div>

      {/* Recording status */}
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Badge tone={isRecording ? 'rose' : 'slate'}>
          {isRecording && (
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-rose-500 dark:bg-rose-400" />
          )}
          {isRecording ? 'Listening...' : 'Idle'}
        </Badge>
        <span className="text-ink-secondary">
          Speak naturally to describe your scene, mood, or music idea.
        </span>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-200"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-600 dark:text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Live Interim Transcript */}
      <div className="space-y-1.5">
        <p className="ocean-label mb-0">Live Interim Transcript</p>
        <div className="min-h-[42px] rounded-xl border border-line-subtle bg-surface-card px-3.5 py-2.5 text-xs italic text-ocean-accent">
          {interimText || (isRecording ? 'Waiting for speech...' : 'No active speech.')}
        </div>
      </div>

      {/* Final Recognized Transcript */}
      <div className="space-y-1.5">
        <label className="ocean-label mb-0" htmlFor="voice-final-transcript">
          Recognized Transcript (editable)
        </label>
        <textarea
          id="voice-final-transcript"
          rows={3}
          value={finalText}
          onChange={(e) => setFinalText(e.target.value)}
          placeholder="Your recognized speech will appear here before you apply it to the scene description..."
          className="ocean-input resize-y text-xs"
        />
      </div>

      {/* Apply to Shared Description */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line-subtle pt-3">
        <p className="text-[11px] text-ink-muted">
          Nothing is submitted automatically. Review and edit the description below before analyzing.
        </p>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            disabled={!finalText.trim()}
            onClick={handleAppend}
          >
            <Plus className="h-3.5 w-3.5" />
            Append to Description
          </Button>
          <Button
            variant="primary"
            size="sm"
            disabled={!finalText.trim()}
            onClick={handleReplace}
          >
            <Replace className="h-3.5 w-3.5" />
            Replace Description
          </Button>
        </div>
      </div>
    </div>
  );
}
