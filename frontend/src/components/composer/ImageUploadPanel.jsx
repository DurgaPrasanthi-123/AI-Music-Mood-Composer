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
    <div className="space-y-4 rounded-xl border border-studio-700/80 bg-studio-950/60 p-4">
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
          className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-6 py-8 text-center transition ${
            dragging
              ? 'border-cyan-400 bg-cyan-500/10'
              : 'border-studio-600 bg-studio-900/60 hover:border-indigo-400/60 hover:bg-studio-900'
          }`}
        >
          <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-indigo-400/20 bg-indigo-500/10 text-indigo-300">
            <ImagePlus className="h-5 w-5" />
          </div>
          <p className="text-sm font-medium text-white">
            Drag &amp; drop an image here, or click to browse
          </p>
          <p className="text-xs text-slate-400">
            {labels.imageHelper}
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-[200px_1fr]">
          <div className="relative overflow-hidden rounded-xl border border-studio-700 bg-studio-900">
            <img
              src={previewUrl}
              alt="Uploaded scene preview"
              className="h-40 w-full object-cover sm:h-full"
            />
          </div>
          <div className="flex flex-col justify-between gap-3">
            <div className="space-y-1">
              <p className="truncate text-sm font-semibold text-white">{file.name}</p>
              <p className="text-xs text-slate-400">
                {(file.size / 1024 / 1024).toFixed(2)} MB • {file.type || 'image'}
              </p>
            </div>
            <div>
              <label className="studio-label" htmlFor="image-user-note">
                {labels.imageNoteLabel}
              </label>
              <input
                id="image-user-note"
                className="studio-input"
                placeholder="e.g., Opening shot for a calm travel vlog..."
                value={userNote}
                onChange={(e) => setUserNote(e.target.value)}
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="cyan" size="sm" loading={analyzing} onClick={handleAnalyze}>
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
          className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Analysis Result */}
      {result && (
        <div className="space-y-3 rounded-xl border border-cyan-400/25 bg-studio-900/80 p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-white">Visual Mood Characteristics</span>
            <Badge tone="slate">
              {result.width}×{result.height} • {result.format?.toUpperCase()}
            </Badge>
          </div>

          {/* Mood Tags */}
          <div className="flex flex-wrap gap-1.5">
            {(result.mood_tags || []).map((tag) => (
              <Badge key={tag} tone="indigo">
                {tag}
              </Badge>
            ))}
          </div>

          {/* Dominant Color Swatches */}
          <div className="space-y-1.5">
            <p className="text-[11px] uppercase tracking-wider text-slate-400">Dominant Colors</p>
            <div className="flex flex-wrap gap-2">
              {(result.dominant_colors || []).map((hex) => (
                <div
                  key={hex}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-studio-700 bg-studio-950 px-2 py-1"
                >
                  <span
                    className="h-4 w-4 rounded border border-white/15"
                    style={{ backgroundColor: hex }}
                  />
                  <span className="font-mono text-[11px] text-slate-200">{hex}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Visual Metrics */}
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <div className="rounded-lg bg-studio-950/80 px-2.5 py-2">
              <p className="text-[10px] text-slate-400">Brightness</p>
              <p className="font-mono font-semibold text-white">{Math.round(result.brightness * 100)}%</p>
            </div>
            <div className="rounded-lg bg-studio-950/80 px-2.5 py-2">
              <p className="text-[10px] text-slate-400">Warmth</p>
              <p className="font-mono font-semibold text-white">{warmthLabel}</p>
            </div>
            <div className="rounded-lg bg-studio-950/80 px-2.5 py-2">
              <p className="text-[10px] text-slate-400">Saturation</p>
              <p className="font-mono font-semibold text-white">{Math.round(result.saturation * 100)}%</p>
            </div>
            <div className="rounded-lg bg-studio-950/80 px-2.5 py-2">
              <p className="text-[10px] text-slate-400">Contrast</p>
              <p className="font-mono font-semibold text-white">{Math.round(result.contrast * 100)}%</p>
            </div>
          </div>

          {/* Suggested Description */}
          <div className="space-y-1">
            <p className="text-[11px] uppercase tracking-wider text-slate-400">
              Suggested Scene Description
            </p>
            <p className="rounded-lg bg-studio-950/80 p-2.5 leading-relaxed text-slate-200">
              {result.suggested_description}
            </p>
            <p className="text-[10px] text-slate-500">
              Derived from color, lighting, saturation, and contrast only — does not detect specific objects or activities.
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            {applied ? (
              <span className="flex items-center gap-1 text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5" /> Applied to description below — review or edit before analyzing.
              </span>
            ) : (
              <span className="text-[11px] text-slate-400">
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
