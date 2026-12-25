import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Database,
  Download,
  Eye,
  FileBarChart2,
  FileSpreadsheet,
  History,
  Loader2,
  Search,
  Shield,
  Trash2,
  Users,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useAnalysis } from '../hooks/useAnalysisContext';
import { useToast } from '../hooks/useToast';
import { adminService, historyService, reportService } from '../services/api';
import type { AdminMetrics, HistoryItem, ModelInfo, User } from '../types';
import { EMOTION_CLASSES } from '../utils/emotions';
import { EmotionBadge } from '../components/EmotionBadge';
import { ConfirmModal, EmptyState, SkeletonBlock, StatCard, StatusPill } from '../components/UI';
import { formatBytes, formatDate, formatDuration } from '../utils/format';

export const ReportsHistoryAdminPage: React.FC = () => {
  const { user } = useAuth();
  const { loadFromHistoryId } = useAnalysis();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const initialTab = searchParams.get('tab') || 'history';
  const [tab, setTab] = useState<string>(
    initialTab === 'admin' && user?.role !== 'admin' ? 'history' : initialTab,
  );

  useEffect(() => {
    const t = searchParams.get('tab');
    if (t && (t !== 'admin' || user?.role === 'admin')) setTab(t);
  }, [searchParams, user?.role]);

  const changeTab = (next: string) => {
    setTab(next);
    setSearchParams({ tab: next });
  };

  // History & Filters
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [emotion, setEmotion] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<HistoryItem | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [exporting, setExporting] = useState<'csv' | 'pdf' | null>(null);

  // Admin state
  const [adminUsers, setAdminUsers] = useState<User[]>([]);
  const [adminMetrics, setAdminMetrics] = useState<AdminMetrics | null>(null);
  const [adminModels, setAdminModels] = useState<ModelInfo[]>([]);
  const [loadingAdmin, setLoadingAdmin] = useState(false);

  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    try {
      const res = await historyService.list({
        search: search || undefined,
        emotion,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        page,
        page_size: 12,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to load history.', 'error');
    } finally {
      setLoadingHistory(false);
    }
  }, [search, emotion, dateFrom, dateTo, page, showToast]);

  const loadAdmin = useCallback(async () => {
    if (user?.role !== 'admin') return;
    setLoadingAdmin(true);
    try {
      const [u, m, md] = await Promise.all([
        adminService.users(),
        adminService.metrics(),
        adminService.models(),
      ]);
      setAdminUsers(u);
      setAdminMetrics(m);
      setAdminModels(md);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to load admin metrics.', 'error');
    } finally {
      setLoadingAdmin(false);
    }
  }, [user?.role, showToast]);

  useEffect(() => {
    if (tab === 'history' || tab === 'reports') loadHistory();
    if (tab === 'admin' && user?.role === 'admin') loadAdmin();
  }, [tab, loadHistory, loadAdmin, user?.role]);

  const triggerDownload = (blob: Blob, filename: string) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExport = async (kind: 'csv' | 'pdf') => {
    setExporting(kind);
    try {
      const params = {
        emotion: emotion !== 'all' ? emotion : undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      };
      const blob = kind === 'csv' ? await reportService.downloadCsv(params) : await reportService.downloadPdf(params);
      triggerDownload(blob, `voxsense-emotion-report.${kind}`);
      showToast(`${kind.toUpperCase()} report downloaded.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Report export failed.', 'error');
    } finally {
      setExporting(null);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await historyService.remove(deleteTarget.id);
      showToast('Analysis deleted.', 'success');
      setDeleteTarget(null);
      loadHistory();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Delete failed.', 'error');
    } finally {
      setDeleting(false);
    }
  };

  const handleToggleUser = async (target: User, patch: { role?: 'user' | 'admin'; is_active?: boolean }) => {
    try {
      const updated = await adminService.updateUser(target.id, {
        role: patch.role ?? target.role,
        is_active: patch.is_active ?? target.is_active,
      });
      setAdminUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      showToast(`Updated ${updated.email}.`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to update user.', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Reports, History &amp; Administration</h2>
          <p className="text-sm text-slate-500">
            Search past analyses, export CSV/PDF reports, and manage platform governance.
          </p>
        </div>

        {/* Tabs */}
        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 gap-1 self-start">
          {[
            { id: 'history', label: 'History', icon: History },
            { id: 'reports', label: 'Reports', icon: FileBarChart2 },
            ...(user?.role === 'admin' ? [{ id: 'admin', label: 'Admin Panel', icon: Shield }] : []),
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => changeTab(id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                tab === id
                  ? 'bg-navy-900 text-white'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Filters (History & Reports) */}
      {(tab === 'history' || tab === 'reports') && (
        <div className="card-surface p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
              placeholder="Search filename or transcript..."
              className="input-field pl-9 text-xs py-2"
            />
          </div>
          <select
            value={emotion}
            onChange={(e) => {
              setPage(1);
              setEmotion(e.target.value);
            }}
            className="input-field text-xs py-2"
          >
            <option value="all">All Emotions</option>
            {EMOTION_CLASSES.map((e) => (
              <option key={e} value={e}>
                {e}
              </option>
            ))}
          </select>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => {
              setPage(1);
              setDateFrom(e.target.value);
            }}
            className="input-field text-xs py-2"
            aria-label="Filter from date"
          />
          <input
            type="date"
            value={dateTo}
            onChange={(e) => {
              setPage(1);
              setDateTo(e.target.value);
            }}
            className="input-field text-xs py-2"
            aria-label="Filter to date"
          />
        </div>
      )}

      {/* HISTORY TAB */}
      {tab === 'history' && (
        <div className="card-surface overflow-hidden">
          {loadingHistory ? (
            <div className="p-6 space-y-3">
              {[1, 2, 3].map((i) => (
                <SkeletonBlock key={i} className="h-12" />
              ))}
            </div>
          ) : items.length === 0 ? (
            <div className="p-6">
              <EmptyState
                icon={<History className="h-6 w-6" />}
                title="No matching analyses"
                description="Try adjusting your filters or upload a new audio recording."
              />
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">File</th>
                      <th className="px-4 py-3">Transcript</th>
                      <th className="px-4 py-3">Audio</th>
                      <th className="px-4 py-3">Text</th>
                      <th className="px-4 py-3">Hybrid</th>
                      <th className="px-4 py-3">Duration</th>
                      <th className="px-4 py-3">Date</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((item) => (
                      <tr key={item.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3 font-medium text-slate-900 whitespace-nowrap">
                          {item.filename}
                        </td>
                        <td className="px-4 py-3 text-slate-600 max-w-[220px] truncate">
                          {item.transcript || '—'}
                        </td>
                        <td className="px-4 py-3">
                          <EmotionBadge emotion={item.audio_emotion} confidence={item.audio_confidence} />
                        </td>
                        <td className="px-4 py-3">
                          <EmotionBadge emotion={item.text_emotion} confidence={item.text_confidence} />
                        </td>
                        <td className="px-4 py-3">
                          <EmotionBadge emotion={item.hybrid_emotion} confidence={item.hybrid_confidence} />
                        </td>
                        <td className="px-4 py-3 text-xs tabular-nums text-slate-600 whitespace-nowrap">
                          {formatDuration(item.duration)}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                          {formatDate(item.created_at)}
                        </td>
                        <td className="px-4 py-3 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-1">
                            <button
                              onClick={async () => {
                                await loadFromHistoryId(item.id);
                                navigate('/hybrid');
                              }}
                              className="rounded-lg p-1.5 text-slate-500 hover:bg-violet-50 hover:text-brand-purple"
                              title="View details"
                            >
                              <Eye className="h-4 w-4" />
                            </button>
                            <button
                              onClick={() => setDeleteTarget(item)}
                              className="rounded-lg p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600"
                              title="Delete analysis"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="px-5 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                <span>
                  Showing {items.length} of {total} records
                </span>
                <div className="flex gap-2">
                  <button
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    disabled={page === 1}
                    className="btn-secondary py-1 px-2.5 text-xs"
                  >
                    Prev
                  </button>
                  <button
                    onClick={() => setPage((p) => p + 1)}
                    disabled={page * 12 >= total}
                    className="btn-secondary py-1 px-2.5 text-xs"
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* REPORTS TAB */}
      {tab === 'reports' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="card-surface p-6 space-y-4">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-emerald-50 p-3 text-emerald-700">
                <FileSpreadsheet className="h-6 w-6" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">CSV Data Export</h3>
                <p className="text-xs text-slate-500">
                  Structured spreadsheet with IDs, durations, transcripts, predictions, confidence scores, and model info.
                </p>
              </div>
            </div>
            <button onClick={() => handleExport('csv')} disabled={exporting !== null} className="btn-secondary w-full">
              {exporting === 'csv' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Download CSV Report ({total} matching)
            </button>
          </div>

          <div className="card-surface p-6 space-y-4">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-violet-50 p-3 text-brand-purple">
                <FileBarChart2 className="h-6 w-6" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">Executive PDF Report</h3>
                <p className="text-xs text-slate-500">
                  Branded report with summary KPIs, embedded emotion distribution chart, and detailed analysis table.
                </p>
              </div>
            </div>
            <button onClick={() => handleExport('pdf')} disabled={exporting !== null} className="btn-primary w-full">
              {exporting === 'pdf' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Download PDF Report ({total} matching)
            </button>
          </div>
        </div>
      )}

      {/* ADMIN TAB */}
      {tab === 'admin' && user?.role === 'admin' && (
        <div className="space-y-6">
          {loadingAdmin || !adminMetrics ? (
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
              {[1, 2, 3, 4].map((i) => (
                <SkeletonBlock key={i} className="h-28" />
              ))}
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
                <StatCard
                  title="Total Users"
                  value={adminMetrics.total_users}
                  subtitle={`${adminMetrics.active_users} active • ${adminMetrics.admin_users} admins`}
                  icon={<Users className="h-5 w-5" />}
                  accent="purple"
                />
                <StatCard
                  title="Audio Files"
                  value={adminMetrics.total_audio_files}
                  subtitle={formatBytes(adminMetrics.total_storage_bytes)}
                  icon={<Database className="h-5 w-5" />}
                  accent="blue"
                />
                <StatCard
                  title="Transcriptions"
                  value={adminMetrics.total_transcriptions}
                  subtitle="Whisper ASR outputs"
                  icon={<History className="h-5 w-5" />}
                  accent="emerald"
                />
                <StatCard
                  title="Emotion Predictions"
                  value={adminMetrics.total_predictions}
                  subtitle="Persisted analysis rows"
                  icon={<Shield className="h-5 w-5" />}
                  accent="amber"
                />
              </div>

              {/* Model Performance Monitoring */}
              <div className="card-surface p-5 space-y-4">
                <h3 className="text-sm font-semibold text-slate-900">Model Status &amp; Monitoring</h3>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {adminModels.map((m) => (
                    <div key={m.id} className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-slate-900 truncate">{m.name}</span>
                        <StatusPill status={m.status} />
                      </div>
                      <p className="text-[11px] text-slate-500 capitalize">Modality: {m.modality.replace('_', ' ')}</p>
                      <p className="text-[11px] font-mono text-slate-600">Version: {m.model_version}</p>
                      {m.metrics && (
                        <div className="text-[11px] text-emerald-700 font-semibold pt-1">
                          Test F1: {String((m.metrics as Record<string, unknown>).macro_f1 ?? '—')}
                          {' • '}
                          Acc: {String((m.metrics as Record<string, unknown>).accuracy ?? '—')}
                        </div>
                      )}
                      {m.notes && <p className="text-[11px] text-slate-500 leading-relaxed">{m.notes}</p>}
                    </div>
                  ))}
                </div>
              </div>

              {/* Dataset Management */}
              <div className="card-surface overflow-hidden">
                <div className="px-5 py-4 border-b border-slate-100">
                  <h3 className="text-sm font-semibold text-slate-900">SER Dataset Management</h3>
                  <p className="text-xs text-slate-500">Detected WAV files under <code>datasets/</code></p>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                      <tr>
                        <th className="px-5 py-2.5">Dataset</th>
                        <th className="px-5 py-2.5">Speakers</th>
                        <th className="px-5 py-2.5">Directory</th>
                        <th className="px-5 py-2.5">Status</th>
                        <th className="px-5 py-2.5 text-right">WAV Files</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {adminMetrics.supported_datasets.map((ds) => (
                        <tr key={ds.id}>
                          <td className="px-5 py-3">
                            <p className="font-semibold text-slate-900">{ds.name}</p>
                            <p className="text-xs text-slate-500">{ds.classes}</p>
                          </td>
                          <td className="px-5 py-3 text-xs text-slate-600">{ds.speakers}</td>
                          <td className="px-5 py-3 font-mono text-xs text-slate-600">{ds.directory}</td>
                          <td className="px-5 py-3">
                            <span
                              className={`rounded-full border px-2 py-0.5 text-xs font-medium ${
                                ds.present
                                  ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                                  : 'bg-slate-100 border-slate-200 text-slate-600'
                              }`}
                            >
                              {ds.present ? 'Present' : 'Not Downloaded'}
                            </span>
                          </td>
                          <td className="px-5 py-3 text-right tabular-nums text-slate-700">{ds.wav_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* User Management */}
              <div className="card-surface overflow-hidden">
                <div className="px-5 py-4 border-b border-slate-100">
                  <h3 className="text-sm font-semibold text-slate-900">User Management</h3>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                      <tr>
                        <th className="px-5 py-2.5">Name</th>
                        <th className="px-5 py-2.5">Email</th>
                        <th className="px-5 py-2.5">Role</th>
                        <th className="px-5 py-2.5">Status</th>
                        <th className="px-5 py-2.5 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {adminUsers.map((u) => (
                        <tr key={u.id}>
                          <td className="px-5 py-3 font-medium text-slate-900">{u.full_name}</td>
                          <td className="px-5 py-3 text-slate-600">{u.email}</td>
                          <td className="px-5 py-3 uppercase text-xs font-semibold text-violet-700">{u.role}</td>
                          <td className="px-5 py-3">
                            <span
                              className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                                u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                              }`}
                            >
                              {u.is_active ? 'Active' : 'Disabled'}
                            </span>
                          </td>
                          <td className="px-5 py-3 text-right space-x-2 whitespace-nowrap">
                            <button
                              onClick={() =>
                                handleToggleUser(u, { role: u.role === 'admin' ? 'user' : 'admin' })
                              }
                              className="btn-secondary py-1 px-2.5 text-xs"
                            >
                              Set {u.role === 'admin' ? 'User' : 'Admin'}
                            </button>
                            <button
                              onClick={() => handleToggleUser(u, { is_active: !u.is_active })}
                              disabled={u.id === user.id}
                              className="btn-secondary py-1 px-2.5 text-xs"
                            >
                              {u.is_active ? 'Deactivate' : 'Activate'}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Audit Logs */}
              <div className="card-surface overflow-hidden">
                <div className="px-5 py-4 border-b border-slate-100">
                  <h3 className="text-sm font-semibold text-slate-900">Recent Security &amp; Activity Audit Logs</h3>
                </div>
                <div className="overflow-x-auto max-h-80 overflow-y-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-50 font-semibold uppercase text-slate-500 sticky top-0">
                      <tr>
                        <th className="px-4 py-2.5">Timestamp</th>
                        <th className="px-4 py-2.5">Action</th>
                        <th className="px-4 py-2.5">Details</th>
                        <th className="px-4 py-2.5">IP</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {adminMetrics.recent_audit_logs.map((log) => (
                        <tr key={log.id}>
                          <td className="px-4 py-2 whitespace-nowrap text-slate-500">
                            {formatDate(log.timestamp)}
                          </td>
                          <td className="px-4 py-2 font-mono font-semibold text-slate-800">{log.action}</td>
                          <td className="px-4 py-2 text-slate-600">{log.details || '—'}</td>
                          <td className="px-4 py-2 font-mono text-slate-500">{log.ip_address || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Analysis Record"
        description={`Are you sure you want to permanently delete '${deleteTarget?.filename}' and its associated transcription and emotion predictions? This action cannot be undone.`}
        busy={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
};
