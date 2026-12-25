import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { analyticsService } from '../services/api';
import { useAnalysis } from '../hooks/useAnalysisContext';
import type { DashboardAnalytics } from '../types';
import { EmotionDistributionPie } from '../charts/EmotionCharts';
import { EmotionBadge } from '../components/EmotionBadge';
import { SkeletonBlock } from '../components/UI';
import { EMOTION_CLASSES, getEmotionEmoji, getEmotionMeta } from '../utils/emotions';
import { formatDate, formatPercent } from '../utils/format';

export const DashboardPage: React.FC = () => {
  const [data, setData] = useState<DashboardAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const { loadFromHistoryId } = useAnalysis();
  const navigate = useNavigate();

  useEffect(() => {
    analyticsService
      .dashboard(30)
      .then((res) => setData(res))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonBlock className="h-44 rounded-3xl" />
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <SkeletonBlock key={i} className="h-28 rounded-3xl" />
          ))}
        </div>
      </div>
    );
  }

  const topEmo = data?.most_detected_emotion;

  return (
    <div className="space-y-6">
      {/* Cute Hero Card */}
      <div className="rounded-3xl bg-gradient-to-br from-violet-500 via-fuchsia-500 to-pink-500 p-7 sm:p-9 text-white shadow-lg shadow-purple-200/70">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-white/20 px-3.5 py-1 text-xs font-extrabold backdrop-blur-sm">
              <span>✨</span>
              <span>Simple • Cute • Multilingual Python NLP</span>
            </div>
            <h2 className="text-2xl sm:text-3xl font-black tracking-tight leading-snug">
              Hi! What mood are you feeling today? {getEmotionEmoji(topEmo || 'Happy')}
            </h2>
            <p className="text-sm text-white/90 font-medium">
              Speak, upload audio, or type in <strong>English 🇬🇧</strong>, <strong>हिन्दी 🇮🇳</strong>, or{' '}
              <strong>ગુજરાતી 🇮🇳</strong> to detect emotions instantly with cute emojis!
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => navigate('/live')}
              className="rounded-2xl bg-white px-5 py-3 text-sm font-extrabold text-violet-700 shadow-md transition hover:scale-105"
            >
              🎙️ Speak Now
            </button>
            <button
              onClick={() => navigate('/upload')}
              className="rounded-2xl bg-white/20 border border-white/40 px-5 py-3 text-sm font-extrabold text-white backdrop-blur transition hover:bg-white/30"
            >
              📁 Upload
            </button>
            <button
              onClick={() => navigate('/text-emotion')}
              className="rounded-2xl bg-white/20 border border-white/40 px-5 py-3 text-sm font-extrabold text-white backdrop-blur transition hover:bg-white/30"
            >
              💬 Type Text
            </button>
          </div>
        </div>
      </div>

      {/* 6 Cute Emotion Pills */}
      <div className="grid grid-cols-3 sm:grid-cols-6 gap-3">
        {EMOTION_CLASSES.map((emo) => {
          const meta = getEmotionMeta(emo);
          const count = data?.emotion_distribution.find((d) => d.emotion === emo)?.count ?? 0;
          return (
            <div
              key={emo}
              className={`rounded-3xl border ${meta.border} ${meta.bg} p-4 text-center transition hover:scale-[1.03]`}
            >
              <div className="text-3xl mb-1">{meta.emoji}</div>
              <p className={`text-xs font-extrabold ${meta.text}`}>{emo}</p>
              <p className="text-[11px] font-bold text-slate-500 mt-0.5">{count} saved</p>
            </div>
          );
        })}
      </div>

      {/* Simple Summary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="card-surface p-5 flex items-center gap-4">
          <div className="h-12 w-12 rounded-2xl bg-purple-50 flex items-center justify-center text-2xl">
            🎧
          </div>
          <div>
            <p className="text-xs font-bold text-slate-400">Recordings</p>
            <p className="text-2xl font-black text-slate-800">{data?.total_recordings ?? 0}</p>
          </div>
        </div>
        <div className="card-surface p-5 flex items-center gap-4">
          <div className="h-12 w-12 rounded-2xl bg-pink-50 flex items-center justify-center text-2xl">
            {topEmo ? getEmotionEmoji(topEmo) : '✨'}
          </div>
          <div>
            <p className="text-xs font-bold text-slate-400">Top Mood</p>
            <p className="text-2xl font-black text-slate-800">{topEmo || 'None yet'}</p>
          </div>
        </div>
        <div className="card-surface p-5 flex items-center gap-4">
          <div className="h-12 w-12 rounded-2xl bg-emerald-50 flex items-center justify-center text-2xl">
            🎯
          </div>
          <div>
            <p className="text-xs font-bold text-slate-400">Avg. Confidence</p>
            <p className="text-2xl font-black text-slate-800">
              {data?.average_confidence != null ? formatPercent(data.average_confidence, 0) : '—'}
            </p>
          </div>
        </div>
      </div>

      {/* Chart + Recent List */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-6">
          <h3 className="text-base font-extrabold text-slate-800 mb-1">🌈 Mood Mix</h3>
          <p className="text-xs font-semibold text-slate-400 mb-3">Your detected emotions so far</p>
          <EmotionDistributionPie data={data?.emotion_distribution || []} />
        </div>

        <div className="card-surface p-6 flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-base font-extrabold text-slate-800">🕒 Recent Moods</h3>
            <button
              onClick={() => navigate('/reports')}
              className="text-xs font-extrabold text-violet-600 hover:underline"
            >
              See all &rarr;
            </button>
          </div>

          {!data || data.recent_analyses.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center py-8">
              <div className="text-5xl mb-2">🐣</div>
              <p className="text-sm font-bold text-slate-700">No recordings yet!</p>
              <p className="text-xs text-slate-400 mt-1">
                Try clicking <strong>🎙️ Speak Now</strong> or <strong>💬 Type Text</strong> above.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {data.recent_analyses.slice(0, 5).map((item) => (
                <button
                  key={item.id}
                  onClick={async () => {
                    await loadFromHistoryId(item.id);
                    navigate('/hybrid');
                  }}
                  className="w-full text-left rounded-2xl border border-purple-50 bg-purple-50/40 hover:bg-purple-50 p-3.5 flex items-center justify-between gap-3 transition"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-extrabold text-slate-800 truncate">{item.filename}</p>
                    <p className="text-[11px] text-slate-500 truncate mt-0.5">
                      {item.transcript || 'No speech text'}
                    </p>
                    <p className="text-[10px] text-slate-400 mt-0.5">{formatDate(item.created_at)}</p>
                  </div>
                  <EmotionBadge
                    emotion={item.hybrid_emotion || item.text_emotion}
                    confidence={item.hybrid_confidence ?? item.text_confidence}
                  />
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
