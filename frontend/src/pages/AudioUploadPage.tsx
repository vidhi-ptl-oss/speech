import React, { useCallback, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, FileAudio, Loader2, Sparkles, Trash2, UploadCloud } from 'lucide-react';
import { useAnalysis } from '../hooks/useAnalysisContext';
import { useToast } from '../hooks/useToast';
import { AlertBanner } from '../components/UI';
import { WaveformPlayer } from '../components/WaveformPlayer';
import { formatBytes, formatDuration } from '../utils/format';

const ALLOWED_EXTS = ['wav', 'mp3', 'm4a', 'webm', 'ogg'];
const MAX_BYTES = 25 * 1024 * 1024;

export const AudioUploadPage: React.FC = () => {
  const { runFullPipeline } = useAnalysis();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [fileDuration, setFileDuration] = useState<number | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [language, setLanguage] = useState('auto');
  const [uploadPct, setUploadPct] = useState(0);
  const [processingStage, setProcessingStage] = useState<string | null>(null);

  const validateAndSelect = useCallback((file: File) => {
    setValidationError(null);
    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (!ALLOWED_EXTS.includes(ext)) {
      setValidationError(`Unsupported format '.${ext}'. Supported: WAV, MP3, M4A, WebM, OGG.`);
      return;
    }
    if (file.size === 0) {
      setValidationError('Selected file is empty (0 bytes).');
      return;
    }
    if (file.size > MAX_BYTES) {
      setValidationError(`File exceeds maximum size of 25 MB (${formatBytes(file.size)}).`);
      return;
    }

    setSelectedFile(file);
    setFileDuration(null);
    setUploadPct(0);

    // Read duration client-side via HTMLAudioElement
    const url = URL.createObjectURL(file);
    const audioEl = new Audio();
    audioEl.preload = 'metadata';
    audioEl.onloadedmetadata = () => {
      if (Number.isFinite(audioEl.duration)) setFileDuration(audioEl.duration);
      URL.revokeObjectURL(url);
    };
    audioEl.onerror = () => URL.revokeObjectURL(url);
    audioEl.src = url;
  }, []);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) validateAndSelect(file);
  };

  const handleAnalyze = async () => {
    if (!selectedFile) return;
    setValidationError(null);
    try {
      setProcessingStage('Uploading audio...');
      await runFullPipeline(selectedFile, 'upload', language === 'auto' ? null : language, (stage, pct) => {
        setProcessingStage(stage);
        if (pct != null) setUploadPct(pct);
      });
      showToast('Audio uploaded and analyzed successfully!', 'success');
      navigate('/hybrid');
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Upload or analysis failed.');
      showToast('Analysis failed. See error message.', 'error');
    } finally {
      setProcessingStage(null);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Upload Audio File</h2>
        <p className="text-sm text-slate-500">
          Upload WAV, MP3, or M4A recordings (max 25 MB) for Whisper transcription, acoustic feature extraction, and emotion analytics.
        </p>
      </div>

      {validationError && (
        <AlertBanner variant="error" title="Upload Validation Error">
          {validationError}
        </AlertBanner>
      )}

      {/* Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={`card-surface border-2 border-dashed p-10 text-center cursor-pointer transition ${
          dragOver
            ? 'border-brand-purple bg-violet-50/50'
            : 'border-slate-300 hover:border-violet-400 hover:bg-slate-50/60'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".wav,.mp3,.m4a,.webm,.ogg,audio/*"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) validateAndSelect(f);
            e.target.value = '';
          }}
        />
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-violet-50 text-brand-purple">
          <UploadCloud className="h-7 w-7" />
        </div>
        <p className="text-base font-semibold text-slate-900">
          Drag and drop your audio file here, or <span className="text-brand-purple">browse</span>
        </p>
        <p className="mt-1.5 text-xs text-slate-500">
          Supports WAV, MP3, M4A, WebM, OGG &bull; Maximum file size 25 MB
        </p>
      </div>

      {/* Selected File Card */}
      {selectedFile && (
        <div className="card-surface p-6 space-y-5">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-3.5 min-w-0">
              <div className="rounded-xl bg-blue-50 p-3 text-blue-700 shrink-0">
                <FileAudio className="h-5 w-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-slate-900 truncate">{selectedFile.name}</p>
                <p className="text-xs text-slate-500 mt-0.5">
                  {formatBytes(selectedFile.size)}
                  {fileDuration != null ? ` • Duration: ${formatDuration(fileDuration)}` : ''}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => {
                setSelectedFile(null);
                setFileDuration(null);
                setUploadPct(0);
              }}
              disabled={Boolean(processingStage)}
              className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-40"
              aria-label="Remove file"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>

          <WaveformPlayer blob={selectedFile} title="Audio Waveform Preview" />

          {processingStage && (
            <div className="space-y-2 rounded-xl border border-violet-200 bg-violet-50/60 p-4">
              <div className="flex items-center justify-between text-xs font-semibold text-violet-900">
                <span className="flex items-center gap-2">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  {processingStage}
                </span>
                <span>{uploadPct}%</span>
              </div>
              <div className="h-2 w-full rounded-full bg-violet-200 overflow-hidden">
                <div
                  className="h-full bg-brand-purple transition-all duration-300"
                  style={{ width: `${Math.max(8, uploadPct)}%` }}
                />
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-slate-100">
            <div className="flex flex-wrap items-center gap-1.5">
              {[
                { code: 'auto', label: '🌐 Auto' },
                { code: 'en', label: '🇬🇧 English' },
                { code: 'hi', label: '🇮🇳 हिन्दी' },
                { code: 'gu', label: '🇮🇳 ગુજરાતી' },
              ].map((l) => (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => setLanguage(l.code)}
                  disabled={Boolean(processingStage)}
                  className={`rounded-full px-3 py-1 text-xs font-bold transition ${
                    language === l.code
                      ? 'bg-gradient-to-r from-violet-500 to-pink-500 text-white'
                      : 'bg-purple-50 text-violet-700 hover:bg-purple-100'
                  }`}
                >
                  {l.label}
                </button>
              ))}
            </div>
            <button onClick={handleAnalyze} disabled={Boolean(processingStage)} className="btn-primary px-6">
              {processingStage ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4" />
              )}
              {processingStage ? 'Processing...' : 'Analyze Audio'}
            </button>
          </div>
        </div>
      )}

      {/* Pipeline explanation */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {[
          { step: '1. Validation & DSP', desc: 'Header magic-byte check, quality scoring, and 9 acoustic feature groups.' },
          { step: '2. Whisper ASR', desc: 'Multilingual speech-to-text transcription with log-prob confidence estimate.' },
          { step: '3. Hybrid Emotion', desc: 'Transformer text emotion + trained SER fusion with explicit availability status.' },
        ].map((item) => (
          <div key={item.step} className="card-surface p-4 flex items-start gap-3">
            <CheckCircle2 className="h-4.5 w-4.5 text-emerald-600 shrink-0 mt-0.5" />
            <div>
              <p className="text-xs font-semibold text-slate-900">{item.step}</p>
              <p className="text-xs text-slate-500 mt-0.5 leading-relaxed">{item.desc}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
