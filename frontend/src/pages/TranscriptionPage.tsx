import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Check,
  Copy,
  Download,
  Edit3,
  FileText,
  Globe,
  Loader2,
  RefreshCw,
  Timer,
  Upload,
} from 'lucide-react';
import { useAnalysis } from '../hooks/useAnalysisContext';
import { useToast } from '../hooks/useToast';
import { audioService, emotionService, transcriptionService } from '../services/api';
import { WaveformPlayer } from '../components/WaveformPlayer';
import { AlertBanner, EmptyState, StatCard } from '../components/UI';
import { formatPercent } from '../utils/format';

export const TranscriptionPage: React.FC = () => {
  const { active, setActive } = useAnalysis();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState('');
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);

  const audio = active.audio;
  const tx = active.transcription;

  useEffect(() => {
    setDraft(tx?.transcript || '');
  }, [tx?.id, tx?.transcript]);

  useEffect(() => {
    let alive = true;
    setAudioBlob(null);
    if (!audio?.id) return;
    audioService
      .streamBlob(audio.id)
      .then((b) => {
        if (alive) setAudioBlob(b);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [audio?.id]);

  if (!tx || !audio) {
    return (
      <EmptyState
        icon={<FileText className="h-7 w-7" />}
        title="No active transcription"
        description="Upload an audio file or record live speech to inspect Whisper speech-to-text results."
        action={
          <button onClick={() => navigate('/upload')} className="btn-primary text-xs">
            <Upload className="h-4 w-4" />
            Upload Audio
          </button>
        }
      />
    );
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(tx.transcript || '');
      setCopied(true);
      showToast('Transcript copied to clipboard.', 'success');
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      showToast('Could not access clipboard.', 'error');
    }
  };

  const handleDownload = () => {
    const blob = new Blob([tx.transcript || ''], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${audio.filename.replace(/\.[^.]+$/, '')}-transcript.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleSaveAndReanalyze = async () => {
    setBusy(true);
    try {
      const updated = await transcriptionService.update(tx.id, draft);
      const hybrid = await emotionService.analyzeHybrid({
        audio_id: audio.id,
        transcription_id: updated.id,
        text: updated.transcript,
      });
      setActive((prev) => ({
        ...prev,
        transcription: updated,
        hybrid,
        textEmotion: {
          ...hybrid.text_result,
          transcription_id: updated.id,
          prediction_id: hybrid.prediction_id,
          text_stats: (hybrid.text_stats as NonNullable<typeof prev.textEmotion>['text_stats']) || prev.textEmotion!.text_stats,
          emotional_keywords: hybrid.emotional_keywords || [],
        },
      }));
      setEditing(false);
      showToast('Transcript updated and emotions re-analyzed!', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to re-analyze transcript.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Speech-to-Text Results</h2>
          <p className="text-sm text-slate-500">
            Source: <span className="font-medium text-slate-700">{audio.filename}</span> &bull; Model:{' '}
            <span className="font-mono text-xs">{tx.model_name}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={handleCopy} className="btn-secondary py-2 text-xs">
            {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
            {copied ? 'Copied' : 'Copy Transcript'}
          </button>
          <button onClick={handleDownload} className="btn-secondary py-2 text-xs">
            <Download className="h-4 w-4" />
            Download .TXT
          </button>
          <button onClick={() => setEditing((v) => !v)} className="btn-primary py-2 text-xs">
            <Edit3 className="h-4 w-4" />
            {editing ? 'Cancel Edit' : 'Edit & Re-analyze'}
          </button>
        </div>
      </div>

      {/* Metadata Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          title="Detected Language"
          value={(tx.language || 'unknown').toUpperCase()}
          subtitle="Multilingual Whisper ASR"
          icon={<Globe className="h-5 w-5" />}
          accent="blue"
        />
        <StatCard
          title="ASR Confidence Proxy"
          value={tx.confidence != null ? formatPercent(tx.confidence) : 'N/A'}
          subtitle="Derived from Whisper avg_logprob"
          icon={<FileText className="h-5 w-5" />}
          accent="purple"
        />
        <StatCard
          title="Processing Duration"
          value={`${tx.processing_time.toFixed(2)} s`}
          subtitle={tx.is_edited ? 'Transcript manually edited' : 'Original ASR output'}
          icon={<Timer className="h-5 w-5" />}
          accent="emerald"
        />
      </div>

      {/* Audio Player */}
      <div className="card-surface p-5 space-y-3">
        <h3 className="text-sm font-semibold text-slate-900">Original Audio Playback</h3>
        {audioBlob ? (
          <WaveformPlayer blob={audioBlob} title={audio.filename} />
        ) : (
          <p className="text-xs text-slate-400 py-4">Loading audio stream...</p>
        )}
      </div>

      {/* Transcript Panel */}
      <div className="card-surface p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">Transcribed Text</h3>
          {tx.is_edited && (
            <span className="rounded-full bg-violet-50 border border-violet-200 px-2.5 py-0.5 text-[11px] font-medium text-violet-700">
              Edited
            </span>
          )}
        </div>

        {editing ? (
          <div className="space-y-3">
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              rows={7}
              className="input-field font-sans leading-relaxed"
              placeholder="Edit transcript text..."
            />
            <div className="flex justify-end gap-2">
              <button onClick={() => setEditing(false)} className="btn-secondary text-xs" disabled={busy}>
                Cancel
              </button>
              <button onClick={handleSaveAndReanalyze} className="btn-primary text-xs" disabled={busy}>
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                Save &amp; Re-analyze Emotions
              </button>
            </div>
          </div>
        ) : tx.transcript ? (
          <div className="space-y-3">
            <div className="rounded-2xl bg-purple-50/60 border border-purple-100 p-5 text-base leading-7 text-slate-800 whitespace-pre-wrap">
              {tx.transcript}
            </div>
            {tx.english_translation && (
              <div className="rounded-2xl bg-sky-50 border border-sky-100 p-4 text-sm text-sky-900">
                <p className="text-xs font-extrabold uppercase tracking-wide text-sky-600 mb-1">
                  🇬🇧 Whisper English Translation (used for AI emotion transformer)
                </p>
                <p className="leading-relaxed">{tx.english_translation}</p>
              </div>
            )}
          </div>
        ) : (
          <AlertBanner variant="info" title="No Speech Detected">
            Whisper returned an empty transcript for this recording. You can still inspect acoustic features in Voice Emotion Analysis.
          </AlertBanner>
        )}

        <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100 justify-end">
          <button onClick={() => navigate('/text-emotion')} className="btn-secondary text-xs">
            Inspect Text Emotion &rarr;
          </button>
          <button onClick={() => navigate('/hybrid')} className="btn-primary text-xs">
            View Hybrid Analytics &rarr;
          </button>
        </div>
      </div>
    </div>
  );
};
