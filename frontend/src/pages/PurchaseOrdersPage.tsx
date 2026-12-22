import React, { useEffect, useState, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Plus, Eye, ShieldAlert, Printer, Trash2, CheckCircle, XCircle, Send } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { PurchaseOrder, School, Supplier, Item } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, Pagination, formatINR, formatDate } from '../components/ui';

export const PurchaseOrdersPage: React.FC = () => {
  const { user, hasRole } = useAuth();
  const [searchParams] = useSearchParams();
  const canCreate = hasRole('admin', 'purchase_officer');

  const [pos, setPos] = useState<PurchaseOrder[]>([]);
  const [schools, setSchools] = useState<School[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [items, setItems] = useState<Item[]>([]);
  const [statusFilter, setStatusFilter] = useState('all');
  const [pendingOnly, setPendingOnly] = useState(searchParams.get('pending_approval') === 'true');
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Create PO
  const [createOpen, setCreateOpen] = useState(false);
  const [cSchool, setCSchool] = useState('');
  const [cSupplier, setCSupplier] = useState('');
  const [cPromised, setCPromised] = useState('');
  const [cOther, setCOther] = useState(0);
  const [cNotes, setCNotes] = useState('');
  const [cLines, setCLines] = useState<Array<{ item_id: string; ordered_qty: number; unit_price: number; gst_rate: number }>>([
    { item_id: '', ordered_qty: 10, unit_price: 0, gst_rate: 12 },
  ]);

  // Detail & Actions
  const [detail, setDetail] = useState<PurchaseOrder | null>(null);
  const [actionComment, setActionComment] = useState('');

  useEffect(() => {
    Promise.all([
      api.get('/schools'),
      api.get('/suppliers'),
      api.get('/items', { params: { per_page: 250 } }),
    ]).then(([sRes, spRes, iRes]) => {
      const sc = sRes.data.schools || [];
      const sp = spRes.data.suppliers || [];
      setSchools(sc);
      setSuppliers(sp);
      setItems(iRes.data.items || []);
      if (sc.length) setCSchool(String(sc[0].id));
      if (sp.length) setCSupplier(String(sp[0].id));
    }).catch(() => {});
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/purchase-orders', {
        params: {
          status: statusFilter,
          pending_approval: pendingOnly ? 'true' : 'false',
          page,
          per_page: 25,
        },
      });
      setPos(res.data.purchase_orders || []);
      setPages(res.data.pages || 1);
      setTotal(res.data.total || 0);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, pendingOnly, page]);

  useEffect(() => {
    load();
  }, [load]);

  const openDetail = async (poId: number) => {
    try {
      const res = await api.get(`/purchase-orders/${poId}`);
      setDetail(res.data.purchase_order);
      setActionComment('');
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const handleSelectItem = (idx: number, itemId: string) => {
    const it = items.find((x) => String(x.id) === itemId);
    setCLines(
      cLines.map((ln, i) =>
        i === idx
          ? {
              ...ln,
              item_id: itemId,
              unit_price: it ? it.reference_unit_cost : 0,
              gst_rate: it ? it.standard_gst_rate : 12,
            }
          : ln
      )
    );
  };

  const draftGrandTotal = cLines.reduce((sum, l) => {
    const sub = l.ordered_qty * l.unit_price;
    return sum + sub + sub * (l.gst_rate / 100);
  }, 0) + Number(cOther || 0);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await api.post('/purchase-orders', {
        school_id: Number(cSchool),
        supplier_id: Number(cSupplier),
        promised_delivery_date: cPromised || null,
        other_charges: cOther,
        notes: cNotes,
        items: cLines.filter((l) => l.item_id).map((l) => ({
          item_id: Number(l.item_id),
          ordered_qty: l.ordered_qty,
          unit_price: l.unit_price,
          gst_rate: l.gst_rate,
        })),
      });
      setSuccess(`Created draft PO ${res.data.purchase_order.po_number}.`);
      setCreateOpen(false);
      setCLines([{ item_id: '', ordered_qty: 10, unit_price: 0, gst_rate: 12 }]);
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const handleApprove = async (decision: 'approved' | 'rejected') => {
    if (!detail) return;
    if (decision === 'rejected' && !actionComment.trim()) {
      setError('Rejection requires a reason/comment.');
      return;
    }
    setError('');
    try {
      const res = await api.post(`/purchase-orders/${detail.id}/approve`, {
        decision,
        comments: actionComment.trim() || (decision === 'approved' ? 'Approved' : ''),
      });
      setDetail(res.data.purchase_order);
      setSuccess(`PO ${detail.po_number} ${decision}.`);
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const handleStatus = async (status: string) => {
    if (!detail) return;
    if (status === 'cancelled' && !actionComment.trim()) {
      setError('Cancellation requires a reason.');
      return;
    }
    setError('');
    try {
      const res = await api.post(`/purchase-orders/${detail.id}/status`, {
        status,
        reason: actionComment.trim(),
      });
      setDetail(res.data.purchase_order);
      setSuccess(`PO ${detail.po_number} updated to ${status.replace(/_/g, ' ')}.`);
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Purchase Orders &amp; Approvals</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Orders strictly above ₹25,000 require assigned Principal approval · Internal tracking only (no supplier transmission)
          </p>
        </div>
        {canCreate && (
          <button
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold"
          >
            <Plus className="w-4 h-4" /> Create PO
          </button>
        )}
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      <Card>
        <div className="flex flex-wrap items-center gap-3 mb-4">
          <select
            value={statusFilter}
            onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
            className="px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
          >
            <option value="all">All Statuses</option>
            <option value="draft">Draft</option>
            <option value="approved">Approved</option>
            <option value="sent">Sent (Internal)</option>
            <option value="partly_received">Partly Received</option>
            <option value="received">Received</option>
            <option value="closed">Closed</option>
            <option value="cancelled">Cancelled</option>
          </select>
          <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 cursor-pointer">
            <input type="checkbox" checked={pendingOnly} onChange={(e) => { setPendingOnly(e.target.checked); setPage(1); }} />
            Awaiting Principal Approval (&gt;₹25,000)
          </label>
        </div>

        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2.5 px-2">PO #</th>
                    <th className="py-2.5 px-2">School</th>
                    <th className="py-2.5 px-2">Supplier</th>
                    <th className="py-2.5 px-2">Order Date</th>
                    <th className="py-2.5 px-2">Promised</th>
                    <th className="py-2.5 px-2 text-right">Total (INR)</th>
                    <th className="py-2.5 px-2">Approval</th>
                    <th className="py-2.5 px-2">Status</th>
                    <th className="py-2.5 px-2 text-right">View</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {pos.map((po) => (
                    <tr key={po.id} className="hover:bg-slate-50">
                      <td className="py-2.5 px-2 font-mono font-semibold text-navy-700">{po.po_number}</td>
                      <td className="py-2.5 px-2 font-mono text-[11px] text-slate-600">{po.school_code}</td>
                      <td className="py-2.5 px-2 font-medium text-slate-900">{po.supplier_name}</td>
                      <td className="py-2.5 px-2">{formatDate(po.order_date)}</td>
                      <td className="py-2.5 px-2">{formatDate(po.promised_delivery_date)}</td>
                      <td className="py-2.5 px-2 text-right font-bold text-slate-900">{formatINR(po.grand_total)}</td>
                      <td className="py-2.5 px-2">
                        {po.requires_principal_approval ? (
                          po.is_principal_approved ? (
                            <span className="text-[11px] text-emerald-700 font-medium">Principal Approved</span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-[11px] text-amber-700 font-semibold">
                              <ShieldAlert className="w-3.5 h-3.5" /> Needs Principal
                            </span>
                          )
                        ) : (
                          <span className="text-[11px] text-slate-400">Standard (≤₹25k)</span>
                        )}
                      </td>
                      <td className="py-2.5 px-2"><StatusBadge status={po.status} /></td>
                      <td className="py-2.5 px-2 text-right">
                        <button
                          onClick={() => openDetail(po.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 hover:bg-slate-100 text-[11px] font-medium"
                        >
                          <Eye className="w-3 h-3" /> Open
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pages={pages} total={total} onPage={setPage} />
          </>
        )}
      </Card>

      {/* Create PO Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Purchase Order (Draft)" size="xl">
        <form onSubmit={handleCreate} className="space-y-4 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">School *</label>
              <select required value={cSchool} onChange={(e) => setCSchool(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
                {schools.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Supplier *</label>
              <select required value={cSupplier} onChange={(e) => setCSupplier(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
                {suppliers.map((sp) => <option key={sp.id} value={sp.id}>{sp.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Promised Delivery Date</label>
              <input type="date" value={cPromised} onChange={(e) => setCPromised(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Freight / Other Charges</label>
              <input type="number" step="0.01" min={0} value={cOther} onChange={(e) => setCOther(Number(e.target.value))} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="font-semibold text-slate-700">Order Lines</label>
              <button
                type="button"
                onClick={() => setCLines([...cLines, { item_id: '', ordered_qty: 10, unit_price: 0, gst_rate: 12 }])}
                className="text-blue-600 font-semibold"
              >
                + Add Line
              </button>
            </div>
            {cLines.map((ln, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                <select
                  required
                  value={ln.item_id}
                  onChange={(e) => handleSelectItem(idx, e.target.value)}
                  className="col-span-5 px-2 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="">Select item...</option>
                  {items.map((it) => <option key={it.id} value={it.id}>{it.item_code} — {it.name}</option>)}
                </select>
                <input
                  type="number" min={1} required value={ln.ordered_qty} placeholder="Qty"
                  onChange={(e) => setCLines(cLines.map((x, i) => i === idx ? { ...x, ordered_qty: Number(e.target.value) } : x))}
                  className="col-span-2 px-2 py-2 border border-slate-300 rounded-lg"
                />
                <input
                  type="number" step="0.01" min={0} required value={ln.unit_price} placeholder="Unit ₹"
                  onChange={(e) => setCLines(cLines.map((x, i) => i === idx ? { ...x, unit_price: Number(e.target.value) } : x))}
                  className="col-span-2 px-2 py-2 border border-slate-300 rounded-lg"
                />
                <input
                  type="number" step="0.01" min={0} required value={ln.gst_rate} placeholder="GST%"
                  onChange={(e) => setCLines(cLines.map((x, i) => i === idx ? { ...x, gst_rate: Number(e.target.value) } : x))}
                  className="col-span-2 px-2 py-2 border border-slate-300 rounded-lg"
                />
                <button type="button" onClick={() => cLines.length > 1 && setCLines(cLines.filter((_, i) => i !== idx))} className="col-span-1 text-rose-500 flex justify-center">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-lg bg-slate-50 border border-slate-200">
            <div>
              <p className="font-semibold text-slate-800">Estimated Total (incl. GST &amp; charges): {formatINR(draftGrandTotal)}</p>
              {draftGrandTotal > 25000 ? (
                <p className="text-[11px] text-amber-700 font-semibold mt-0.5">Exceeds ₹25,000 — Assigned Principal approval will be required before sending.</p>
              ) : (
                <p className="text-[11px] text-emerald-700 mt-0.5">At or below ₹25,000 — Standard approval workflow applies.</p>
              )}
            </div>
            <div className="flex gap-2">
              <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
              <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-lg font-semibold">Save Draft PO</button>
            </div>
          </div>
        </form>
      </Modal>

      {/* PO Detail & Workflow Modal */}
      <Modal open={!!detail} onClose={() => setDetail(null)} title={detail ? `Purchase Order ${detail.po_number}` : ''} size="xl">
        {detail && (
          <div className="space-y-4 text-xs print-full">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-50 p-3.5 rounded-lg">
              <div><p className="text-slate-500">School</p><p className="font-semibold">{detail.school_name}</p></div>
              <div><p className="text-slate-500">Supplier</p><p className="font-semibold">{detail.supplier_name}</p></div>
              <div><p className="text-slate-500">Status</p><div className="mt-0.5"><StatusBadge status={detail.status} /></div></div>
              <div><p className="text-slate-500">Grand Total</p><p className="font-bold text-base text-navy-900">{formatINR(detail.grand_total)}</p></div>
            </div>

            {detail.requires_principal_approval && !detail.is_principal_approved && (
              <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 shrink-0" />
                This PO totals {formatINR(detail.grand_total)} (strictly greater than ₹25,000). Approval from the assigned Principal of {detail.school_name} is required before it can be marked Sent.
              </div>
            )}

            <div className="overflow-x-auto border border-slate-200 rounded-lg">
              <table className="w-full">
                <thead className="bg-slate-50 text-left text-slate-500">
                  <tr>
                    <th className="p-2">Item</th>
                    <th className="p-2 text-right">Ordered</th>
                    <th className="p-2 text-right">Received</th>
                    <th className="p-2 text-right">Remaining</th>
                    <th className="p-2 text-right">Unit Price</th>
                    <th className="p-2 text-right">GST%</th>
                    <th className="p-2 text-right">Line Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {detail.items?.map((ln) => (
                    <tr key={ln.id}>
                      <td className="p-2 font-medium">{ln.item_code} — {ln.item_name}</td>
                      <td className="p-2 text-right">{ln.ordered_qty}</td>
                      <td className="p-2 text-right text-emerald-700 font-semibold">{ln.received_qty}</td>
                      <td className="p-2 text-right">{ln.remaining_qty}</td>
                      <td className="p-2 text-right">{formatINR(ln.unit_price)}</td>
                      <td className="p-2 text-right">{ln.gst_rate}%</td>
                      <td className="p-2 text-right font-semibold">{formatINR(ln.line_total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex flex-col items-end text-xs space-y-1">
              <p>Subtotal: <strong>{formatINR(detail.subtotal)}</strong></p>
              <p>GST Total: <strong>{formatINR(detail.gst_total)}</strong></p>
              <p>Other Charges: <strong>{formatINR(detail.other_charges)}</strong></p>
              <p className="text-sm font-bold text-navy-900">Grand Total: {formatINR(detail.grand_total)}</p>
            </div>

            {/* Action Panel */}
            <div className="no-print border-t border-slate-200 pt-4 space-y-3">
              <input
                value={actionComment}
                onChange={(e) => setActionComment(e.target.value)}
                placeholder="Approval comment / rejection or cancellation reason..."
                className="w-full px-3 py-2 border border-slate-300 rounded-lg"
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 font-semibold"
                >
                  <Printer className="w-3.5 h-3.5" /> Print PO
                </button>
                <div className="flex flex-wrap gap-2">
                  {detail.status === 'draft' && (
                    (!detail.requires_principal_approval && hasRole('purchase_officer', 'admin')) ||
                    (detail.requires_principal_approval && hasRole('principal') && user?.assigned_school_id === detail.school_id)
                  ) && (
                    <>
                      <button onClick={() => handleApprove('approved')} className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-emerald-600 text-white font-semibold">
                        <CheckCircle className="w-3.5 h-3.5" /> Approve PO
                      </button>
                      <button onClick={() => handleApprove('rejected')} className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-rose-600 text-white font-semibold">
                        <XCircle className="w-3.5 h-3.5" /> Reject
                      </button>
                    </>
                  )}
                  {detail.status === 'approved' && canCreate && (
                    <button onClick={() => handleStatus('sent')} className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-blue-600 text-white font-semibold">
                      <Send className="w-3.5 h-3.5" /> Mark as Sent (Internal)
                    </button>
                  )}
                  {detail.status === 'received' && canCreate && (
                    <button onClick={() => handleStatus('closed')} className="px-3 py-2 rounded-lg bg-slate-800 text-white font-semibold">
                      Close PO
                    </button>
                  )}
                  {['draft', 'approved', 'sent', 'partly_received'].includes(detail.status) && canCreate && (
                    <button onClick={() => handleStatus('cancelled')} className="px-3 py-2 rounded-lg border border-rose-300 text-rose-700 font-semibold hover:bg-rose-50">
                      Cancel PO
                    </button>
                  )}
                </div>
              </div>
            </div>

            {detail.approvals && detail.approvals.length > 0 && (
              <div className="pt-2">
                <h4 className="font-semibold text-slate-800 mb-1.5">Approval History</h4>
                <div className="space-y-1.5">
                  {detail.approvals.map((a) => (
                    <div key={a.id} className="p-2 rounded bg-slate-50 border border-slate-100 flex items-center justify-between gap-2">
                      <div>
                        <StatusBadge status={a.decision} />
                        <span className="ml-2 font-medium">{a.approver_name}</span>
                        <span className="ml-2 text-slate-500">— {a.comments}</span>
                      </div>
                      <span className="text-[11px] text-slate-400">{formatDate(a.decided_at)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};
