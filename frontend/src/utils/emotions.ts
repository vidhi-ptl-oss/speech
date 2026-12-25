import type { EmotionLabel } from '../types';

export const EMOTION_CLASSES: EmotionLabel[] = [
  'Happy',
  'Sad',
  'Angry',
  'Neutral',
  'Fear',
  'Surprise',
];

export interface EmotionMeta {
  label: EmotionLabel;
  emoji: string;
  color: string;
  bg: string;
  border: string;
  text: string;
  description: string;
  cuteTip: string;
}

export const EMOTION_META: Record<string, EmotionMeta> = {
  Happy: {
    label: 'Happy',
    emoji: '😊',
    color: '#10B981',
    bg: 'bg-emerald-50',
    border: 'border-emerald-200',
    text: 'text-emerald-700',
    description: 'Positive affect, warmth, enthusiasm, or satisfaction.',
    cuteTip: 'Yay! Good vibes detected!',
  },
  Sad: {
    label: 'Sad',
    emoji: '😢',
    color: '#3B82F6',
    bg: 'bg-sky-50',
    border: 'border-sky-200',
    text: 'text-sky-700',
    description: 'Low valence, disappointment, grief, or melancholy.',
    cuteTip: 'Sending a virtual hug!',
  },
  Angry: {
    label: 'Angry',
    emoji: '😠',
    color: '#EF4444',
    bg: 'bg-rose-50',
    border: 'border-rose-200',
    text: 'text-rose-700',
    description: 'Frustration, irritation, hostility, or outrage.',
    cuteTip: 'Deep breath in and out!',
  },
  Neutral: {
    label: 'Neutral',
    emoji: '😐',
    color: '#8B5CF6',
    bg: 'bg-purple-50',
    border: 'border-purple-200',
    text: 'text-purple-700',
    description: 'Balanced, factual, calm, or low-arousal delivery.',
    cuteTip: 'Nice, calm & balanced tone.',
  },
  Fear: {
    label: 'Fear',
    emoji: '😨',
    color: '#A855F7',
    bg: 'bg-fuchsia-50',
    border: 'border-fuchsia-200',
    text: 'text-fuchsia-700',
    description: 'Anxiety, apprehension, worry, or perceived threat.',
    cuteTip: 'Everything will be okay!',
  },
  Surprise: {
    label: 'Surprise',
    emoji: '😲',
    color: '#F59E0B',
    bg: 'bg-amber-50',
    border: 'border-amber-200',
    text: 'text-amber-700',
    description: 'Astonishment, shock, or unexpected reaction.',
    cuteTip: 'Whoa! That was unexpected!',
  },
};

export interface LanguageOption {
  code: 'auto' | 'en' | 'hi' | 'gu';
  name: string;
  native: string;
  flag: string;
}

export const SUPPORTED_LANGUAGES: LanguageOption[] = [
  { code: 'auto', name: 'Auto', native: 'Auto Detect', flag: '🌐' },
  { code: 'en', name: 'English', native: 'English', flag: '🇬🇧' },
  { code: 'hi', name: 'Hindi', native: 'हिन्दी', flag: '🇮🇳' },
  { code: 'gu', name: 'Gujarati', native: 'ગુજરાતી', flag: '🇮🇳' },
];

export const QUICK_TEXT_SAMPLES: Array<{ lang: 'en' | 'hi' | 'gu'; flag: string; label: string; text: string }> = [
  {
    lang: 'en',
    flag: '🇬🇧',
    label: 'English Happy',
    text: 'I am so happy and excited today! This is the best day ever!',
  },
  {
    lang: 'hi',
    flag: '🇮🇳',
    label: 'हिन्दी खुश',
    text: 'आज मैं बहुत खुश हूँ! यह बहुत शानदार और प्यारा दिन है।',
  },
  {
    lang: 'gu',
    flag: '🇮🇳',
    label: 'ગુજરાતી ખુશ',
    text: 'આજે હું ખૂબ જ ખુશ છું! મને બહુ મજા આવી રહી છે!',
  },
  {
    lang: 'gu',
    flag: '🇮🇳',
    label: 'ગુજરાતી ગુસ્સો',
    text: 'મને બહુ ગુસ્સો આવી રહ્યો છે, આ બિલકુલ ખોટું છે!',
  },
  {
    lang: 'hi',
    flag: '🇮🇳',
    label: 'हिन्दी डर',
    text: 'मुझे बहुत डर लग रहा है और चिंता हो रही है।',
  },
  {
    lang: 'en',
    flag: '🇬🇧',
    label: 'English Surprise',
    text: 'Oh wow! I cannot believe you surprised me like that!',
  },
];

export function getEmotionMeta(label?: string | null): EmotionMeta {
  if (label && EMOTION_META[label]) {
    return EMOTION_META[label];
  }
  return {
    label: 'Neutral',
    emoji: '😐',
    color: '#94A3B8',
    bg: 'bg-slate-50',
    border: 'border-slate-200',
    text: 'text-slate-500',
    description: 'No emotion prediction available.',
    cuteTip: 'Ready to detect mood!',
  };
}

export function getEmotionEmoji(label?: string | null): string {
  return label ? EMOTION_META[label]?.emoji || '🙂' : '❔';
}
