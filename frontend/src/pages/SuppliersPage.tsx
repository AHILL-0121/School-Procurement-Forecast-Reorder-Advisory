import React, { useEffect, useState, useCallback } from 'react';
import { Plus, RefreshCw, Scale, Eye, Award } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { Supplier, Item } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, formatINR, formatDate } from '../components/ui';

export const SuppliersPage: React.FC = () => {
  const { hasRole } = useAuth();
  const canEdit = hasRole('admin', 'purchase_officer');

  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [allItems, setAllItems] = useState<Item[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    supplier_code: '', name: '', gstin: '', contact_person: '', email: '', phone: '', address: '', payment_terms: 'Net 30 Days',
  });

  const [detail, setDetail] = useState<Supplier | null>(null);
  const [mapItemId, setMapItemId] = useState('');
  const [mapLead, setMapLead] = useState(7);
  const [mapPrice, setMapPrice] = useState(100);
  const [mapGst, setMapGst] = useState(12);

  // Supplier Recommendation Comparison
  const [compareItemId, setCompareItemId] = useState('');
  const [compareReqDate, setCompareReqDate] = useState('');
  const [compareResult, setCompareResult] = useState<any>(null);

  const loadSuppliers = useCallback(async () => {
    setLoading(true);
    try {
      const [sRes, iRes] = await Promise.all([
        api.get('/suppliers'),
        api.get('/items', { params: { per_page: 250 } }),
      ]);
      setSuppliers(sRes.data.suppliers || []);
      setAllItems(iRes.data.items || []);
      if (!compareItemId && iRes.data.items?.length) {
        setCompareItemId(String(iRes.data.items[0].id));
      }
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSuppliers();
  }, [loadSuppliers]);

  const openDetail = async (spId: number) => {
    try {
      const res = await api.get(`/suppliers/${spId}`);
      setDetail(res.data.supplier);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await api.post('/suppliers', form);
      setSuccess(`Supplier '${form.name}' added.`);
      setCreateOpen(false);
      setForm({ supplier_code: '', name: '', gstin: '', contact_person: '', email: '', phone: '', address: '', payment_terms: 'Net 30 Days' });
      loadSuppliers();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const handleMapItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || !mapItemId) return;
    try {
      await api.post(`/suppliers/${detail.id}/items`, {
        item_id: Number(mapItemId),
        lead_time_days: mapLead,
        base_price_excl_gst: mapPrice,
        gst_rate: mapGst,
      });
      setSuccess('Supplier-item mapping saved.');
      openDetail(detail.id);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const runEval = async () => {
    try {
      await api.post('/suppliers/evaluate');
      setSuccess('Supplier delivery & price performance recalculated.');
      loadSuppliers();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const runCompare = async () => {
    if (!compareItemId) return;
    setError('');
    try {
      const res = await api.get(`/suppliers/compare-item/${compareItemId}`, {
        params: compareReqDate ? { required_by_date: compareReqDate } : {},
      });
      setCompareResult(res.data);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Suppliers &amp; Recommendations</h1>
          <p className="text-xs text-slate-500 mt-0.5">{suppliers.length} registered suppliers with delivery performance tracking</p>
        </div>
        {canEdit && (
          <div className="flex items-center gap-2">
            <button
              onClick={runEval}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Recalculate Scores
            </button>
            <button
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-semibold"
            >
              <Plus className="w-4 h-4" /> Add Supplier
            </button>
          </div>
        )}
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      {/* Supplier Recommendation Engine */}
      <Card
        title="Supplier Comparison & Recommendation Engine"
        subtitle="Compares GST-inclusive base-unit price, pack size, delivery lead time vs required date, and historical on-time rate"
      >
        <div className="flex flex-wrap items-end gap-3 mb-4">
          <div className="flex-1 min-w-[240px]">
            <label className="block text-[11px] font-medium text-slate-500 mb-1">Select Item to Compare</label>
            <select
              value={compareItemId}
              onChange={(e) => setCompareItemId(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
            >
              {allItems.map((it) => (
                <option key={it.id} value={it.id}>{it.item_code} — {it.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500 mb-1">Required By Date (Optional)</label>
            <input
              type="date"
              value={compareReqDate}
              onChange={(e) => setCompareReqDate(e.target.value)}
              className="px-3 py-2 text-xs border border-slate-300 rounded-lg"
            />
          </div>
          <button
            onClick={runCompare}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
          >
            <Scale className="w-4 h-4" /> Compare Suppliers
          </button>
        </div>

        {compareResult && (
          <div className="space-y-3">
            <div className="p-3.5 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-900">
              <div className="flex items-start gap-2">
                <Award className="w-4 h-4 text-blue-700 mt-0.5 shrink-0" />
                <div>
                  <p className="font-semibold">Recommendation Explanation &amp; Trade-Offs</p>
                  <p className="mt-1">{compareResult.explanation}</p>
                </div>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2 px-2">Supplier</th>
                    <th className="py-2 px-2 text-right">Price Excl. GST</th>
                    <th className="py-2 px-2 text-right">GST</th>
                    <th className="py-2 px-2 text-right">Effective Incl. GST</th>
                    <th className="py-2 px-2 text-right">Lead Time</th>
                    <th className="py-2 px-2">Expected Arrival</th>
                    <th className="py-2 px-2 text-right">On-Time Rate (n)</th>
                    <th className="py-2 px-2 text-right">Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {compareResult.suppliers.map((c: any) => {
                    const isRec = c.supplier_id === compareResult.recommended_supplier_id;
                    return (
                      <tr key={c.supplier_id} className={isRec ? 'bg-emerald-50/60' : 'hover:bg-slate-50'}>
                        <td className="py-2.5 px-2 font-medium text-slate-900">
                          {c.supplier_name}
                          {isRec && <span className="ml-2 px-1.5 py-0.5 text-[10px] rounded bg-emerald-600 text-white font-semibold">Recommended</span>}
                          <p className="text-[10px] text-slate-500">Pack: {c.pack_size} · MOQ: {c.moq} · {c.price_source}</p>
                        </td>
                        <td className="py-2.5 px-2 text-right">{formatINR(c.unit_price_excl_gst)}</td>
                        <td className="py-2.5 px-2 text-right">{c.gst_rate}%</td>
                        <td className="py-2.5 px-2 text-right font-semibold text-navy-800">{formatINR(c.effective_price_incl_gst)}</td>
                        <td className="py-2.5 px-2 text-right">{c.lead_time_days}d</td>
                        <td className="py-2.5 px-2">
                          {formatDate(c.expected_arrival_date)}
                          {compareResult.required_by_date && (
                            <span className={`ml-1.5 text-[10px] font-semibold ${c.meets_required_date ? 'text-emerald-700' : 'text-rose-600'}`}>
                              {c.meets_required_date ? 'Meets' : 'Late'}
                            </span>
                          )}
                        </td>
                        <td className="py-2.5 px-2 text-right">
                          {c.on_time_delivery_rate !== null ? `${c.on_time_delivery_rate}%` : 'N/A'}
                          <span className="text-slate-400 ml-1">(n={c.completed_orders_sample})</span>
                        </td>
                        <td className="py-2.5 px-2 text-right font-bold">{c.composite_score}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>

      {/* Supplier Directory */}
      <Card title="Registered Suppliers">
        {loading ? (
          <LoadingState />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2.5 px-2">Code</th>
                  <th className="py-2.5 px-2">Supplier Name</th>
                  <th className="py-2.5 px-2">GSTIN</th>
                  <th className="py-2.5 px-2">Payment Terms</th>
                  <th className="py-2.5 px-2 text-right">Items</th>
                  <th className="py-2.5 px-2 text-right">On-Time Rate</th>
                  <th className="py-2.5 px-2 text-right">Late Orders</th>
                  <th className="py-2.5 px-2">Status</th>
                  <th className="py-2.5 px-2 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {suppliers.map((sp) => (
                  <tr key={sp.id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-2 font-mono font-semibold text-navy-700">{sp.supplier_code}</td>
                    <td className="py-2.5 px-2">
                      <p className="font-medium text-slate-900">{sp.name}</p>
                      <p className="text-[11px] text-slate-500">{sp.contact_person} · {sp.phone}</p>
                    </td>
                    <td className="py-2.5 px-2 font-mono text-[11px] text-slate-600">{sp.gstin || '—'}</td>
                    <td className="py-2.5 px-2 text-slate-600">{sp.payment_terms}</td>
                    <td className="py-2.5 px-2 text-right font-medium">{sp.item_count}</td>
                    <td className="py-2.5 px-2 text-right">
                      {sp.performance?.on_time_rate !== null && sp.performance?.on_time_rate !== undefined ? (
                        <span className="font-semibold text-slate-900">
                          {sp.performance.on_time_rate}%
                          <span className="text-slate-400 font-normal ml-1">(n={sp.performance.total_completed_orders})</span>
                        </span>
                      ) : 'N/A'}
                    </td>
                    <td className="py-2.5 px-2 text-right text-rose-600 font-semibold">{sp.performance?.late_orders ?? 0}</td>
                    <td className="py-2.5 px-2"><StatusBadge status={sp.is_active ? 'active' : 'inactive'} /></td>
                    <td className="py-2.5 px-2 text-right">
                      <button
                        onClick={() => openDetail(sp.id)}
                        className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 hover:bg-slate-100 text-[11px] font-medium"
                      >
                        <Eye className="w-3 h-3" /> View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Create Supplier Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Add Supplier" size="lg">
        <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Supplier Code *</label>
            <input required value={form.supplier_code} onChange={(e) => setForm({ ...form, supplier_code: e.target.value })} placeholder="SUP-11" className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Supplier Name *</label>
            <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">GSTIN (15 chars)</label>
            <input value={form.gstin} onChange={(e) => setForm({ ...form, gstin: e.target.value })} placeholder="27AABCA1234F1Z5" className="w-full px-3 py-2 border border-slate-300 rounded-lg font-mono" />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Payment Terms</label>
            <input value={form.payment_terms} onChange={(e) => setForm({ ...form, payment_terms: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Contact Person</label>
            <input value={form.contact_person} onChange={(e) => setForm({ ...form, contact_person: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Phone</label>
            <input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Email</label>
            <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Address</label>
            <input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-lg font-semibold">Create Supplier</button>
          </div>
        </form>
      </Modal>

      {/* Supplier Detail Modal */}
      <Modal open={!!detail} onClose={() => setDetail(null)} title={detail ? `${detail.name} (${detail.supplier_code})` : ''} size="xl">
        {detail && (
          <div className="space-y-5 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-50 p-3 rounded-lg">
              <div><p className="text-slate-500">GSTIN</p><p className="font-mono font-semibold">{detail.gstin || '—'}</p></div>
              <div><p className="text-slate-500">Payment Terms</p><p className="font-semibold">{detail.payment_terms}</p></div>
              <div><p className="text-slate-500">On-Time Rate</p><p className="font-semibold">{detail.performance?.on_time_rate ?? 'N/A'}% (n={detail.performance?.total_completed_orders ?? 0})</p></div>
              <div><p className="text-slate-500">Avg Delay</p><p className="font-semibold">{detail.performance?.avg_delay_days ?? 0} days</p></div>
            </div>

            {canEdit && (
              <form onSubmit={handleMapItem} className="p-3 rounded-lg border border-slate-200 flex flex-wrap items-end gap-3">
                <div className="flex-1 min-w-[180px]">
                  <label className="block font-semibold text-slate-600 mb-1">Assign / Update Item</label>
                  <select required value={mapItemId} onChange={(e) => setMapItemId(e.target.value)} className="w-full px-2 py-1.5 border border-slate-300 rounded">
                    <option value="">Select item...</option>
                    {allItems.map((it) => <option key={it.id} value={it.id}>{it.item_code} — {it.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">Lead (days)</label>
                  <input type="number" min={1} value={mapLead} onChange={(e) => setMapLead(Number(e.target.value))} className="w-20 px-2 py-1.5 border border-slate-300 rounded" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">Price Excl GST</label>
                  <input type="number" step="0.01" min={0} value={mapPrice} onChange={(e) => setMapPrice(Number(e.target.value))} className="w-24 px-2 py-1.5 border border-slate-300 rounded" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-600 mb-1">GST %</label>
                  <input type="number" step="0.01" min={0} value={mapGst} onChange={(e) => setMapGst(Number(e.target.value))} className="w-16 px-2 py-1.5 border border-slate-300 rounded" />
                </div>
                <button type="submit" className="px-3 py-1.5 rounded bg-blue-600 text-white font-semibold">Save Mapping</button>
              </form>
            )}

            <div>
              <h4 className="font-semibold text-slate-800 mb-2">Mapped Items ({detail.items?.length || 0})</h4>
              <div className="max-h-52 overflow-y-auto border border-slate-200 rounded-lg">
                <table className="w-full">
                  <thead className="bg-slate-50 sticky top-0 text-left text-slate-500">
                    <tr><th className="p-2">Item</th><th className="p-2 text-right">Lead Time</th><th className="p-2 text-right">Price Excl</th><th className="p-2 text-right">Price Incl GST</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {detail.items?.map((si) => (
                      <tr key={si.id}><td className="p-2">{si.item_code} — {si.item_name}</td><td className="p-2 text-right">{si.lead_time_days}d</td><td className="p-2 text-right">{formatINR(si.base_price_excl_gst)}</td><td className="p-2 text-right font-semibold">{formatINR(si.price_incl_gst)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <h4 className="font-semibold text-slate-800 mb-2">Recent Purchase History</h4>
              <div className="max-h-48 overflow-y-auto border border-slate-200 rounded-lg">
                <table className="w-full">
                  <thead className="bg-slate-50 sticky top-0 text-left text-slate-500">
                    <tr><th className="p-2">PO #</th><th className="p-2">School</th><th className="p-2">Order Date</th><th className="p-2">Promised</th><th className="p-2">Status</th><th className="p-2 text-right">Total</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {detail.purchase_history?.map((po) => (
                      <tr key={po.id}><td className="p-2 font-mono">{po.po_number}</td><td className="p-2">{po.school_code}</td><td className="p-2">{formatDate(po.order_date)}</td><td className="p-2">{formatDate(po.promised_delivery_date)}</td><td className="p-2"><StatusBadge status={po.status} /></td><td className="p-2 text-right font-semibold">{formatINR(po.grand_total)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
