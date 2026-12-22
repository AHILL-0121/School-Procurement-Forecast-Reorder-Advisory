import React, { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import api, { getApiError } from '../services/api';
import type { School, Item } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, formatDate } from '../components/ui';

export const PurchaseRequestsPage: React.FC = () => {
  const [prs, setPrs] = useState<any[]>([]);
  const [schools, setSchools] = useState<School[]>([]);
  const [items, setItems] = useState<Item[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [modalOpen, setModalOpen] = useState(false);

  const [schoolId, setSchoolId] = useState('');
  const [reqDate, setReqDate] = useState('');
  const [notes, setNotes] = useState('');
  const [lines, setLines] = useState<Array<{ item_id: string; requested_qty: number }>>([{ item_id: '', requested_qty: 20 }]);

  const load = async () => {
    setLoading(true);
    try {
      const [pRes, sRes, iRes] = await Promise.all([
        api.get('/purchase-requests'),
        api.get('/schools'),
        api.get('/items', { params: { per_page: 250 } }),
      ]);
      setPrs(pRes.data.purchase_requests || []);
      setSchools(sRes.data.schools || []);
      setItems(iRes.data.items || []);
      if (!schoolId && sRes.data.schools?.length) setSchoolId(String(sRes.data.schools[0].id));
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/purchase-requests', {
        school_id: Number(schoolId),
        required_by_date: reqDate,
        notes,
        items: lines.filter((l) => l.item_id).map((l) => ({ item_id: Number(l.item_id), requested_qty: l.requested_qty })),
      });
      setSuccess('Purchase Request created.');
      setModalOpen(false);
      setLines([{ item_id: '', requested_qty: 20 }]);
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Purchase Requests</h1>
          <p className="text-xs text-slate-500 mt-0.5">School-scoped procurement requests linked to supplier quotations</p>
        </div>
        <button onClick={() => setModalOpen(true)} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold">
          <Plus className="w-4 h-4" /> New Purchase Request
        </button>
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      <Card>
        {loading ? (
          <LoadingState />
        ) : (
          <div className="space-y-3">
            {prs.map((pr) => (
              <div key={pr.id} className="p-4 rounded-xl border border-slate-200 hover:border-slate-300">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono text-xs font-bold text-navy-700">{pr.pr_number}</span>
                    <span className="mx-2 text-slate-300">|</span>
                    <span className="text-xs font-medium text-slate-800">{pr.school_name}</span>
                  </div>
                  <div className="flex items-center gap-2 text-xs">
                    <span className="text-slate-500">Required: {formatDate(pr.required_by_date)}</span>
                    <StatusBadge status={pr.status} />
                  </div>
                </div>
                <p className="text-xs text-slate-500 mt-1">{pr.notes}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {pr.items?.map((ln: any) => (
                    <span key={ln.id} className="px-2 py-1 rounded bg-slate-100 text-[11px] text-slate-700">
                      {ln.item_name}: <strong>{ln.requested_qty} {ln.base_unit}s</strong>
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Purchase Request" size="lg">
        <form onSubmit={handleCreate} className="space-y-4 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">School *</label>
              <select required value={schoolId} onChange={(e) => setSchoolId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
                {schools.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Required By *</label>
              <input type="date" required value={reqDate} onChange={(e) => setReqDate(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
            </div>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Notes</label>
            <input value={notes} onChange={(e) => setNotes(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="font-semibold text-slate-700">Requested Items</label>
              <button type="button" onClick={() => setLines([...lines, { item_id: '', requested_qty: 10 }])} className="text-blue-600 font-semibold">+ Add Line</button>
            </div>
            {lines.map((ln, idx) => (
              <div key={idx} className="flex gap-2">
                <select
                  required
                  value={ln.item_id}
                  onChange={(e) => setLines(lines.map((x, i) => i === idx ? { ...x, item_id: e.target.value } : x))}
                  className="flex-1 px-2.5 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="">Select item...</option>
                  {items.map((it) => <option key={it.id} value={it.id}>{it.item_code} — {it.name}</option>)}
                </select>
                <input
                  type="number"
                  min={1}
                  required
                  value={ln.requested_qty}
                  onChange={(e) => setLines(lines.map((x, i) => i === idx ? { ...x, requested_qty: Number(e.target.value) } : x))}
                  className="w-24 px-2.5 py-2 border border-slate-300 rounded-lg"
                />
                {lines.length > 1 && (
                  <button type="button" onClick={() => setLines(lines.filter((_, i) => i !== idx))} className="p-2 text-rose-500">
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-lg font-semibold">Create Request</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
