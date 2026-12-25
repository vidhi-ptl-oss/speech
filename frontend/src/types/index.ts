export type EmotionLabel = 'Happy' | 'Sad' | 'Angry' | 'Neutral' | 'Fear' | 'Surprise';

export type ModelRunStatus = 'completed' | 'model_not_configured' | 'unavailable' | 'error' | 'partial';

export interface User {
  id: string;
  full_name: string;
  email: string;
  role: 'user' | 'admin';
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface AudioFile {
  id: string;
  user_id: string;
  filename: string;
  source: 'upload' | 'recording';
  duration: number;
  file_size: number;
  format: string;
  sample_rate?: number | null;
  quality_score?: number | null;
  quality_label?: string | null;
  created_at: string;
}

export interface Transcription {
  id: string;
  audio_id: string;
  transcript: string;
  english_translation?: string | null;
  language?: string | null;
  confidence?: number | null;
  model_name: string;
  processing_time: number;
  is_edited: boolean;
  created_at: string;
  status: string;
  message?: string | null;
}

export interface AcousticFeatures {
  schema_version?: string;
  dsp_backend?: string;
  sample_rate?: number;
  duration?: number;
  mfcc?: { n_mfcc: number; mean: number[]; std: number[] };
  chroma?: { labels: string[]; mean: number[]; std: number[] };
  mel_spectrogram?: { n_mels: number; band_mean_db: number[]; heatmap: number[][] };
  zero_crossing_rate?: { mean: number; std: number; series: number[] };
  rms_energy?: { mean: number; std: number; max: number; series: number[] };
  spectral_centroid?: { mean_hz: number; std_hz: number; series: number[] };
  spectral_bandwidth?: { mean_hz: number; std_hz: number };
  pitch_f0?: { mean_hz: number; std_hz: number; min_hz: number; max_hz: number; voiced_ratio: number };
  speech_rate?: { syllables_per_sec: number; estimated_wpm: number; peak_count: number };
}

export interface TextStats {
  character_count: number;
  word_count: number;
  unique_words: number;
  sentence_count: number;
  lexical_diversity: number;
  avg_word_length: number;
  avg_sentence_length: number;
  exclamation_count: number;
  question_count: number;
  uppercase_word_count: number;
  tokens?: string[];
  keywords?: string[];
  language?: string;
}

export interface EmotionalKeyword {
  word: string;
  emotion: EmotionLabel | string;
  emoji?: string;
  count: number;
  source: string;
}

export interface EmotionPredictionResult {
  status: ModelRunStatus;
  predicted_emotion?: EmotionLabel | string | null;
  confidence?: number | null;
  probabilities: Record<string, number>;
  model_name: string;
  model_version: string;
  processing_time: number;
  message?: string | null;
  metadata: Record<string, unknown>;
}

export interface AudioEmotionResponse extends EmotionPredictionResult {
  audio_id: string;
  transcription_id?: string | null;
  prediction_id?: string | null;
  acoustic_features: AcousticFeatures;
}

export interface TextEmotionResponse extends EmotionPredictionResult {
  transcription_id?: string | null;
  prediction_id?: string | null;
  text_stats: TextStats;
  emotional_keywords: EmotionalKeyword[];
}

export interface HybridEmotionResponse {
  prediction_id?: string | null;
  transcription_id?: string | null;
  audio_id?: string | null;
  status: ModelRunStatus;
  hybrid_emotion?: EmotionLabel | string | null;
  hybrid_confidence?: number | null;
  hybrid_probabilities: Record<string, number>;
  audio_result: EmotionPredictionResult;
  text_result: EmotionPredictionResult;
  agreement?: boolean | null;
  prediction_difference: Record<string, number>;
  fusion_method: string;
  explanation: string;
  limitations: string[];
  model_version: string;
  processing_time: number;
  acoustic_features: AcousticFeatures;
  text_stats: Partial<TextStats>;
  emotional_keywords: EmotionalKeyword[];
}

export interface HistoryItem {
  id: string;
  audio_id: string;
  transcription_id: string;
  prediction_id?: string | null;
  filename: string;
  source: string;
  duration: number;
  format: string;
  transcript: string;
  language?: string | null;
  audio_emotion?: string | null;
  text_emotion?: string | null;
  hybrid_emotion?: string | null;
  audio_confidence?: number | null;
  text_confidence?: number | null;
  hybrid_confidence?: number | null;
  audio_status?: string | null;
  text_status?: string | null;
  hybrid_status?: string | null;
  processing_time: number;
  created_at: string;
}

export interface HistoryDetail extends HistoryItem {
  probabilities: {
    audio?: Record<string, number>;
    text?: Record<string, number>;
    hybrid?: Record<string, number>;
  };
  acoustic_features: AcousticFeatures;
  text_analysis: {
    text_stats?: TextStats;
    emotional_keywords?: EmotionalKeyword[];
    metadata?: Record<string, unknown>;
    model_name?: string;
  };
  fusion_details: {
    agreement?: boolean | null;
    prediction_difference?: Record<string, number>;
    fusion_method?: string;
    effective_weights?: Record<string, number>;
    explanation?: string;
    limitations?: string[];
  };
  model_name: string;
  model_version: string;
  transcription_confidence?: number | null;
  is_edited: boolean;
  quality_score?: number | null;
  quality_label?: string | null;
}

export interface ModelInfo {
  id: string;
  name: string;
  modality: string;
  status: string;
  loaded: boolean;
  model_version: string;
  metrics?: Record<string, unknown> | null;
  notes?: string | null;
}

export interface DashboardAnalytics {
  total_recordings: number;
  total_analyzed_sessions: number;
  most_detected_emotion?: string | null;
  average_confidence?: number | null;
  emotion_distribution: Array<{ emotion: string; count: number }>;
  weekly_activity: Array<{ date: string; label?: string; count: number }>;
  monthly_trends: Array<Record<string, string | number>>;
  recent_analyses: HistoryItem[];
  model_status: {
    whisper: ModelInfo;
    text_emotion: ModelInfo;
    audio_emotion: ModelInfo;
  };
}

export interface AdminMetrics {
  total_users: number;
  active_users: number;
  admin_users: number;
  total_audio_files: number;
  total_transcriptions: number;
  total_predictions: number;
  total_storage_bytes: number;
  emotion_breakdown: Record<string, number>;
  recent_audit_logs: Array<{
    id: string;
    user_id?: string | null;
    action: string;
    resource_type?: string | null;
    resource_id?: string | null;
    details?: string | null;
    ip_address?: string | null;
    timestamp: string;
  }>;
  supported_datasets: Array<{
    id: string;
    name: string;
    full_name: string;
    speakers: string;
    classes: string;
    directory: string;
    present: boolean;
    wav_count: number;
  }>;
}
