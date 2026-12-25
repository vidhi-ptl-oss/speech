import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './hooks/useAuth';
import { ToastProvider } from './hooks/useToast';
import { AnalysisProvider } from './hooks/useAnalysisContext';
import { DashboardLayout } from './layouts/DashboardLayout';
import { DashboardPage } from './pages/DashboardPage';
import { LiveVoicePage } from './pages/LiveVoicePage';
import { AudioUploadPage } from './pages/AudioUploadPage';
import { TranscriptionPage } from './pages/TranscriptionPage';
import { VoiceEmotionPage } from './pages/VoiceEmotionPage';
import { TextEmotionPage } from './pages/TextEmotionPage';
import { HybridEmotionPage } from './pages/HybridEmotionPage';
import { ReportsHistoryAdminPage } from './pages/ReportsHistoryAdminPage';

export const App: React.FC = () => (
  <BrowserRouter>
    <ToastProvider>
      <AuthProvider>
        <AnalysisProvider>
          <Routes>
            <Route path="/" element={<DashboardLayout />}>
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="dashboard" element={<DashboardPage />} />
              <Route path="live" element={<LiveVoicePage />} />
              <Route path="upload" element={<AudioUploadPage />} />
              <Route path="transcription" element={<TranscriptionPage />} />
              <Route path="voice-emotion" element={<VoiceEmotionPage />} />
              <Route path="text-emotion" element={<TextEmotionPage />} />
              <Route path="hybrid" element={<HybridEmotionPage />} />
              <Route path="reports" element={<ReportsHistoryAdminPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </AnalysisProvider>
      </AuthProvider>
    </ToastProvider>
  </BrowserRouter>
);

export default App;
