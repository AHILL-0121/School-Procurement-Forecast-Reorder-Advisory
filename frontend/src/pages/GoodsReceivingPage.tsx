import React, { useEffect, useState } from 'react';
import { PackageCheck } from 'lucide-react';
import api, { getApiError } from '../services/api';
import type { PurchaseOrder, GoodsReceipt } from '../types';
import { Card, StatusBadge, LoadingState, ErrorBanner, SuccessBanner, EmptyState, formatDate } from '../components/ui';

export const GoodsReceivingPage: React.FC = () => {
  const [eligiblePos, setEligiblePos] = useState<PurchaseOrder[]>([]);
  const [grns, setGrns] = useState<GoodsReceipt[]>([]);
  const [selectedPoId, setSelectedPoId] = useState<string>('');
  const [selectedPo, setSelectedPo] = useState<PurchaseOrder | null>(null);
  const [deliveryNote, setDeliveryNote] = useState('');
  const [receiptDate, setReceiptDate] = useState(new Date().toISOString().slice(0, 10));
  const [lineInputs, setLineInputs] = useState<Record<number, { accepted: number; rejected: number; reason: string }>>({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const [sentRes, partRes, grnRes] = await Promise.all([
        api.get('/purchase-orders', { params: { status: 'sent', per_page: 100 } }),
        api.get('/purchase-orders', { params: { status: 'partly_received', per_page: 100 } }),
        api.get('/goods-receipts'),
      ]);
      const combined = [...(sentRes.data.purchase_orders || []), ...(partRes.data.purchase_orders || [])];
      setEligiblePos(combined);
      setGrns(grnRes.data.goods_receipts || []);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const pickPo = async (poId: string) => {
    setSelectedPoId(poId);
    if (!poId) {
      setSelectedPo(null);
      return;
    }
    try {
      const res = await api.get(`/purchase-orders/${poId}`);
      const po: PurchaseOrder = res.data.purchase_order;
      setSelectedPo(po);
      const init: Record<number, { accepted: number; rejected: number; reason: string }> = {};
      po.items?.forEach((ln) => {
        init[ln.id] = { accepted: 0, rejected: 0, reason: '' };
      });
      setLineInputs(init);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const handleReceive = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPo) return;
    setError('');
    setSuccess('');
    try {
      const payload = {
        purchase_order_id: selectedPo.id,
        receipt_date: receiptDate,
        delivery_note_ref: deliveryNote,
        items: Object.entries(lineInputs).map(([poiId, v]) => ({
          purchase_order_item_id: Number(poiId),
          accepted_qty: v.accepted,
          rejected_qty: v.rejected,
          rejection_reason: v.reason,
        })),
      };
      const res = await api.post('/goods-receipts', payload);
      setSuccess(
        `Posted ${res.data.goods_receipt.grn_number}! PO ${selectedPo.po_number} status is now '${res.data.purchase_order.status.replace(/_/g, ' ')}'. Inventory updated for accepted goods only.`
      );
      setSelectedPo(null);
      setSelectedPoId('');
      setDeliveryNote('');
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Goods Receiving (GRN)</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Supports partial deliveries · Prevents over-receipt · Only accepted goods increase school inventory
        </p>
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      <Card title="Record Incoming Delivery" subtitle="Select a Sent or Partly Received purchase order">
        {loading ? (
          <LoadingState />
        ) : eligiblePos.length === 0 ? (
          <EmptyState title="No pending deliveries" description="There are currently no Sent or Partly Received POs awaiting delivery in your school." />
        ) : (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Purchase Order *</label>
                <select
                  value={selectedPoId}
                  onChange={(e) => pickPo(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="">Select PO...</option>
                  {eligiblePos.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.po_number} — {p.school_code} — {p.supplier_name} ({p.status.replace(/_/g, ' ')})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Receipt Date *</label>
                <input type="date" value={receiptDate} onChange={(e) => setReceiptDate(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Delivery Note / Challan Ref</label>
                <input value={deliveryNote} onChange={(e) => setDeliveryNote(e.target.value)} placeholder="e.g. DN-2026-441" className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
              </div>
            </div>

            {selectedPo && (
              <form onSubmit={handleReceive} className="space-y-3">
                <div className="overflow-x-auto border border-slate-200 rounded-lg">
                  <table className="w-full">
                    <thead className="bg-slate-50 text-left text-slate-500">
                      <tr>
                        <th className="p-2.5">Item</th>
                        <th className="p-2.5 text-right">Ordered</th>
                        <th className="p-2.5 text-right">Prev. Received</th>
                        <th className="p-2.5 text-right">Remaining</th>
                        <th className="p-2.5 text-right">Accepted Now</th>
                        <th className="p-2.5 text-right">Rejected / Damaged</th>
                        <th className="p-2.5">Rejection Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {selectedPo.items?.map((ln) => (
                        <tr key={ln.id}>
                          <td className="p-2.5 font-medium">{ln.item_code} — {ln.item_name}</td>
                          <td className="p-2.5 text-right">{ln.ordered_qty}</td>
                          <td className="p-2.5 text-right text-emerald-700">{ln.received_qty}</td>
                          <td className="p-2.5 text-right font-bold">{ln.remaining_qty}</td>
                          <td className="p-2.5 text-right">
                            <input
                              type="number"
                              min={0}
                              value={lineInputs[ln.id]?.accepted ?? 0}
                              onChange={(e) => setLineInputs({
                                ...lineInputs,
                                [ln.id]: { ...lineInputs[ln.id], accepted: Number(e.target.value) },
                              })}
                              className="w-20 px-2 py-1 border border-slate-300 rounded text-right"
                            />
                          </td>
                          <td className="p-2.5 text-right">
                            <input
                              type="number"
                              min={0}
                              value={lineInputs[ln.id]?.rejected ?? 0}
                              onChange={(e) => setLineInputs({
                                ...lineInputs,
                                [ln.id]: { ...lineInputs[ln.id], rejected: Number(e.target.value) },
                              })}
                              className="w-20 px-2 py-1 border border-slate-300 rounded text-right"
                            />
                          </td>
                          <td className="p-2.5">
                            <input
                              value={lineInputs[ln.id]?.reason ?? ''}
                              onChange={(e) => setLineInputs({
                                ...lineInputs,
                                [ln.id]: { ...lineInputs[ln.id], reason: e.target.value },
                              })}
                              placeholder="If damaged"
                              className="w-full px-2 py-1 border border-slate-300 rounded"
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="flex justify-end">
                  <button type="submit" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold">
                    <PackageCheck className="w-4 h-4" /> Post Goods Receipt &amp; Update Stock
                  </button>
                </div>
              </form>
            )}
          </div>
        )}
      </Card>

      <Card title="Recent Goods Receipt Notes (GRN)">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-slate-500 border-b border-slate-200">
                <th className="py-2 px-2">GRN #</th>
                <th className="py-2 px-2">PO #</th>
                <th className="py-2 px-2">School</th>
                <th className="py-2 px-2">Date</th>
                <th className="py-2 px-2">Delivery Note</th>
                <th className="py-2 px-2">Received By</th>
                <th className="py-2 px-2">Items</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {grns.slice(0, 20).map((g) => (
                <tr key={g.id} className="hover:bg-slate-50">
                  <td className="py-2 px-2 font-mono font-semibold text-navy-700">{g.grn_number}</td>
                  <td className="py-2 px-2 font-mono">{g.po_number}</td>
                  <td className="py-2 px-2">{g.school_name}</td>
                  <td className="py-2 px-2">{formatDate(g.receipt_date)}</td>
                  <td className="py-2 px-2 text-slate-500">{g.delivery_note_ref || '—'}</td>
                  <td className="py-2 px-2">{g.received_by_name}</td>
                  <td className="py-2 px-2">
                    {g.items?.map((it) => (
                      <span key={it.id} className="inline-block mr-1.5 mb-0.5 px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[10px]">
                        {it.item_name}: +{it.accepted_qty}
                      </span>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
