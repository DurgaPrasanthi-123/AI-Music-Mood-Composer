import { useEffect, useRef, useState } from 'react';
import { AlertCircle, CheckCircle2, ImagePlus, RefreshCw, Sparkles, Trash2, Upload } from 'lucide-react';
import { composeApi } from '../../api/composeApi';
import { getComposerLabels } from '../../utils/languages';
import Badge from '../common/Badge';
import Button from '../common/Button';

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const ALLOWED_EXT_RE = /\.(jpe?g|png|webp)$/i;

export default function ImageUploadPanel({ values, onChange }) {
  const inputRef = useRef(null);
  const labels = getComposerLabels(values.language || 'en');
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [userNote, setUserNote] = useState('');
  const [dragging, setDragging] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [applied, setApplied] = useState(false);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const selectFile = (candidate) => {
    if (!candidate) return;
    setError('');
    setResult(null);
    setApplied(false);

    if (candidate.size === 0) {
      setError('Selected file is empty.');
      return;
    }
    if (candidate.size > MAX_BYTES) {
      setError('Image exceeds the 5 MB limit. Please pick a smaller JPG, PNG, or WebP file.');
      return;
    }
    const validType =
      ALLOWED_TYPES.includes(candidate.type) || ALLOWED_EXT_RE.test(candidate.name || '');
    if (!validType) {
      setError('Unsupported file format. Please upload a JPG, JPEG, PNG, or WebP image.');
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(candidate);
    setPreviewUrl(URL.createObjectURL(candidate));
  };

  const handleRemove = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(null);
    setPreviewUrl('');
    setResult(null);
    setError('');
    setApplied(false);
    if (inputRef.current) inputRef.current.value = '';
  };

  const handleAnalyze = async () => {
    if (!file) return;
    setAnalyzing(true);
    setError('');
    setApplied(false);
    try {
      const data = await composeApi.analyzeImage(file, userNote, values.language || 'en');
      setResult(data);
    } catch (err) {
      setError(err.message || 'Could not analyze image.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleUseInComposer = () => {
    if (!result) return;
    onChange({
      ...values,
      description: result.suggested_description,
      desired_mood_hint: (result.mood_tags || []).map((t) => t.toLowerCase()).join(', '),
    });
    setApplied(true);
  };

  const warmthLabel =
    result == null
      ? ''
      : result.warmth > 0.08
        ? 'Warm'
        : result.warmth < -0.08
          ? 'Cool'
          : 'Neutral';

  return (
    <div className="space-y-4 rounded-2xl border border-line-subtle bg-surface-card-alt/75 p-4 transition-colors duration-200 sm:p-5">
      <input
        ref={inputRef}
        type="file"
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        className="hidden"
        onChange={(e) => selectFile(e.target.files?.[0])}
      />

      {/* Dropzone or Preview */}
      {!file ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            selectFile(e.dataTransfer.files?.[0]);
          }}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
          className={`flex cursor-pointer flex-col items-center justify-center gap-2.5 rounded-2xl border-2 border-dashed px-6 py-9 text-center transition-all duration-200 ${
            dragging
              ? 'border-ocean-500 bg-ocean-soft/70 shadow-ocean'
              : 'border-line bg-surface-card hover:border-ocean-400 hover:bg-ocean-soft/35'
          }`}
        >
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-ocean-200 bg-ocean-soft text-ocean-accent dark:border-ocean-400/30 dark:bg-ocean-500/15">
            <ImagePlus className="h-5 w-5" />
          </div>
          <p className="text-sm font-semibold text-ink-primary">
            Drag &amp; drop an image here, or click to browse
          </p>
          <p className="text-xs text-ink-muted">{labels.imageHelper}</p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-[200px_1fr]">
          <div className="relative overflow-hidden rounded-2xl border border-line-subtle bg-surface-card shadow-sm">
            <img
              src={previewUrl}
              alt="Uploaded scene preview"
              className="h-40 w-full object-cover sm:h-full"
            />
          </div>
          <div className="flex flex-col justify-between gap-3">
            <div className="space-y-1">
              <p className="truncate text-sm font-semibold text-ink-primary">{file.name}</p>
              <p className="text-xs text-ink-muted">
                {(file.size / 1024 / 1024).toFixed(2)} MB • {file.type || 'image'}
              </p>
            </div>
            <div>
              <label className="ocean-label" htmlFor="image-user-note">
                {labels.imageNoteLabel}
              </label>
              <input
                id="image-user-note"
                className="ocean-input"
                placeholder="e.g., Opening shot for a calm travel vlog..."
                value={userNote}
                onChange={(e) => setUserNote(e.target.value)}
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="primary" size="sm" loading={analyzing} onClick={handleAnalyze}>
                <Sparkles className="h-3.5 w-3.5" />
                {analyzing ? 'Analyzing...' : labels.imageAnalyzeButton}
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => inputRef.current?.click()}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Replace
              </Button>
              <Button variant="danger" size="sm" onClick={handleRemove}>
                <Trash2 className="h-3.5 w-3.5" />
                Remove
              </Button>
            </div>
          </div>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-200"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-600 dark:text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Analysis Result */}
      {result && (
        <div className="space-y-3.5 rounded-2xl border border-ocean-200 bg-surface-card p-4 text-xs shadow-sm dark:border-ocean-400/25">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-ink-primary">Visual Mood Characteristics</span>
            <Badge tone="slate">
              {result.width}×{result.height} • {result.format?.toUpperCase()}
            </Badge>
          </div>

          {/* Mood Tags */}
          <div className="flex flex-wrap gap-1.5">
            {(result.mood_tags || []).map((tag) => (
              <Badge key={tag} tone="ocean">
                {tag}
              </Badge>
            ))}
          </div>

          {/* Dominant Color Swatches */}
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              Dominant Colors
            </p>
            <div className="flex flex-wrap gap-2">
              {(result.dominant_colors || []).map((hex) => (
                <div
                  key={hex}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-line-subtle bg-surface-card-alt px-2.5 py-1.5"
                >
                  <span
                    className="h-4 w-4 rounded-md border border-black/10 dark:border-white/15"
                    style={{ backgroundColor: hex }}
                  />
                  <span className="font-mono text-[11px] text-ink-primary">{hex}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Visual Metrics */}
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div className="rounded-xl border border-line-subtle bg-surface-card-alt px-3 py-2.5">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                Brightness
              </p>
              <p className="mt-0.5 font-mono text-sm font-bold text-ink-primary">
                {Math.round(result.brightness * 100)}%
              </p>
            </div>
            <div className="rounded-xl border border-line-subtle bg-surface-card-alt px-3 py-2.5">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                Warmth
              </p>
              <p className="mt-0.5 font-mono text-sm font-bold text-ink-primary">{warmthLabel}</p>
            </div>
            <div className="rounded-xl border border-line-subtle bg-surface-card-alt px-3 py-2.5">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                Saturation
              </p>
              <p className="mt-0.5 font-mono text-sm font-bold text-ink-primary">
                {Math.round(result.saturation * 100)}%
              </p>
            </div>
            <div className="rounded-xl border border-line-subtle bg-surface-card-alt px-3 py-2.5">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                Contrast
              </p>
              <p className="mt-0.5 font-mono text-sm font-bold text-ink-primary">
                {Math.round(result.contrast * 100)}%
              </p>
            </div>
          </div>

          {/* Suggested Description */}
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              Suggested Scene Description
            </p>
            <p className="rounded-xl border border-line-subtle bg-surface-card-alt p-3 leading-relaxed text-ink-primary">
              {result.suggested_description}
            </p>
            <p className="text-[10px] text-ink-muted">
              Derived from color, lighting, saturation, and contrast only — does not detect specific objects or activities.
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line-subtle pt-3">
            {applied ? (
              <span className="flex items-center gap-1.5 font-medium text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5" /> Applied to description below — review or edit before analyzing.
              </span>
            ) : (
              <span className="text-[11px] text-ink-muted">
                Click to copy this description into the shared Composer form.
              </span>
            )}
            <Button size="sm" onClick={handleUseInComposer}>
              <Upload className="h-3.5 w-3.5" />
              {labels.imageUseButton}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
