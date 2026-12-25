import React from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2, GitCompareArrows, Info, Upload } from 'lucide-react';
import { useAnalysis } from '../hooks/useAnalysisContext';
import { ModalityComparisonChart } from '../charts/EmotionCharts';
import { EmotionBadge } from '../components/EmotionBadge';
import { AlertBanner, EmptyState, StatusPill } from '../components/UI';
import { EMOTION_CLASSES } from '../utils/emotions';
import { formatPercent } from '../utils/format';

export const HybridEmotionPage: React.FC = () => {
  const { active } = useAnalysis();
  const navigate = useNavigate();
  const hybrid = active.hybrid;

  if (!hybrid) {
    return (
      <EmptyState
        icon={<GitCompareArrows className="h-7 w-7" />}
        title="No hybrid analysis available"
        description="Upload an audio file or record live speech to compare acoustic and text emotion predictions side by side."
        action={
          <div className="flex gap-2">
            <button onClick={() => navigate('/live')} className="btn-secondary text-xs">
              Live Recording
            </button>
            <button onClick={() => navigate('/upload')} className="btn-primary text-xs">
              <Upload className="h-4 w-4" />
              Upload Audio
            </button>
          </div>
        }
      />
    );
  }

  const audioRes = hybrid.audio_result;
  const textRes = hybrid.text_result;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Hybrid Multimodal Emotion Analytics</h2>
          <p className="text-sm text-slate-500">
            Fusion method: <span className="font-mono text-xs text-slate-700">{hybrid.fusion_method}</span>
          </p>
        </div>
        <StatusPill status={hybrid.status} />
      </div>

      {hybrid.status === 'partial' && (
        <AlertBanner variant="warning" title="Single-Modality Fallback Active">
          {hybrid.explanation}
        </AlertBanner>
      )}

      {/* Three Modality Comparison Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="card-surface p-5 border-t-4 border-t-blue-600">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Audio Modality</p>
            <StatusPill status={audioRes.status} />
          </div>
          <EmotionBadge emotion={audioRes.predicted_emotion} />
          <p className="mt-3 text-3xl font-bold tabular-nums text-slate-900">
            {audioRes.confidence != null ? formatPercent(audioRes.confidence) : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500 truncate">{audioRes.model_name}</p>
        </div>

        <div className="card-surface p-5 border-t-4 border-t-violet-600">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Text Modality</p>
            <StatusPill status={textRes.status} />
          </div>
          <EmotionBadge emotion={textRes.predicted_emotion} />
          <p className="mt-3 text-3xl font-bold tabular-nums text-slate-900">
            {textRes.confidence != null ? formatPercent(textRes.confidence) : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500 truncate">{textRes.model_name}</p>
        </div>

        <div className="card-surface p-5 border-t-4 border-t-navy-900 bg-slate-50/50">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">Hybrid Prediction</p>
            {hybrid.agreement === true && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                <CheckCircle2 className="h-3 w-3" /> Agree
              </span>
            )}
            {hybrid.agreement === false && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                <AlertCircle className="h-3 w-3" /> Disagree
              </span>
            )}
            {hybrid.agreement == null && (
              <span className="rounded-full bg-slate-200/70 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                Single Source
              </span>
            )}
          </div>
          <EmotionBadge emotion={hybrid.hybrid_emotion} />
          <p className="mt-3 text-3xl font-bold tabular-nums text-slate-900">
            {hybrid.hybrid_confidence != null ? formatPercent(hybrid.hybrid_confidence) : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">Processing time: {hybrid.processing_time.toFixed(2)} s</p>
        </div>
      </div>

      {/* Grouped Distribution Chart */}
      <div className="card-surface p-5">
        <h3 className="text-sm font-semibold text-slate-900">Audio vs. Text vs. Hybrid Probability Comparison</h3>
        <p className="text-xs text-slate-500 mb-4">
          Class-by-class probability breakdown showing alignment and divergence across modalities
        </p>
        <ModalityComparisonChart
          audioProbs={audioRes.probabilities || {}}
          textProbs={textRes.probabilities || {}}
          hybridProbs={hybrid.hybrid_probabilities || {}}
        />
      </div>

      {/* Difference Table & Explanation */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h3 className="text-sm font-semibold text-slate-900">Prediction Differences Table</h3>
            <p className="text-xs text-slate-500">Delta = Audio probability &minus; Text probability</p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Emotion</th>
                  <th className="px-4 py-2.5 text-right">Audio</th>
                  <th className="px-4 py-2.5 text-right">Text</th>
                  <th className="px-4 py-2.5 text-right">Hybrid</th>
                  <th className="px-4 py-2.5 text-right">Delta</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {EMOTION_CLASSES.map((e) => {
                  const a = audioRes.probabilities?.[e];
                  const t = textRes.probabilities?.[e];
                  const h = hybrid.hybrid_probabilities?.[e];
                  const d = hybrid.prediction_difference?.[e];
                  return (
                    <tr key={e} className="hover:bg-slate-50">
                      <td className="px-4 py-2.5 font-medium text-slate-900">{e}</td>
                      <td className="px-4 py-2.5 text-right text-slate-600">{a != null ? formatPercent(a) : '—'}</td>
                      <td className="px-4 py-2.5 text-right text-slate-600">{t != null ? formatPercent(t) : '—'}</td>
                      <td className="px-4 py-2.5 text-right font-semibold text-slate-900">{h != null ? formatPercent(h) : '—'}</td>
                      <td className="px-4 py-2.5 text-right text-xs text-slate-500">
                        {d != null ? `${d >= 0 ? '+' : ''}${(d * 100).toFixed(1)}%` : '—'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card-surface p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Info className="h-4.5 w-4.5 text-brand-purple" />
            <h3 className="text-sm font-semibold text-slate-900">Explanation &amp; Known Limitations</h3>
          </div>
          <p className="text-sm text-slate-700 leading-relaxed">{hybrid.explanation}</p>
          <div className="space-y-2 pt-2 border-t border-slate-100">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Methodological Notes</p>
            <ul className="space-y-1.5 text-xs text-slate-600 list-disc pl-4 leading-relaxed">
              {hybrid.limitations.map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          </div>
          <div className="flex flex-wrap gap-2 pt-2">
            <button onClick={() => navigate('/voice-emotion')} className="btn-secondary text-xs">
              Acoustic Features &rarr;
            </button>
            <button onClick={() => navigate('/text-emotion')} className="btn-secondary text-xs">
              Text Breakdown &rarr;
            </button>
            <button onClick={() => navigate('/reports')} className="btn-primary text-xs">
              Export Report &rarr;
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
