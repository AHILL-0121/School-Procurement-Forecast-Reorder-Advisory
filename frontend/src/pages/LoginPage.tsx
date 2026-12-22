import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Sparkles, Lock, User as UserIcon, ArrowRight } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getApiError } from '../services/api';
import { ErrorBanner } from '../components/ui';

const DEMO_ACCOUNTS = [
  { role: 'Purchase Officer', username: 'officer', pw: 'officer123', scope: 'All 3 Schools' },
  { role: 'Store Keeper', username: 'keeper1', pw: 'keeper123', scope: 'Vidya Mandir (SCH-01)' },
  { role: 'Principal', username: 'principal1', pw: 'principal123', scope: 'Vidya Mandir (SCH-01)' },
  { role: 'Admin', username: 'admin', pw: 'admin123', scope: 'System-wide' },
];

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      navigate('/dashboard');
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-navy-950 via-navy-900 to-navy-800 flex items-center justify-center p-4">
      <div className="max-w-5xl w-full grid grid-cols-1 lg:grid-cols-2 bg-white rounded-2xl shadow-2xl overflow-hidden">
        {/* Brand Panel */}
        <div className="bg-navy-900 text-white p-8 lg:p-10 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-8">
              <div className="w-10 h-10 rounded-xl bg-blue-500 flex items-center justify-center">
                <Sparkles className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-lg font-bold tracking-tight">ProcureAI Workbench</h1>
                <p className="text-xs text-navy-300">Centralized School Procurement Office</p>
              </div>
            </div>
            <h2 className="text-2xl lg:text-3xl font-bold leading-snug mb-4">
              School Procurement Forecast &amp; Reorder Advisory
            </h2>
            <p className="text-sm text-navy-200 leading-relaxed mb-8">
              AI-assisted demand forecasting, inventory ledger control, quotation OCR verification,
              price fairness validation, and role-scoped purchase order approvals across three schools.
            </p>
            <div className="grid grid-cols-2 gap-3 text-xs">
              {[
                '150+ Catalogue Items',
                '3-Month ML Forecasts',
                'OCR Quotation Checks',
                'Strict >₹25,000 Approval',
              ].map((feat) => (
                <div key={feat} className="flex items-center gap-2 bg-navy-800/70 rounded-lg px-3 py-2 text-navy-100">
                  <span className="w-1.5 h-1.5 rounded-full bg-blue-400" />
                  {feat}
                </div>
              ))}
            </div>
          </div>

          <div className="mt-8 pt-6 border-t border-navy-800 text-[11px] text-navy-300">
            Development Demo Environment · Synthetic data only · No external orders or payments
          </div>
        </div>

        {/* Form Panel */}
        <div className="p-8 lg:p-10 flex flex-col justify-center">
          <h3 className="text-xl font-bold text-slate-900">Sign in to your account</h3>
          <p className="text-sm text-slate-500 mt-1 mb-6">
            Access is restricted according to your assigned role and school.
          </p>

          {error && <ErrorBanner message={error} onClose={() => setError('')} />}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Username or Email</label>
              <div className="relative">
                <UserIcon className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter username"
                  className="w-full pl-9 pr-3 py-2.5 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className="w-full pl-9 pr-3 py-2.5 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full flex items-center justify-center gap-2 bg-navy-900 hover:bg-navy-800 text-white font-semibold py-2.5 rounded-lg text-sm transition disabled:opacity-60"
            >
              {submitting ? 'Signing in...' : 'Sign In'}
              {!submitting && <ArrowRight className="w-4 h-4" />}
            </button>
          </form>

          <div className="mt-7 pt-5 border-t border-slate-200">
            <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wide mb-2.5">
              Demo Credentials (Development Only)
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.username}
                  type="button"
                  onClick={() => {
                    setUsername(acc.username);
                    setPassword(acc.pw);
                  }}
                  className="text-left p-2.5 rounded-lg border border-slate-200 hover:border-blue-400 hover:bg-blue-50/40 transition"
                >
                  <p className="text-xs font-semibold text-slate-800">{acc.role}</p>
                  <p className="text-[11px] text-slate-500 font-mono">
                    {acc.username} / {acc.pw}
                  </p>
                  <p className="text-[10px] text-blue-600 mt-0.5">{acc.scope}</p>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
