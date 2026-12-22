import React, { useEffect, useState, useCallback } from 'react';
import { ArrowDownLeft, ArrowUpRight, SlidersHorizontal, Search, History } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { InventoryRow, InventoryMovement, School, Category } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, Pagination, formatINR, formatDate } from '../components/ui';

export const InventoryPage: React.FC = () => {
  const { hasRole } = useAuth();
  const canMove = hasRole('store_keeper', 'purchase_officer', 'admin');

  const [tab, setTab] = useState<'balances' | 'movements'>('balances');
  const [rows, setRows] = useState<InventoryRow[]>([]);
  const [movements, setMovements] = useState<InventoryMovement[]>([]);
  const [summary, setSummary] = useState({ total_records: 0, low_stock_count: 0, total_stock_value: 0 });
  const [schools, setSchools] = useState<School[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);

  const [schoolFilter, setSchoolFilter] = useState('all');
  const [catFilter, setCatFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [lowOnly, setLowOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [movModal, setMovModal] = useState<{ open: boolean; row: InventoryRow | null; type: 'received' | 'issued' | 'adjusted' }>({
    open: false, row: null, type: 'issued',
  });
  const [movQty, setMovQty] = useState<number>(1);
  const [movReason, setMovReason] = useState('');
  const [movRef, setMovRef] = useState('');

  useEffect(() => {
    Promise.all([api.get('/schools'), api.get('/categories')]).then(([sRes, cRes]) => {
      setSchools(sRes.data.schools || []);
      setCategories(cRes.data.categories || []);
    }).catch(() => {});
  }, []);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      if (tab === 'balances') {
        const res = await api.get('/inventory', {
          params: {
            school_id: schoolFilter, category_id: catFilter, search,
            low_stock_only: lowOnly ? 'true' : 'false', page, per_page: 30,
          },
        });
        setRows(res.data.inventory || []);
        setSummary(res.data.summary);
        setPages(res.data.pages || 1);
        setTotal(res.data.total || 0);
      } else {
        const res = await api.get('/inventory/movements', {
          params: { school_id: schoolFilter, page, per_page: 30 },
        });
        setMovements(res.data.movements || []);
        setPages(res.data.pages || 1);
        setTotal(res.data.total || 0);
      }
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, [tab, schoolFilter, catFilter, search, lowOnly, page]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const submitMovement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!movModal.row) return;
    setError('');
    try {
      const res = await api.post('/inventory/movements', {
        school_id: movModal.row.school_id,
        item_id: movModal.row.item_id,
        movement_type: movModal.type,
        quantity: movQty,
        reason: movReason,
        reference_code: movRef,
      });
      setSuccess(`Recorded ${movModal.type} movement for ${movModal.row.item_name}. New balance: ${res.data.new_balance}`);
      setMovModal({ open: false, row: null, type: 'issued' });
      setMovReason('');
      setMovRef('');
      setMovQty(1);
      loadData();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Inventory Ledger</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Current Stock = Opening Balance + Received − Issued + Signed Adjustments (negative stock blocked atomically)
          </p>
        </div>
        <div className="flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs">
          <button
            onClick={() => { setTab('balances'); setPage(1); }}
            className={`px-3 py-1.5 rounded-md font-semibold ${tab === 'balances' ? 'bg-navy-900 text-white' : 'text-slate-600'}`}
          >
            Current Stock
          </button>
          <button
            onClick={() => { setTab('movements'); setPage(1); }}
            className={`px-3 py-1.5 rounded-md font-semibold inline-flex items-center gap-1 ${tab === 'movements' ? 'bg-navy-900 text-white' : 'text-slate-600'}`}
          >
            <History className="w-3.5 h-3.5" /> Movement History
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      {tab === 'balances' && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div className="bg-white border border-slate-200 rounded-xl p-4">
            <p className="text-slate-500 font-medium">Tracked School-Item Pairs</p>
            <p className="text-xl font-bold text-slate-900 mt-1">{summary.total_records}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-4">
            <p className="text-slate-500 font-medium">Below Safety Stock</p>
            <p className="text-xl font-bold text-rose-600 mt-1">{summary.low_stock_count}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-4">
            <p className="text-slate-500 font-medium">Total Stock Value (Filtered)</p>
            <p className="text-xl font-bold text-navy-800 mt-1">{formatINR(summary.total_stock_value)}</p>
          </div>
        </div>
      )}

      <Card>
        <div className="flex flex-wrap items-center gap-3 mb-4">
          {hasRole('admin', 'purchase_officer') && (
            <select
              value={schoolFilter}
              onChange={(e) => { setSchoolFilter(e.target.value); setPage(1); }}
              className="px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
            >
              <option value="all">All Schools</option>
              {schools.map((s) => <option key={s.id} value={s.id}>{s.school_code} — {s.name}</option>)}
            </select>
          )}
          {tab === 'balances' && (
            <>
              <select
                value={catFilter}
                onChange={(e) => { setCatFilter(e.target.value); setPage(1); }}
                className="px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                <option value="all">All Categories</option>
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
              <div className="relative flex-1 min-w-[200px]">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  value={search}
                  onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                  placeholder="Search item code or name..."
                  className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-lg"
                />
              </div>
              <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 cursor-pointer">
                <input type="checkbox" checked={lowOnly} onChange={(e) => { setLowOnly(e.target.checked); setPage(1); }} />
                Low Stock Only
              </label>
            </>
          )}
        </div>

        {loading ? (
          <LoadingState />
        ) : tab === 'balances' ? (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2.5 px-2">School</th>
                    <th className="py-2.5 px-2">Item</th>
                    <th className="py-2.5 px-2">Category</th>
                    <th className="py-2.5 px-2 text-right">Current Stock</th>
                    <th className="py-2.5 px-2 text-right">Safety Stock</th>
                    <th className="py-2.5 px-2 text-right">Value</th>
                    <th className="py-2.5 px-2">Health</th>
                    {canMove && <th className="py-2.5 px-2 text-right">Record</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((r) => (
                    <tr key={`${r.school_id}-${r.item_id}`} className="hover:bg-slate-50">
                      <td className="py-2.5 px-2 font-mono text-[11px] font-semibold text-slate-600">{r.school_code}</td>
                      <td className="py-2.5 px-2">
                        <p className="font-medium text-slate-900">{r.item_name}</p>
                        <p className="text-[10px] text-slate-400 font-mono">{r.item_code} · {r.base_unit}</p>
                      </td>
                      <td className="py-2.5 px-2 text-slate-600">{r.category_name}</td>
                      <td className={`py-2.5 px-2 text-right font-bold ${r.below_safety_stock ? 'text-rose-600' : 'text-slate-900'}`}>
                        {r.current_stock}
                      </td>
                      <td className="py-2.5 px-2 text-right text-slate-500">{r.safety_stock}</td>
                      <td className="py-2.5 px-2 text-right text-slate-700">{formatINR(r.stock_value)}</td>
                      <td className="py-2.5 px-2">
                        <StatusBadge status={r.below_safety_stock ? 'critical' : 'active'} label={r.below_safety_stock ? 'Low Stock' : 'Healthy'} />
                      </td>
                      {canMove && (
                        <td className="py-2.5 px-2 text-right whitespace-nowrap space-x-1">
                          <button
                            onClick={() => { setMovQty(1); setMovModal({ open: true, row: r, type: 'received' }); }}
                            className="px-2 py-1 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 text-[10px] font-semibold"
                            title="Record Stock Received"
                          >
                            + In
                          </button>
                          <button
                            onClick={() => { setMovQty(1); setMovModal({ open: true, row: r, type: 'issued' }); }}
                            className="px-2 py-1 rounded bg-blue-50 text-blue-700 border border-blue-200 hover:bg-blue-100 text-[10px] font-semibold"
                            title="Record Stock Issued"
                          >
                            − Issue
                          </button>
                          <button
                            onClick={() => { setMovQty(0); setMovModal({ open: true, row: r, type: 'adjusted' }); }}
                            className="px-2 py-1 rounded bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100 text-[10px] font-semibold"
                            title="Stock Adjustment"
                          >
                            Adj
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pages={pages} total={total} onPage={setPage} />
          </>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2.5 px-2">Date</th>
                    <th className="py-2.5 px-2">School</th>
                    <th className="py-2.5 px-2">Item</th>
                    <th className="py-2.5 px-2">Type</th>
                    <th className="py-2.5 px-2 text-right">Signed Qty</th>
                    <th className="py-2.5 px-2">Reference</th>
                    <th className="py-2.5 px-2">Reason</th>
                    <th className="py-2.5 px-2">User</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {movements.map((m) => (
                    <tr key={m.id} className="hover:bg-slate-50">
                      <td className="py-2 px-2 text-slate-500">{formatDate(m.movement_date)}</td>
                      <td className="py-2 px-2 font-mono text-[11px]">{m.school_code}</td>
                      <td className="py-2 px-2 font-medium text-slate-800">{m.item_name}</td>
                      <td className="py-2 px-2">
                        <span className={`inline-flex items-center gap-1 text-[11px] font-semibold capitalize ${
                          m.movement_type === 'received' ? 'text-emerald-700' : m.movement_type === 'issued' ? 'text-blue-700' : 'text-amber-700'
                        }`}>
                          {m.movement_type === 'received' && <ArrowDownLeft className="w-3 h-3" />}
                          {m.movement_type === 'issued' && <ArrowUpRight className="w-3 h-3" />}
                          {m.movement_type === 'adjusted' && <SlidersHorizontal className="w-3 h-3" />}
                          {m.movement_type}
                        </span>
                      </td>
                      <td className={`py-2 px-2 text-right font-bold ${m.signed_quantity >= 0 ? 'text-emerald-700' : 'text-rose-600'}`}>
                        {m.signed_quantity > 0 ? `+${m.signed_quantity}` : m.signed_quantity}
                      </td>
                      <td className="py-2 px-2 font-mono text-[11px] text-slate-500">{m.reference_code || '—'}</td>
                      <td className="py-2 px-2 text-slate-600">{m.reason || '—'}</td>
                      <td className="py-2 px-2 text-slate-500">{m.performed_by_name}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pages={pages} total={total} onPage={setPage} />
          </>
        )}
      </Card>

      <Modal
        open={movModal.open}
        onClose={() => setMovModal({ open: false, row: null, type: 'issued' })}
        title={`Record Stock ${movModal.type.charAt(0).toUpperCase() + movModal.type.slice(1)}`}
      >
        {movModal.row && (
          <form onSubmit={submitMovement} className="space-y-4 text-xs">
            <div className="bg-slate-50 p-3 rounded-lg">
              <p className="font-semibold text-slate-900">{movModal.row.item_name} ({movModal.row.item_code})</p>
              <p className="text-slate-600 mt-0.5">{movModal.row.school_name} · Available Balance: <strong>{movModal.row.current_stock} {movModal.row.base_unit}s</strong></p>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">
                {movModal.type === 'adjusted' ? 'Signed Quantity (+ to add, − to deduct) *' : 'Quantity *'}
              </label>
              <input
                type="number"
                required
                min={movModal.type === 'adjusted' ? undefined : 1}
                value={movQty}
                onChange={(e) => setMovQty(Number(e.target.value))}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Reference Code</label>
              <input
                value={movRef}
                onChange={(e) => setMovRef(e.target.value)}
                placeholder="e.g. ISS-2026-014"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">
                Reason {movModal.type === 'adjusted' ? '*' : '(Optional)'}
              </label>
              <textarea
                rows={2}
                required={movModal.type === 'adjusted'}
                value={movReason}
                onChange={(e) => setMovReason(e.target.value)}
                placeholder="e.g. Issued to Physics Lab / Physical count correction"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setMovModal({ open: false, row: null, type: 'issued' })} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-lg font-semibold">Post Movement</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
