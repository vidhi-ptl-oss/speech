import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, AudioWaveform, Gauge, Upload, Waves } from 'lucide-react';
import { useAnalysis } from '../hooks/useAnalysisContext';
import { audioService } from '../services/api';
import { EMOTION_CLASSES, getEmotionMeta } from '../utils/emotions';
import { EmotionIcon } from '../components/EmotionBadge';
import { WaveformPlayer } from '../components/WaveformPlayer';
import {
  AcousticChromaChart,
  AcousticMfccChart,
  MelSpectrogramHeatmap,
  ProbabilityBarChart,
} from '../charts/EmotionCharts';
import { AlertBanner, EmptyState, StatCard, StatusPill } from '../components/UI';
import { formatPercent } from '../utils/format';

export const VoiceEmotionPage: React.FC = () => {
  const { active } = useAnalysis();
  const navigate = useNavigate();
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);

  const audio = active.audio;
  const res = active.audioEmotion;
  const features = res?.acoustic_features || active.hybrid?.acoustic_features;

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

  if (!audio || !res) {
    return (
      <EmptyState
        icon={<Activity className="h-7 w-7" />}
        title="No voice emotion analysis yet"
        description="Upload or record an audio clip to inspect all 9 extracted acoustic features and voice emotion predictions."
        action={
          <button onClick={() => navigate('/upload')} className="btn-primary text-xs">
            <Upload className="h-4 w-4" />
            Upload Audio
          </button>
        }
      />
    );
  }

  const isConfigured = res.status === 'completed';

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Voice Emotion Analysis</h2>
          <p className="text-sm text-slate-500">
            Acoustic features &amp; SER model output for <span className="font-medium text-slate-700">{audio.filename}</span>
          </p>
        </div>
        <StatusPill status={res.status} />
      </div>

      {!isConfigured && (
        <AlertBanner variant="warning" title="Audio Emotion Model Not Configured">
          {res.message ||
            'No trained acoustic SER checkpoint is currently loaded. Rather than fabricating predictions, confidence scores are intentionally left blank.'}{' '}
          All 9 real acoustic feature groups extracted directly from your audio file are displayed below.
        </AlertBanner>
      )}

      {/* Six Emotion Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3.5">
        {EMOTION_CLASSES.map((emo) => {
          const meta = getEmotionMeta(emo);
          const prob = isConfigured ? res.probabilities?.[emo] ?? 0 : null;
          const isPred = isConfigured && res.predicted_emotion === emo;
          return (
            <div
              key={emo}
              className={`card-surface p-4 transition ${
                isPred ? `ring-2 ring-offset-1 ${meta.border}` : ''
              }`}
              style={isPred ? { borderColor: meta.color } : undefined}
            >
              <div className="flex items-center justify-between mb-2">
                <div className={`rounded-xl p-2 ${meta.bg} ${meta.text}`}>
                  <EmotionIcon emotion={emo} className="text-2xl leading-none" />
                </div>
                {isPred && (
                  <span
                    className="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase text-white"
                    style={{ backgroundColor: meta.color }}
                  >
                    Top
                  </span>
                )}
              </div>
              <p className="text-sm font-semibold text-slate-900">{emo}</p>
              <p className="mt-1 text-lg font-bold tabular-nums text-slate-800">
                {prob != null ? formatPercent(prob) : '—'}
              </p>
              <div className="mt-2 h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full rounded-full transition-all"
                  style={{
                    width: prob != null ? `${Math.max(2, prob * 100)}%` : '0%',
                    backgroundColor: meta.color,
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>

      {/* Probability Distribution + Model Info */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card-surface p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-900">Voice Emotion Probability Distribution</h3>
          <p className="text-xs text-slate-500 mb-3">
            {isConfigured
              ? 'Calibrated output probabilities from the trained acoustic classifier'
              : 'Available after training and configuring a SER model checkpoint'}
          </p>
          {isConfigured ? (
            <ProbabilityBarChart probabilities={res.probabilities} />
          ) : (
            <div className="h-56 flex items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50 text-xs text-slate-500 px-6 text-center">
              Model not configured — run{' '}
              <code className="mx-1 rounded bg-slate-200/70 px-1.5 py-0.5">scripts/train_audio_model.py</code>
              on RAVDESS, CREMA-D, TESS, or SAVEE to populate SER probabilities.
            </div>
          )}
        </div>

        <div className="card-surface p-5 space-y-4">
          <h3 className="text-sm font-semibold text-slate-900">Model &amp; DSP Metadata</h3>
          <dl className="space-y-2.5 text-xs">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">SER Model</dt>
              <dd className="font-medium text-slate-900 text-right">{res.model_name}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Version</dt>
              <dd className="font-mono text-slate-800">{res.model_version}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">DSP Backend</dt>
              <dd className="font-mono text-slate-800">{features?.dsp_backend || '—'}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Sample Rate</dt>
              <dd className="font-medium text-slate-800">{features?.sample_rate || 16000} Hz</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Audio Quality</dt>
              <dd className="font-medium text-slate-800">
                {audio.quality_label || '—'} {audio.quality_score != null ? `(${audio.quality_score}/100)` : ''}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Predicted Emotion</dt>
              <dd className="font-semibold text-slate-900">{res.predicted_emotion || 'Not available'}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Confidence</dt>
              <dd className="font-semibold text-slate-900">
                {res.confidence != null ? formatPercent(res.confidence) : '—'}
              </dd>
            </div>
          </dl>
        </div>
      </div>

      {/* Audio Waveform */}
      {audioBlob && (
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Audio Waveform</h3>
          <WaveformPlayer blob={audioBlob} title={audio.filename} progressColor="#2563EB" />
        </div>
      )}

      {/* Real Extracted Acoustic Features */}
      {features && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              title="Pitch / F0 Mean"
              value={`${features.pitch_f0?.mean_hz?.toFixed(1) || '0.0'} Hz`}
              subtitle={`Range ${features.pitch_f0?.min_hz?.toFixed(0) || 0}–${features.pitch_f0?.max_hz?.toFixed(0) || 0} Hz • ${((features.pitch_f0?.voiced_ratio || 0) * 100).toFixed(0)}% voiced`}
              icon={<Waves className="h-5 w-5" />}
              accent="purple"
            />
            <StatCard
              title="Speech Rate"
              value={`${features.speech_rate?.syllables_per_sec?.toFixed(2) || '0.00'} syl/s`}
              subtitle={`Est. ${features.speech_rate?.estimated_wpm?.toFixed(0) || 0} WPM`}
              icon={<Gauge className="h-5 w-5" />}
              accent="blue"
            />
            <StatCard
              title="Spectral Centroid"
              value={`${features.spectral_centroid?.mean_hz?.toFixed(0) || '0'} Hz`}
              subtitle={`Bandwidth: ${features.spectral_bandwidth?.mean_hz?.toFixed(0) || '0'} Hz`}
              icon={<AudioWaveform className="h-5 w-5" />}
              accent="emerald"
            />
            <StatCard
              title="RMS Energy / ZCR"
              value={features.rms_energy?.mean?.toFixed(3) || '0.000'}
              subtitle={`ZCR mean: ${features.zero_crossing_rate?.mean?.toFixed(4) || '0.0000'}`}
              icon={<Activity className="h-5 w-5" />}
              accent="amber"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card-surface p-5">
              <h3 className="text-sm font-semibold text-slate-900">MFCC Coefficients (13-band Mean)</h3>
              <p className="text-xs text-slate-500 mb-3">Cepstral envelope descriptors extracted from audio frames</p>
              <AcousticMfccChart features={features} />
            </div>
            <div className="card-surface p-5">
              <h3 className="text-sm font-semibold text-slate-900">Chroma Features (12 Pitch Classes)</h3>
              <p className="text-xs text-slate-500 mb-3">Harmonic energy projected across C–B pitch bins</p>
              <AcousticChromaChart features={features} />
            </div>
          </div>

          <div className="card-surface p-5">
            <h3 className="text-sm font-semibold text-slate-900">Mel Spectrogram</h3>
            <p className="text-xs text-slate-500 mb-3">Log-scaled energy across frequency bands over time</p>
            <MelSpectrogramHeatmap matrix={features.mel_spectrogram?.heatmap} />
          </div>
        </div>
      )}
    </div>
  );
};
