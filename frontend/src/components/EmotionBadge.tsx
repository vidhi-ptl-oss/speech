import React from 'react';
import { getEmotionMeta } from '../utils/emotions';

export const EmotionIcon: React.FC<{ emotion?: string | null; className?: string }> = ({
  emotion,
  className = 'text-base leading-none',
}) => <span className={className} role="img" aria-label={emotion || 'emotion'}>{getEmotionMeta(emotion).emoji}</span>;

export const EmotionBadge: React.FC<{ emotion?: string | null; confidence?: number | null }> = ({
  emotion,
  confidence,
}) => {
  if (!emotion) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-bold text-slate-400">
        ❔ N/A
      </span>
    );
  }
  const meta = getEmotionMeta(emotion);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${meta.bg} ${meta.border} ${meta.text}`}
    >
      <span className="text-sm leading-none" role="img" aria-label={emotion}>{meta.emoji}</span>
      <span>{emotion}</span>
      {confidence != null && <span className="opacity-75">{(confidence * 100).toFixed(0)}%</span>}
    </span>
  );
};
