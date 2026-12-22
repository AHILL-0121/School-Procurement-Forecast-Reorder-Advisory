import React from 'react';
import { AlertCircle, Loader2, Inbox, X, ChevronLeft, ChevronRight } from 'lucide-react';

export function formatINR(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '₹0.00';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(value);
}

export function formatINRCompact(value: number | null | undefined): string {
  if (!value) return '₹0';
  if (value >= 10000000) return `₹${(value / 10000000).toFixed(2)}Cr`;
  if (value >= 100000) return `₹${(value / 100000).toFixed(2)}L`;
  if (value >= 1000) return `₹${(value / 1000).toFixed(1)}K`;
  return `₹${value.toFixed(0)}`;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

export const Card: React.FC<{
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  className?: string;
  children: React.ReactNode;
}> = ({ title, subtitle, action, className = '', children }) => (
  <div className={`bg-white border border-slate-200 rounded-xl shadow-sm ${className}`}>
    {(title || action) && (
      <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 border-b border-slate-100">
        <div>
          {title && <h3 className="text-sm font-semibold text-slate-900">{title}</h3>}
          {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
        </div>
        {action && <div>{action}</div>}
      </div>
    )}
    <div className="p-5">{children}</div>
  </div>
);

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  sublabel?: string;
  icon: React.ReactNode;
  tone?: 'navy' | 'blue' | 'amber' | 'rose' | 'emerald';
}> = ({ label, value, sublabel, icon, tone = 'navy' }) => {
  const toneClasses = {
    navy: 'bg-navy-50 text-navy-700',
    blue: 'bg-blue-50 text-blue-700',
    amber: 'bg-amber-50 text-amber-700',
    rose: 'bg-rose-50 text-rose-700',
    emerald: 'bg-emerald-50 text-emerald-700',
  };
  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm hover:border-slate-300 transition">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">{label}</p>
          <p className="text-2xl font-bold text-slate-900 mt-1.5 truncate">{value}</p>
          {sublabel && <p className="text-xs text-slate-500 mt-1">{sublabel}</p>}
        </div>
        <div className={`p-2.5 rounded-lg shrink-0 ${toneClasses[tone]}`}>{icon}</div>
      </div>
    </div>
  );
};

export const StatusBadge: React.FC<{ status: string; label?: string }> = ({ status, label }) => {
  const s = (status || '').toLowerCase();
  let cls = 'bg-slate-100 text-slate-700 border-slate-200';
  if (['approved', 'received', 'closed', 'verified', 'accepted', 'ml_model', 'completed', 'active'].includes(s)) {
    cls = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  } else if (['sent', 'open', 'quoted', 'extracted', 'term', 'edited'].includes(s)) {
    cls = 'bg-blue-50 text-blue-700 border-blue-200';
  } else if (['partly_received', 'warning', 'pending', 'extracted_low_confidence', 'needs_manual_review', 'exam', 'baseline'].includes(s)) {
    cls = 'bg-amber-50 text-amber-800 border-amber-200';
  } else if (['critical', 'high', 'cancelled', 'rejected', 'dismissed', 'inactive', 'expired_validity'].includes(s)) {
    cls = 'bg-rose-50 text-rose-700 border-rose-200';
  } else if (['vacation', 'holiday'].includes(s)) {
    cls = 'bg-violet-50 text-violet-700 border-violet-200';
  }
  const text = label || status.replace(/_/g, ' ');
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded-full border capitalize ${cls}`}>
      {text}
    </span>
  );
};

export const LoadingState: React.FC<{ label?: string }> = ({ label = 'Loading data...' }) => (
  <div className="flex flex-col items-center justify-center py-16 text-slate-500">
    <Loader2 className="w-6 h-6 animate-spin text-navy-600 mb-2" />
    <span className="text-sm">{label}</span>
  </div>
);

export const EmptyState: React.FC<{ title: string; description?: string; action?: React.ReactNode }> = ({
  title,
  description,
  action,
}) => (
  <div className="flex flex-col items-center justify-center py-12 text-center px-4">
    <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center mb-3">
      <Inbox className="w-6 h-6 text-slate-400" />
    </div>
    <p className="text-sm font-semibold text-slate-800">{title}</p>
    {description && <p className="text-xs text-slate-500 mt-1 max-w-md">{description}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const ErrorBanner: React.FC<{ message: string; onClose?: () => void }> = ({ message, onClose }) => (
  <div className="flex items-start gap-2.5 bg-rose-50 border border-rose-200 text-rose-800 px-4 py-3 rounded-lg text-sm mb-4">
    <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-rose-600" />
    <span className="flex-1">{message}</span>
    {onClose && (
      <button onClick={onClose} className="text-rose-500 hover:text-rose-700">
        <X className="w-4 h-4" />
      </button>
    )}
  </div>
);

export const SuccessBanner: React.FC<{ message: string; onClose?: () => void }> = ({ message, onClose }) => (
  <div className="flex items-start gap-2.5 bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-lg text-sm mb-4">
    <span className="flex-1">{message}</span>
    {onClose && (
      <button onClick={onClose} className="text-emerald-600 hover:text-emerald-800">
        <X className="w-4 h-4" />
      </button>
    )}
  </div>
);

export const Modal: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  size?: 'md' | 'lg' | 'xl';
  children: React.ReactNode;
}> = ({ open, onClose, title, size = 'md', children }) => {
  if (!open) return null;
  const maxW = size === 'xl' ? 'max-w-5xl' : size === 'lg' ? 'max-w-3xl' : 'max-w-lg';
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-[1px]">
      <div className={`bg-white rounded-xl shadow-xl w-full ${maxW} max-h-[90vh] flex flex-col overflow-hidden`}>
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200">
          <h3 className="text-base font-semibold text-slate-900">{title}</h3>
          <button onClick={onClose} className="p-1 rounded-md text-slate-400 hover:text-slate-600 hover:bg-slate-100">
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="p-5 overflow-y-auto flex-1">{children}</div>
      </div>
    </div>
  );
};

export const Pagination: React.FC<{
  page: number;
  pages: number;
  total: number;
  onPage: (p: number) => void;
}> = ({ page, pages, total, onPage }) => {
  if (pages <= 1) return null;
  return (
    <div className="flex items-center justify-between pt-4 mt-4 border-t border-slate-100 text-xs text-slate-600">
      <span>
        Page <span className="font-semibold">{page}</span> of <span className="font-semibold">{pages}</span> ({total} records)
      </span>
      <div className="flex items-center gap-1.5">
        <button
          disabled={page <= 1}
          onClick={() => onPage(page - 1)}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-40"
        >
          <ChevronLeft className="w-3.5 h-3.5" /> Prev
        </button>
        <button
          disabled={page >= pages}
          onClick={() => onPage(page + 1)}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-40"
        >
          Next <ChevronRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};
