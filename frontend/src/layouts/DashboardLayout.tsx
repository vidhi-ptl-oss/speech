import React, { useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { useAnalysis } from '../hooks/useAnalysisContext';
import { getEmotionEmoji } from '../utils/emotions';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Home', emoji: '🏠' },
  { to: '/live', label: 'Speak', emoji: '🎙️' },
  { to: '/upload', label: 'Upload', emoji: '📁' },
  { to: '/text-emotion', label: 'Text Mood', emoji: '💬' },
  { to: '/hybrid', label: 'Results', emoji: '✨' },
  { to: '/transcription', label: 'Transcript', emoji: '📝' },
  { to: '/voice-emotion', label: 'Voice Details', emoji: '🔊' },
  { to: '/reports', label: 'History', emoji: '📜' },
];

export const DashboardLayout: React.FC = () => {
  const { active } = useAnalysis();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const currentItem = NAV_ITEMS.find((i) => location.pathname.startsWith(i.to));

  const sidebarContent = (
    <div className="flex h-full flex-col bg-white border-r border-purple-100">
      <div className="flex h-16 items-center justify-between px-5 border-b border-purple-50">
        <div className="flex items-center gap-2.5">
          <div className="h-10 w-10 rounded-2xl bg-gradient-to-br from-violet-500 to-pink-500 flex items-center justify-center text-xl shadow-sm">
            😊
          </div>
          <div className="leading-tight">
            <p className="text-base font-extrabold text-slate-800 tracking-tight">VoxSense</p>
            <p className="text-[11px] font-bold text-violet-500">EN • हिन्दी • ગુજરાતી</p>
          </div>
        </div>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden rounded-xl p-1.5 text-slate-400 hover:bg-purple-50"
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1.5">
        {NAV_ITEMS.map(({ to, label, emoji }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-sm font-bold transition ${
                isActive
                  ? 'bg-gradient-to-r from-violet-100 to-pink-50 text-violet-800 shadow-sm'
                  : 'text-slate-600 hover:bg-purple-50/70 hover:text-violet-700'
              }`
            }
          >
            <span className="text-lg leading-none" role="img" aria-hidden="true">
              {emoji}
            </span>
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      {active.audio && (
        <div className="mx-3 mb-4 rounded-2xl bg-gradient-to-br from-purple-50 to-pink-50 border border-purple-100 p-3.5">
          <p className="text-[10px] font-extrabold uppercase tracking-wider text-violet-500">
            Latest Mood ✨
          </p>
          <p className="mt-1 text-xs font-bold text-slate-800 truncate">{active.audio.filename}</p>
          {active.hybrid?.hybrid_emotion && (
            <p className="mt-1 text-sm font-extrabold text-violet-700">
              {getEmotionEmoji(active.hybrid.hybrid_emotion)} {active.hybrid.hybrid_emotion}
            </p>
          )}
        </div>
      )}

      <div className="border-t border-purple-50 p-4 text-center">
        <p className="text-[11px] font-bold text-slate-400">
          Made with Python NLP 🐍 &amp; Whisper
        </p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#FAF6FF]">
      <aside className="hidden lg:block w-60 shrink-0 sticky top-0 h-screen">{sidebarContent}</aside>

      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-purple-950/30 backdrop-blur-xs" onClick={() => setSidebarOpen(false)} />
          <div className="relative w-64 max-w-[85vw] h-full">{sidebarContent}</div>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 h-16 bg-white/85 backdrop-blur border-b border-purple-100 px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden rounded-xl p-2 text-slate-600 hover:bg-purple-50"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-lg font-extrabold text-slate-800 flex items-center gap-2 truncate">
              <span>{currentItem?.emoji || '😊'}</span>
              <span>{currentItem?.label || 'VoxSense AI'}</span>
            </h1>
          </div>

          <div className="flex items-center gap-1.5 text-xs font-bold">
            <span className="hidden sm:inline-flex items-center gap-1 rounded-full bg-purple-50 border border-purple-100 px-3 py-1 text-violet-700">
              🇬🇧 EN
            </span>
            <span className="hidden sm:inline-flex items-center gap-1 rounded-full bg-pink-50 border border-pink-100 px-3 py-1 text-pink-700">
              🇮🇳 हिन्दी
            </span>
            <span className="hidden sm:inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-100 px-3 py-1 text-amber-700">
              🇮🇳 ગુજરાતી
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
