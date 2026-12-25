import React, { createContext, useCallback, useContext, useState } from 'react';
import {
  audioService,
  emotionService,
  historyService,
  transcriptionService,
} from '../services/api';
import type {
  AudioEmotionResponse,
  AudioFile,
  HistoryDetail,
  HybridEmotionResponse,
  TextEmotionResponse,
  Transcription,
} from '../types';

export interface ActiveAnalysis {
  audio?: AudioFile | null;
  transcription?: Transcription | null;
  audioEmotion?: AudioEmotionResponse | null;
  textEmotion?: TextEmotionResponse | null;
  hybrid?: HybridEmotionResponse | null;
}

interface AnalysisContextValue {
  active: ActiveAnalysis;
  setActive: React.Dispatch<React.SetStateAction<ActiveAnalysis>>;
  runFullPipeline: (
    file: File,
    source: 'upload' | 'recording',
    language?: string | null,
    onProgress?: (stage: string, pct?: number) => void,
  ) => Promise<ActiveAnalysis>;
  loadFromHistoryId: (id: string) => Promise<HistoryDetail>;
  clearActive: () => void;
}

const AnalysisContext = createContext<AnalysisContextValue | undefined>(undefined);

export const AnalysisProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [active, setActive] = useState<ActiveAnalysis>({});

  const runFullPipeline = useCallback(
    async (
      file: File,
      source: 'upload' | 'recording',
      language?: string | null,
      onProgress?: (stage: string, pct?: number) => void,
    ): Promise<ActiveAnalysis> => {
      onProgress?.('Uploading audio securely...', 5);
      const audio =
        source === 'recording'
          ? await audioService.uploadRecording(file, (p) => onProgress?.('Uploading recording...', p))
          : await audioService.upload(file, (p) => onProgress?.('Uploading audio...', p));

      onProgress?.('Transcribing speech with OpenAI Whisper...', 100);
      const transcription = await transcriptionService.analyze(audio.id, language || null);

      onProgress?.('Finding mood with Python NLP & AI... ✨', 100);
      const hybrid = await emotionService.analyzeHybrid({
        audio_id: audio.id,
        transcription_id: transcription.id,
        text: transcription.transcript,
        language: transcription.language || language || 'auto',
        english_translation: transcription.english_translation || null,
      });

      const audioEmotion: AudioEmotionResponse = {
        ...hybrid.audio_result,
        audio_id: audio.id,
        transcription_id: transcription.id,
        prediction_id: hybrid.prediction_id,
        acoustic_features: hybrid.acoustic_features || {},
      };

      const textEmotion: TextEmotionResponse = {
        ...hybrid.text_result,
        transcription_id: transcription.id,
        prediction_id: hybrid.prediction_id,
        text_stats: (hybrid.text_stats as TextEmotionResponse['text_stats']) || {
          character_count: 0,
          word_count: 0,
          unique_words: 0,
          sentence_count: 0,
          lexical_diversity: 0,
          avg_word_length: 0,
          avg_sentence_length: 0,
          exclamation_count: 0,
          question_count: 0,
          uppercase_word_count: 0,
        },
        emotional_keywords: hybrid.emotional_keywords || [],
      };

      const next: ActiveAnalysis = { audio, transcription, audioEmotion, textEmotion, hybrid };
      setActive(next);
      return next;
    },
    [],
  );

  const loadFromHistoryId = useCallback(async (id: string) => {
    const detail = await historyService.detail(id);
    const audio: AudioFile = {
      id: detail.audio_id,
      user_id: '',
      filename: detail.filename,
      source: (detail.source as 'upload' | 'recording') || 'upload',
      duration: detail.duration,
      file_size: 0,
      format: detail.format,
      quality_score: detail.quality_score,
      quality_label: detail.quality_label,
      created_at: detail.created_at,
    };
    const transcription: Transcription = {
      id: detail.transcription_id,
      audio_id: detail.audio_id,
      transcript: detail.transcript,
      language: detail.language,
      confidence: detail.transcription_confidence,
      model_name: detail.model_name,
      processing_time: detail.processing_time,
      is_edited: detail.is_edited,
      created_at: detail.created_at,
      status: 'completed',
    };
    const audioEmotion: AudioEmotionResponse = {
      audio_id: detail.audio_id,
      transcription_id: detail.transcription_id,
      prediction_id: detail.prediction_id,
      status: (detail.audio_status as AudioEmotionResponse['status']) || 'model_not_configured',
      predicted_emotion: detail.audio_emotion,
      confidence: detail.audio_confidence,
      probabilities: detail.probabilities?.audio || {},
      model_name: 'Acoustic Emotion Classifier',
      model_version: detail.model_version,
      processing_time: 0,
      metadata: {},
      acoustic_features: detail.acoustic_features || {},
    };
    const textEmotion: TextEmotionResponse = {
      transcription_id: detail.transcription_id,
      prediction_id: detail.prediction_id,
      status: (detail.text_status as TextEmotionResponse['status']) || 'unavailable',
      predicted_emotion: detail.text_emotion,
      confidence: detail.text_confidence,
      probabilities: detail.probabilities?.text || {},
      model_name: detail.text_analysis?.model_name || 'j-hartmann/emotion-english-distilroberta-base',
      model_version: detail.model_version,
      processing_time: 0,
      metadata: detail.text_analysis?.metadata || {},
      text_stats: detail.text_analysis?.text_stats || {
        character_count: 0,
        word_count: 0,
        unique_words: 0,
        sentence_count: 0,
        lexical_diversity: 0,
        avg_word_length: 0,
        avg_sentence_length: 0,
        exclamation_count: 0,
        question_count: 0,
        uppercase_word_count: 0,
      },
      emotional_keywords: detail.text_analysis?.emotional_keywords || [],
    };
    const hybrid: HybridEmotionResponse = {
      prediction_id: detail.prediction_id,
      transcription_id: detail.transcription_id,
      audio_id: detail.audio_id,
      status: (detail.hybrid_status as HybridEmotionResponse['status']) || 'unavailable',
      hybrid_emotion: detail.hybrid_emotion,
      hybrid_confidence: detail.hybrid_confidence,
      hybrid_probabilities: detail.probabilities?.hybrid || {},
      audio_result: audioEmotion,
      text_result: textEmotion,
      agreement: detail.fusion_details?.agreement,
      prediction_difference: detail.fusion_details?.prediction_difference || {},
      fusion_method: detail.fusion_details?.fusion_method || 'none_available',
      explanation: detail.fusion_details?.explanation || '',
      limitations: detail.fusion_details?.limitations || [],
      model_version: detail.model_version,
      processing_time: detail.processing_time,
      acoustic_features: detail.acoustic_features || {},
      text_stats: detail.text_analysis?.text_stats || {},
      emotional_keywords: detail.text_analysis?.emotional_keywords || [],
    };
    setActive({ audio, transcription, audioEmotion, textEmotion, hybrid });
    return detail;
  }, []);

  const clearActive = useCallback(() => setActive({}), []);

  return (
    <AnalysisContext.Provider value={{ active, setActive, runFullPipeline, loadFromHistoryId, clearActive }}>
      {children}
    </AnalysisContext.Provider>
  );
};

export function useAnalysis() {
  const ctx = useContext(AnalysisContext);
  if (!ctx) throw new Error('useAnalysis must be used within AnalysisProvider');
  return ctx;
}
