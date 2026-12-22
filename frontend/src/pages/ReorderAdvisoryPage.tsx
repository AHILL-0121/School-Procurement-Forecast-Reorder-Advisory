import React, { useEffect, useState, useCallback } from 'react';
import { Check, Edit3, X, RefreshCw, AlertTriangle } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { ReorderRecommendation } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, EmptyState, formatDate } from '../components/ui';

export const ReorderAdvisoryPage: React.FC = () => {
  const { hasRole } = useAuth();
  const canAct = hasRole('admin', 'purchase_officer');

  const [recs, setRecs] = useState<ReorderRecommendation[]>([]);
  const [statusFilter, setStatusFilter] = useState('pending');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [editRec, setEditRec] = useState<ReorderRecommendation | null>(null);
  const [editQty, setEditQty] = useState<number>(0);

  const [dismissRec, setDismissRec] = useState<ReorderRecommendation | null>(null);
  const [dismissReason, setDismissReason] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/reorder-recommendations', { params: { status: statusFilter } });
      setRecs(res.data.recommendations || []);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const regenerate = async () => {
    setRunning(true);
    setError('');
    try {
      const res = await api.post('/reorder-recommendations/generate');
      setSuccess(`Generated ${res.data.generated} shortage-based reorder recommendation(s).`);
      load();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setRunning(false);
    }
  };

  const acceptRec = async (rec: ReorderRecommendation) => {
    setError('');
    try {
      const res = await api.post(`/reorder-recommendations/${rec.id}/decision`, { decision: 'accept' });
      setSuccess(`Accepted! Added ${rec.suggested_qty} ${rec.base_unit}s to draft PO ${res.data.purchase_order.po_number}.`);
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const submitEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editRec) return;
    setError('');
    try {
      const res = await api.post(`/reorder-recommendations/${editRec.id}/decision`, {
        decision: 'edit',
        quantity: editQty,
      });
      setSuccess(
        `Saved edited order (${res.data.recommendation.final_qty} ${editRec.base_unit}s after pack/MOQ check) to draft PO ${res.data.purchase_order.po_number}.`
      );
      setEditRec(null);
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const submitDismiss = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!dismissRec) return;
    if (!dismissReason.trim()) {
      setError('A dismissal reason is mandatory.');
      return;
    }
    setError('');
    try {
      await api.post(`/reorder-recommendations/${dismissRec.id}/decision`, {
        decision: 'dismiss',
        dismissal_reason: dismissReason.trim(),
      });
      setSuccess(`Dismissed recommendation for ${dismissRec.item_name}.`);
      setDismissRec(null);
      setDismissReason('');
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  // Group by Supplier Name
  const grouped = recs.reduce<Record<string, ReorderRecommendation[]>>((acc, r) => {
    const key = r.recommended_supplier_name || 'Unassigned Supplier';
    acc[key] = acc[key] || [];
    acc[key].push(r);
    return acc;
  }, {});

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Reorder Advisory &amp; Shortage Predictions</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Grouped by supplier · Accounts for stock on hand, forecasts, open POs, pack size &amp; MOQ
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
          >
            <option value="pending">Pending Review</option>
            <option value="accepted">Accepted</option>
            <option value="edited">Edited &amp; Accepted</option>
            <option value="dismissed">Dismissed</option>
            <option value="all">All</option>
          </select>
          {canAct && (
            <button
              onClick={regenerate}
              disabled={running}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${running ? 'animate-spin' : ''}`} /> Refresh Predictions
            </button>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      {loading ? (
        <LoadingState />
      ) : Object.keys(grouped).length === 0 ? (
        <Card>
          <EmptyState title="No reorder recommendations" description="No recommendations match the selected filter." />
        </Card>
      ) : (
        Object.entries(grouped).map(([supName, list]) => (
          <Card
            key={supName}
            title={supName}
            subtitle={`${list.length} recommendation(s) · Accepted lines are grouped into draft POs per school & supplier`}
          >
            <div className="space-y-3">
              {list.map((rec) => (
                <div key={rec.id} className="p-3.5 rounded-xl border border-slate-200 hover:border-blue-300 transition">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex-1 min-w-[260px]">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold">{rec.school_code}</span>
                        <span className="text-sm font-semibold text-slate-900">{rec.item_name}</span>
                        <StatusBadge status={rec.urgency} />
                        {rec.status !== 'pending' && <StatusBadge status={rec.status} />}
                      </div>
                      <p className="text-xs text-slate-600 mt-1.5 flex items-start gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" />
                        {rec.explanation}
                      </p>
                      <div className="flex flex-wrap gap-4 mt-2 text-[11px] text-slate-500">
                        <span>Current: <strong className="text-slate-800">{rec.current_stock}</strong></span>
                        <span>On Order: <strong className="text-slate-800">{rec.on_order_qty}</strong></span>
                        <span>Safety: <strong className="text-slate-800">{rec.safety_stock}</strong></span>
                        <span>Shortage Date: <strong className="text-rose-700">{formatDate(rec.predicted_shortage_date)}</strong></span>
                        <span>Lead: <strong>{rec.lead_time_days}d</strong></span>
                        <span>Suggested: <strong className="text-navy-800">{rec.suggested_qty} {rec.base_unit}s</strong></span>
                        {rec.dismissal_reason && (
                          <span className="text-rose-600">Dismissal reason: <strong>{rec.dismissal_reason}</strong></span>
                        )}
                      </div>
                    </div>

                    {canAct && rec.status === 'pending' && (
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          onClick={() => acceptRec(rec)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                        >
                          <Check className="w-3.5 h-3.5" /> Accept
                        </button>
                        <button
                          onClick={() => { setEditRec(rec); setEditQty(rec.suggested_qty); }}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-blue-300 text-blue-700 hover:bg-blue-50 text-xs font-semibold"
                        >
                          <Edit3 className="w-3.5 h-3.5" /> Edit
                        </button>
                        <button
                          onClick={() => { setDismissRec(rec); setDismissReason(''); }}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-rose-300 text-rose-700 hover:bg-rose-50 text-xs font-semibold"
                        >
                          <X className="w-3.5 h-3.5" /> Dismiss
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        ))
      )}

      {/* Edit Qty Modal */}
      <Modal open={!!editRec} onClose={() => setEditRec(null)} title={`Edit Order Quantity — ${editRec?.item_name}`}>
        {editRec && (
          <form onSubmit={submitEdit} className="space-y-4 text-xs">
            <p className="text-slate-600">
              Edited quantities will be revalidated against pack size (<strong>{editRec.pack_size}</strong>) and MOQ (<strong>{editRec.moq}</strong>).
            </p>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Order Quantity ({editRec.base_unit}s) *</label>
              <input
                type="number"
                min={1}
                required
                value={editQty}
                onChange={(e) => setEditQty(Number(e.target.value))}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditRec(null)} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg font-semibold">Revalidate &amp; Add to Draft PO</button>
            </div>
          </form>
        )}
      </Modal>

      {/* Dismiss Modal */}
      <Modal open={!!dismissRec} onClose={() => setDismissRec(null)} title={`Dismiss Reorder Suggestion — ${dismissRec?.item_name}`}>
        {dismissRec && (
          <form onSubmit={submitDismiss} className="space-y-4 text-xs">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Reason for Dismissal (Required) *</label>
              <textarea
                rows={3}
                required
                value={dismissReason}
                onChange={(e) => setDismissReason(e.target.value)}
                placeholder="e.g. Sufficient alternate stock transferred from store / awaiting syllabus change"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setDismissRec(null)} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-rose-600 text-white rounded-lg font-semibold">Confirm Dismissal</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
