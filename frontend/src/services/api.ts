import type {
  AdminMetrics,
  AudioEmotionResponse,
  AudioFile,
  DashboardAnalytics,
  HistoryDetail,
  HistoryItem,
  HybridEmotionResponse,
  ModelInfo,
  TextEmotionResponse,
  TokenResponse,
  Transcription,
  User,
} from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';
const ACCESS_KEY = 'voxsense_access_token';
const REFRESH_KEY = 'voxsense_refresh_token';

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY);
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

let refreshPromise: Promise<boolean> | null = null;

async function tryRefreshToken(): Promise<boolean> {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refresh }),
        });
        if (!res.ok) {
          clearTokens();
          return false;
        }
        const data: TokenResponse = await res.json();
        setTokens(data.access_token, data.refresh_token);
        return true;
      } catch {
        return false;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retryOn401 = true,
): Promise<T> {
  const headers = new Headers(options.headers || {});
  const token = getAccessToken();
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (res.status === 401 && retryOn401 && !path.startsWith('/auth/login') && !path.startsWith('/auth/refresh')) {
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      return apiRequest<T>(path, options, false);
    }
  }

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data.errors && Array.isArray(data.errors) && data.errors.length > 0) {
        msg = data.errors.map((e: { field: string; message: string }) => `${e.field}: ${e.message}`).join(' • ');
      } else if (data.detail) {
        msg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(msg, res.status);
  }

  return res.json() as Promise<T>;
}

export async function fetchAuthorizedBlob(path: string): Promise<Blob> {
  const token = getAccessToken();
  const headers = new Headers();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const res = await fetch(`${API_BASE}${path}`, { headers });
  if (!res.ok) {
    throw new ApiError(`Download failed (${res.status})`, res.status);
  }
  return res.blob();
}

function uploadWithProgress(
  path: string,
  file: File,
  onProgress?: (pct: number) => void,
): Promise<AudioFile> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE}${path}`, true);
    const token = getAccessToken();
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && onProgress) {
        onProgress(Math.round((evt.loaded / evt.total) * 100));
      }
    };
    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText || '{}');
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data as AudioFile);
        } else {
          reject(new ApiError(data.detail || `Upload failed (${xhr.status})`, xhr.status));
        }
      } catch {
        reject(new ApiError(`Upload failed (${xhr.status})`, xhr.status));
      }
    };
    xhr.onerror = () => reject(new ApiError('Network error during audio upload.', 0));

    const form = new FormData();
    form.append('file', file);
    xhr.send(form);
  });
}

export const authService = {
  me: () => apiRequest<User>('/auth/me'),
};

export const audioService = {
  upload: (file: File, onProgress?: (pct: number) => void) =>
    uploadWithProgress('/audio/upload', file, onProgress),
  uploadRecording: (file: File, onProgress?: (pct: number) => void) =>
    uploadWithProgress('/audio/recording', file, onProgress),
  get: (audioId: string) => apiRequest<AudioFile>(`/audio/${audioId}`),
  streamBlob: (audioId: string) => fetchAuthorizedBlob(`/audio/${audioId}/stream`),
  remove: (audioId: string) => apiRequest<{ message: string }>(`/audio/${audioId}`, { method: 'DELETE' }),
};

export const transcriptionService = {
  analyze: (audio_id: string, language?: string | null) =>
    apiRequest<Transcription>('/transcription/analyze', {
      method: 'POST',
      body: JSON.stringify({ audio_id, language: language || null }),
    }),
  get: (id: string) => apiRequest<Transcription>(`/transcription/${id}`),
  update: (id: string, transcript: string) =>
    apiRequest<Transcription>(`/transcription/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ transcript }),
    }),
};

export const emotionService = {
  analyzeAudio: (audio_id: string, transcription_id?: string | null) =>
    apiRequest<AudioEmotionResponse>('/emotion/audio', {
      method: 'POST',
      body: JSON.stringify({ audio_id, transcription_id: transcription_id || null }),
    }),
  analyzeText: (
    text: string,
    transcription_id?: string | null,
    language = 'auto',
    english_translation?: string | null,
  ) =>
    apiRequest<TextEmotionResponse>('/emotion/text', {
      method: 'POST',
      body: JSON.stringify({
        text,
        transcription_id: transcription_id || null,
        language,
        english_translation: english_translation || null,
      }),
    }),
  analyzeHybrid: (payload: {
    audio_id?: string | null;
    transcription_id?: string | null;
    text?: string | null;
    language?: string | null;
    english_translation?: string | null;
  }) =>
    apiRequest<HybridEmotionResponse>('/emotion/hybrid', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};

export const nlpService = {
  languages: () =>
    apiRequest<{
      languages: Array<{ code: string; name: string; native: string; flag: string }>;
      emotions: Array<{ label: string; emoji: string }>;
    }>('/nlp/languages'),
  analyze: (text: string, language = 'auto') =>
    apiRequest<{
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
    }>('/nlp/analyze', { method: 'POST', body: JSON.stringify({ text, language }) }),
};

export const analyticsService = {
  dashboard: (days = 30) => apiRequest<DashboardAnalytics>(`/analytics/dashboard?days=${days}`),
};

export const historyService = {
  list: (params: {
    search?: string;
    emotion?: string;
    date_from?: string;
    date_to?: string;
    page?: number;
    page_size?: number;
    scope_all?: boolean;
  }) => {
    const q = new URLSearchParams();
    if (params.search) q.set('search', params.search);
    if (params.emotion && params.emotion !== 'all') q.set('emotion', params.emotion);
    if (params.date_from) q.set('date_from', new Date(params.date_from).toISOString());
    if (params.date_to) q.set('date_to', new Date(params.date_to + 'T23:59:59').toISOString());
    q.set('page', String(params.page || 1));
    q.set('page_size', String(params.page_size || 15));
    if (params.scope_all) q.set('scope_all', 'true');
    return apiRequest<{ items: HistoryItem[]; total: number; page: number; page_size: number }>(
      `/history?${q.toString()}`,
    );
  },
  detail: (id: string) => apiRequest<HistoryDetail>(`/history/${id}`),
  remove: (id: string) => apiRequest<{ message: string }>(`/history/${id}`, { method: 'DELETE' }),
};

export const reportService = {
  downloadCsv: async (params: { emotion?: string; date_from?: string; date_to?: string }) => {
    const q = new URLSearchParams();
    if (params.emotion && params.emotion !== 'all') q.set('emotion', params.emotion);
    if (params.date_from) q.set('date_from', new Date(params.date_from).toISOString());
    if (params.date_to) q.set('date_to', new Date(params.date_to + 'T23:59:59').toISOString());
    return fetchAuthorizedBlob(`/reports/csv?${q.toString()}`);
  },
  downloadPdf: async (params: { emotion?: string; date_from?: string; date_to?: string }) => {
    const q = new URLSearchParams();
    if (params.emotion && params.emotion !== 'all') q.set('emotion', params.emotion);
    if (params.date_from) q.set('date_from', new Date(params.date_from).toISOString());
    if (params.date_to) q.set('date_to', new Date(params.date_to + 'T23:59:59').toISOString());
    return fetchAuthorizedBlob(`/reports/pdf?${q.toString()}`);
  },
};

export const adminService = {
  users: () => apiRequest<User[]>('/admin/users'),
  updateUser: (userId: string, payload: { role: 'user' | 'admin'; is_active?: boolean }) =>
    apiRequest<User>(`/admin/users/${userId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  metrics: () => apiRequest<AdminMetrics>('/admin/metrics'),
  models: () => apiRequest<ModelInfo[]>('/admin/models'),
};
