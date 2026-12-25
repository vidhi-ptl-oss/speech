import React from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { EMOTION_CLASSES, getEmotionMeta } from '../utils/emotions';
import type { AcousticFeatures } from '../types';

export const EmotionDistributionPie: React.FC<{ data: Array<{ emotion: string; count: number }> }> = ({
  data,
}) => {
  const nonZero = data.filter((d) => d.count > 0);
  if (nonZero.length === 0) {
    return <p className="text-sm text-slate-400 py-16 text-center">No emotion predictions recorded yet.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={260}>
      <PieChart>
        <Pie
          data={nonZero}
          dataKey="count"
          nameKey="emotion"
          cx="50%"
          cy="50%"
          innerRadius={56}
          outerRadius={92}
          paddingAngle={3}
        >
          {nonZero.map((entry) => (
            <Cell key={entry.emotion} fill={getEmotionMeta(entry.emotion).color} />
          ))}
        </Pie>
        <Tooltip />
        <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
      </PieChart>
    </ResponsiveContainer>
  );
};

export const WeeklyActivityBarChart: React.FC<{
  data: Array<{ date: string; label?: string; count: number }>;
}> = ({ data }) => (
  <ResponsiveContainer width="100%" height={260}>
    <BarChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
      <XAxis dataKey="label" tick={{ fontSize: 12, fill: '#64748B' }} axisLine={false} tickLine={false} />
      <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748B' }} axisLine={false} tickLine={false} />
      <Tooltip cursor={{ fill: '#F1F5F9' }} />
      <Bar dataKey="count" name="Sessions" fill="#7C3AED" radius={[6, 6, 0, 0]} maxBarSize={42} />
    </BarChart>
  </ResponsiveContainer>
);

export const MonthlyTrendsChart: React.FC<{ data: Array<Record<string, string | number>> }> = ({
  data,
}) => {
  if (!data || data.length === 0) {
    return <p className="text-sm text-slate-400 py-14 text-center">Monthly trends appear once analyses are saved.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={260}>
      <AreaChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
        <defs>
          <linearGradient id="trendGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#2563EB" stopOpacity={0.28} />
            <stop offset="95%" stopColor="#2563EB" stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
        <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <Tooltip />
        <Area type="monotone" dataKey="count" name="Total Analyses" stroke="#2563EB" strokeWidth={2.5} fill="url(#trendGrad)" />
      </AreaChart>
    </ResponsiveContainer>
  );
};

export const ProbabilityBarChart: React.FC<{
  probabilities: Record<string, number>;
  height?: number;
}> = ({ probabilities, height = 260 }) => {
  const rows = EMOTION_CLASSES.map((e) => ({
    emotion: e,
    probability: Number(((probabilities?.[e] || 0) * 100).toFixed(2)),
  }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
        <XAxis dataKey="emotion" tick={{ fontSize: 12, fill: '#475569' }} axisLine={false} tickLine={false} />
        <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <Tooltip formatter={(val: number) => [`${val.toFixed(1)}%`, 'Probability']} />
        <Bar dataKey="probability" radius={[6, 6, 0, 0]} maxBarSize={48}>
          {rows.map((r) => (
            <Cell key={r.emotion} fill={getEmotionMeta(r.emotion).color} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
};

export const ModalityComparisonChart: React.FC<{
  audioProbs: Record<string, number>;
  textProbs: Record<string, number>;
  hybridProbs: Record<string, number>;
}> = ({ audioProbs, textProbs, hybridProbs }) => {
  const rows = EMOTION_CLASSES.map((e) => ({
    emotion: e,
    Audio: Number(((audioProbs?.[e] || 0) * 100).toFixed(1)),
    Text: Number(((textProbs?.[e] || 0) * 100).toFixed(1)),
    Hybrid: Number(((hybridProbs?.[e] || 0) * 100).toFixed(1)),
  }));
  return (
    <ResponsiveContainer width="100%" height={290}>
      <BarChart data={rows} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
        <XAxis dataKey="emotion" tick={{ fontSize: 12, fill: '#475569' }} axisLine={false} tickLine={false} />
        <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <Tooltip formatter={(val: number) => `${val.toFixed(1)}%`} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="Audio" fill="#2563EB" radius={[4, 4, 0, 0]} />
        <Bar dataKey="Text" fill="#7C3AED" radius={[4, 4, 0, 0]} />
        <Bar dataKey="Hybrid" fill="#0F172A" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
};

export const MelSpectrogramHeatmap: React.FC<{ matrix?: number[][] }> = ({ matrix }) => {
  if (!matrix || matrix.length === 0) {
    return <p className="text-xs text-slate-400 py-8 text-center">No Mel spectrogram available.</p>;
  }
  const flat = matrix.flat();
  const minVal = Math.min(...flat);
  const maxVal = Math.max(...flat);
  const span = Math.max(1e-5, maxVal - minVal);

  const colorFor = (v: number) => {
    const t = (v - minVal) / span; // 0 -> dark navy, 0.5 -> violet, 1 -> bright amber/yellow
    if (t < 0.35) {
      const k = t / 0.35;
      return `rgb(${Math.round(15 + k * 60)}, ${Math.round(23 + k * 25)}, ${Math.round(42 + k * 110)})`;
    }
    if (t < 0.7) {
      const k = (t - 0.35) / 0.35;
      return `rgb(${Math.round(75 + k * 125)}, ${Math.round(48 + k * 35)}, ${Math.round(152 + k * 20)})`;
    }
    const k = (t - 0.7) / 0.3;
    return `rgb(${Math.round(200 + k * 50)}, ${Math.round(83 + k * 140)}, ${Math.round(172 - k * 110)})`;
  };

  return (
    <div className="overflow-x-auto">
      <div className="flex flex-col gap-0.5 min-w-[320px]">
        {[...matrix].reverse().map((row, rIdx) => (
          <div key={rIdx} className="flex gap-0.5">
            {row.map((val, cIdx) => (
              <div
                key={cIdx}
                className="h-2.5 flex-1 rounded-[1px]"
                style={{ backgroundColor: colorFor(val) }}
                title={`Band ${matrix.length - rIdx}, Frame ${cIdx + 1}: ${val.toFixed(1)} dB`}
              />
            ))}
          </div>
        ))}
      </div>
      <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
        <span>Time &rarr;</span>
        <span>{minVal.toFixed(0)} dB to {maxVal.toFixed(0)} dB</span>
      </div>
    </div>
  );
};

export const AcousticMfccChart: React.FC<{ features?: AcousticFeatures }> = ({ features }) => {
  const mean = features?.mfcc?.mean || [];
  const data = mean.map((v, i) => ({ coef: `MFCC ${i + 1}`, value: Number(v.toFixed(2)) }));
  if (data.length === 0) return null;
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
        <XAxis dataKey="coef" tick={{ fontSize: 10, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <Tooltip />
        <Bar dataKey="value" name="Mean" fill="#2563EB" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
};

export const AcousticChromaChart: React.FC<{ features?: AcousticFeatures }> = ({ features }) => {
  const labels = features?.chroma?.labels || [];
  const mean = features?.chroma?.mean || [];
  const data = labels.map((lbl, i) => ({ note: lbl, value: Number((mean[i] || 0).toFixed(3)) }));
  if (data.length === 0) return null;
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
        <XAxis dataKey="note" tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <Tooltip />
        <Bar dataKey="value" name="Energy" fill="#7C3AED" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
};
