import React, { useState } from 'react';
import { Loader2 } from 'lucide-react';
import { useAnalysis } from '../hooks/useAnalysisContext';
import { useToast } from '../hooks/useToast';
import { nlpService } from '../services/api';
import {
  QUICK_TEXT_SAMPLES,
  SUPPORTED_LANGUAGES,
  getEmotionMeta,
} from '../utils/emotions';
import { formatPercent } from '../utils/format';

interface NlpResult {
  status: string;
  predicted_emotion: string;
  emoji: string;
  confidence: number;
  language: string;
  language_name: string;
  flag: string;
  method: string;
  model_name: string;
  processing_time: number;
  probabilities: Array<{ emotion: string; emoji: string; score: number }>;
  emotional_keywords: Array<{ word: string; emotion: string; emoji: string; count: number; source: string }>;
  nlp_stats: Record<string, unknown>;
  note?: string | null;
}

export const TextEmotionPage: React.FC = () => {
  const { active } = useAnalysis();
  const { showToast } = useToast();
  const [textInput, setTextInput] = useState(active.transcription?.transcript || '');
  const [language, setLanguage] = useState<'auto' | 'en' | 'hi' | 'gu'>('auto');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<NlpResult | null>(null);

  const runAnalyze = async (customText?: string, customLang?: 'auto' | 'en' | 'hi' | 'gu') => {
    const txt = (customText ?? textInput).trim();
    const lng = customLang ?? language;
    if (!txt) {
      showToast('Please type a sentence first! 💬', 'error');
      return;
    }
    setBusy(true);
    try {
      const res = await nlpService.analyze(txt, lng);
      setResult(res);
      showToast(`${res.emoji} Detected ${res.predicted_emotion} (${res.flag} ${res.language_name})`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'NLP API error', 'error');
    } finally {
      setBusy(false);
    }
  };

  const meta = result ? getEmotionMeta(result.predicted_emotion) : null;
  const tokens = (result?.nlp_stats?.tokens as string[] | undefined) || [];
  const filteredKeywords = (result?.nlp_stats?.keywords as string[] | undefined) || [];

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-2xl font-black text-slate-800">💬 Text Mood Checker</h2>
        <p className="text-sm font-semibold text-slate-500 mt-1">
          Works with <strong>English 🇬🇧</strong>, <strong>हिन्दी 🇮🇳</strong>, and <strong>ગુજરાતી 🇮🇳</strong> (plus Hinglish &amp; Roman Gujarati!) using Python NLP.
        </p>
      </div>

      {/* Cute Input Card */}
      <div className="card-surface p-6 space-y-4">
        {/* Language Pills */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-extrabold text-slate-500 mr-1">Language:</span>
          {SUPPORTED_LANGUAGES.map((l) => (
            <button
              key={l.code}
              type="button"
              onClick={() => setLanguage(l.code)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-extrabold transition ${
                language === l.code
                  ? 'bg-gradient-to-r from-violet-500 to-pink-500 text-white shadow-sm'
                  : 'bg-purple-50 text-violet-700 hover:bg-purple-100'
              }`}
            >
              {l.flag} {l.native}
            </button>
          ))}
        </div>

        <textarea
          rows={4}
          value={textInput}
          onChange={(e) => setTextInput(e.target.value)}
          placeholder="Type anything in English, हिन्दी, or ગુજરાતી... 😊"
          className="input-field text-base leading-relaxed"
        />

        {/* Quick-try Samples */}
        <div className="space-y-2">
          <p className="text-[11px] font-extrabold uppercase tracking-wide text-slate-400">
            ✨ Tap to try a cute example:
          </p>
          <div className="flex flex-wrap gap-2">
            {QUICK_TEXT_SAMPLES.map((s) => (
              <button
                key={s.label}
                type="button"
                onClick={() => {
                  setTextInput(s.text);
                  setLanguage(s.lang);
                  runAnalyze(s.text, s.lang);
                }}
                className="rounded-full border border-purple-100 bg-purple-50/70 hover:bg-purple-100 px-3 py-1 text-xs font-bold text-violet-700 transition"
              >
                {s.flag} {s.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex justify-end pt-1">
          <button onClick={() => runAnalyze()} disabled={busy} className="btn-primary px-7 text-sm">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <span>🔮</span>}
            {busy ? 'Checking Mood...' : 'Detect Mood'}
          </button>
        </div>
      </div>

      {/* Big Cute Result */}
      {result && meta && (
        <div className="space-y-5">
          <div className={`rounded-3xl border-2 ${meta.border} ${meta.bg} p-6 flex flex-col sm:flex-row items-center gap-6 text-center sm:text-left`}>
            <div className="text-7xl select-none drop-shadow-sm">{result.emoji}</div>
            <div className="flex-1 space-y-1">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-white/80 px-3 py-0.5 text-xs font-extrabold text-slate-700">
                {result.flag} {result.language_name} &bull; {result.method === 'distilroberta_transformer' ? 'AI Transformer 🤖' : 'Python NLP Lexicon 🐍'}
              </div>
              <h3 className={`text-3xl font-black ${meta.text}`}>
                {result.predicted_emotion} — {formatPercent(result.confidence, 0)}
              </h3>
              <p className="text-sm font-bold text-slate-600">{meta.cuteTip}</p>
              <p className="text-[11px] font-semibold text-slate-500">
                Model: {result.model_name} &bull; {result.processing_time.toFixed(3)}s
              </p>
            </div>
          </div>

          {result.note && (
            <div className="rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-bold text-amber-800">
              💡 {result.note}
            </div>
          )}

          {/* 6 Cute Emoji Probability Bars */}
          <div className="card-surface p-6 space-y-3">
            <h3 className="text-sm font-extrabold text-slate-800">📊 All 6 Mood Scores</h3>
            <div className="space-y-2.5">
              {result.probabilities.map((p) => {
                const pm = getEmotionMeta(p.emotion);
                return (
                  <div key={p.emotion} className="flex items-center gap-3">
                    <span className="w-28 text-sm font-extrabold text-slate-700 flex items-center gap-1.5">
                      <span className="text-lg">{p.emoji}</span>
                      {p.emotion}
                    </span>
                    <div className="flex-1 h-4 rounded-full bg-purple-50 overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all duration-500"
                        style={{
                          width: `${Math.max(2, p.score * 100)}%`,
                          backgroundColor: pm.color,
                        }}
                      />
                    </div>
                    <span className="w-12 text-right text-xs font-extrabold tabular-nums text-slate-600">
                      {(p.score * 100).toFixed(0)}%
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Python NLP Breakdown */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="card-surface p-5 space-y-3">
              <h3 className="text-sm font-extrabold text-slate-800">🎯 Mood Words Found</h3>
              <div className="flex flex-wrap gap-2">
                {result.emotional_keywords.length === 0 ? (
                  <p className="text-xs font-semibold text-slate-400">
                    No single keyword matched — mood came from sentence context!
                  </p>
                ) : (
                  result.emotional_keywords.map((kw, i) => (
                    <span
                      key={`${kw.word}-${i}`}
                      className="inline-flex items-center gap-1.5 rounded-full border border-purple-200 bg-purple-50 px-3 py-1 text-xs font-extrabold text-violet-800"
                    >
                      <span>{kw.emoji}</span>
                      <span>{kw.word}</span>
                      <span className="opacity-60">({kw.emotion})</span>
                    </span>
                  ))
                )}
              </div>
            </div>

            <div className="card-surface p-5 space-y-3">
              <h3 className="text-sm font-extrabold text-slate-800">🐍 Python NLP Tokens</h3>
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-2xl bg-purple-50 p-2.5">
                  <p className="text-[10px] font-bold text-slate-500">Words</p>
                  <p className="text-lg font-black text-violet-700">{String(result.nlp_stats.word_count ?? 0)}</p>
                </div>
                <div className="rounded-2xl bg-pink-50 p-2.5">
                  <p className="text-[10px] font-bold text-slate-500">Sentences</p>
                  <p className="text-lg font-black text-pink-700">{String(result.nlp_stats.sentence_count ?? 0)}</p>
                </div>
                <div className="rounded-2xl bg-sky-50 p-2.5">
                  <p className="text-[10px] font-bold text-slate-500">Unique</p>
                  <p className="text-lg font-black text-sky-700">{String(result.nlp_stats.unique_words ?? 0)}</p>
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {(filteredKeywords.length > 0 ? filteredKeywords : tokens).slice(0, 14).map((tok, i) => (
                  <span key={`${tok}-${i}`} className="rounded-xl bg-slate-100 px-2.5 py-0.5 text-[11px] font-bold text-slate-600">
                    {tok}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
