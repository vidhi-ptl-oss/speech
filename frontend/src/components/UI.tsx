import React from 'react';
import { AlertCircle, CheckCircle2, Info, Loader2, ShieldAlert, X } from 'lucide-react';

export const StatCard: React.FC<{
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ReactNode;
  accent?: 'purple' | 'blue' | 'emerald' | 'amber' | 'slate';
}> = ({ title, value, subtitle, icon, accent = 'purple' }) => {
  const accentMap = {
    purple: 'bg-violet-50 text-violet-700',
    blue: 'bg-blue-50 text-blue-700',
    emerald: 'bg-emerald-50 text-emerald-700',
    amber: 'bg-amber-50 text-amber-700',
    slate: 'bg-slate-100 text-slate-700',
  };
  return (
    <div className="card-surface p-5 flex items-start justify-between gap-4">
      <div className="min-w-0">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</p>
        <p className="mt-2 text-2xl font-bold tracking-tight text-slate-900 truncate">{value}</p>
        {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
      </div>
      <div className={`rounded-xl p-2.5 shrink-0 ${accentMap[accent]}`}>{icon}</div>
    </div>
  );
};

export const SkeletonBlock: React.FC<{ className?: string }> = ({ className = 'h-24 w-full' }) => (
  <div className={`animate-pulse rounded-xl bg-slate-200/70 ${className}`} />
);

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="card-surface p-10 flex flex-col items-center justify-center text-center">
    <div className="rounded-2xl bg-slate-100 p-4 text-slate-500 mb-4">{icon}</div>
    <h3 className="text-base font-semibold text-slate-900">{title}</h3>
    <p className="mt-1.5 max-w-md text-sm text-slate-500">{description}</p>
    {action && <div className="mt-5">{action}</div>}
  </div>
);

export const AlertBanner: React.FC<{
  variant: 'info' | 'warning' | 'error' | 'success';
  title?: string;
  children: React.ReactNode;
  className?: string;
}> = ({ variant, title, children, className = '' }) => {
  const styles = {
    info: 'bg-blue-50 border-blue-200 text-blue-900',
    warning: 'bg-amber-50 border-amber-200 text-amber-950',
    error: 'bg-red-50 border-red-200 text-red-900',
    success: 'bg-emerald-50 border-emerald-200 text-emerald-900',
  };
  const Icon =
    variant === 'error'
      ? AlertCircle
      : variant === 'warning'
        ? ShieldAlert
        : variant === 'success'
          ? CheckCircle2
          : Info;
  return (
    <div className={`rounded-xl border px-4 py-3.5 flex items-start gap-3 text-sm ${styles[variant]} ${className}`}>
      <Icon className="h-5 w-5 shrink-0 mt-0.5 opacity-80" />
      <div className="min-w-0 flex-1">
        {title && <p className="font-semibold mb-0.5">{title}</p>}
        <div className="leading-relaxed">{children}</div>
      </div>
    </div>
  );
};

export const ConfirmModal: React.FC<{
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({ open, title, description, confirmLabel = 'Confirm Delete', busy, onConfirm, onCancel }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-soft border border-slate-200">
        <div className="flex items-start justify-between gap-4">
          <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
          <button onClick={onCancel} className="text-slate-400 hover:text-slate-600" aria-label="Close modal">
            <X className="h-5 w-5" />
          </button>
        </div>
        <p className="mt-2 text-sm text-slate-600 leading-relaxed">{description}</p>
        <div className="mt-6 flex items-center justify-end gap-2.5">
          <button onClick={onCancel} className="btn-secondary" disabled={busy}>
            Cancel
          </button>
          <button onClick={onConfirm} className="btn-danger" disabled={busy}>
            {busy && <Loader2 className="h-4 w-4 animate-spin" />}
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
};

export const StatusPill: React.FC<{ status?: string | null }> = ({ status }) => {
  const map: Record<string, string> = {
    completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    loaded: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    available_lazy: 'bg-blue-50 text-blue-700 border-blue-200',
    partial: 'bg-amber-50 text-amber-800 border-amber-200',
    model_not_configured: 'bg-amber-50 text-amber-800 border-amber-200',
    unavailable: 'bg-slate-100 text-slate-600 border-slate-200',
    error: 'bg-red-50 text-red-700 border-red-200',
  };
  const labelMap: Record<string, string> = {
    completed: 'Completed',
    loaded: 'Loaded',
    available_lazy: 'Ready (On-Demand)',
    partial: 'Partial (Single Modality)',
    model_not_configured: 'Model Not Configured',
    unavailable: 'Unavailable',
    error: 'Error',
  };
  const key = status || 'unavailable';
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${map[key] || map.unavailable}`}>
      {labelMap[key] || key}
    </span>
  );
};
