import React, { useEffect, useState, useCallback } from 'react';
import { Upload, AlertTriangle, CheckCircle2, Eye, FileText, ScanLine, Scale } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { Quotation, Item, Supplier } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, formatINR, formatDate } from '../components/ui';

export const QuotationsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const canEdit = hasRole('admin', 'purchase_officer');

  const [quotations, setQuotations] = useState<Quotation[]>([]);
  const [items, setItems] = useState<Item[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [prs, setPrs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [flaggedOnly, setFlaggedOnly] = useState(false);

  // Upload
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadPrId, setUploadPrId] = useState('');
  const [uploadSupId, setUploadSupId] = useState('');
  const [uploading, setUploading] = useState(false);

  // Detail & Verification
  const [selected, setSelected] = useState<Quotation | null>(null);
  const [editLines, setEditLines] = useState<any[]>([]);
  const [editSupId, setEditSupId] = useState('');
  const [editValDate, setEditValDate] = useState('');

  // Comparison
  const [compareItemId, setCompareItemId] = useState('');
  const [comparisons, setComparisons] = useState<any[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [qRes, iRes, spRes, prRes] = await Promise.all([
        api.get('/quotations', { params: { flagged_only: flaggedOnly ? 'true' : 'false' } }),
        api.get('/items', { params: { per_page: 250 } }),
        api.get('/suppliers'),
        canEdit ? api.get('/purchase-requests') : Promise.resolve({ data: { purchase_requests: [] } }),
      ]);
      setQuotations(qRes.data.quotations || []);
      setItems(iRes.data.items || []);
      setSuppliers(spRes.data.suppliers || []);
      setPrs(prRes.data.purchase_requests || []);
      if (!compareItemId && iRes.data.items?.length) {
        setCompareItemId(String(iRes.data.items[0].id));
      }
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, [flaggedOnly]);

  useEffect(() => {
    load();
  }, [load]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;
    setUploading(true);
    setError('');
    const fd = new FormData();
    fd.append('file', uploadFile);
    if (uploadPrId) fd.append('purchase_request_id', uploadPrId);
    if (uploadSupId) fd.append('supplier_id', uploadSupId);
    try {
      const res = await api.post('/quotations/upload', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setSuccess(`Uploaded & processed ${res.data.quotation.quotation_number} (${res.data.quotation.extraction_status}).`);
      setUploadOpen(false);
      setUploadFile(null);
      openDetail(res.data.quotation);
      load();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setUploading(false);
    }
  };

  const openDetail = (q: Quotation) => {
    setSelected(q);
    setEditSupId(q.supplier_id ? String(q.supplier_id) : '');
    setEditValDate(q.validity_date || '');
    setEditLines(
      (q.items || []).map((ln) => ({
        id: ln.id,
        raw_description: ln.raw_description,
        matched_item_id: ln.matched_item_id ? String(ln.matched_item_id) : '',
        unit: ln.unit || 'piece',
        quantity: ln.quantity,
        unit_price: ln.unit_price,
        gst_rate: ln.gst_rate,
        gst_inclusive: ln.gst_inclusive,
        line_total: ln.line_total,
        match_confidence: ln.match_confidence,
        validation_flags: ln.validation_flags || [],
      }))
    );
  };

  const handleVerify = async () => {
    if (!selected) return;
    setError('');
    try {
      const res = await api.put(`/quotations/${selected.id}/verify`, {
        supplier_id: editSupId ? Number(editSupId) : null,
        validity_date: editValDate || null,
        items: editLines.map((l) => ({
          id: l.id,
          raw_description: l.raw_description,
          matched_item_id: l.matched_item_id ? Number(l.matched_item_id) : null,
          unit: l.unit,
          quantity: l.quantity,
          unit_price: l.unit_price,
          gst_rate: l.gst_rate,
          gst_inclusive: l.gst_inclusive,
          line_total: l.line_total,
        })),
      });
      setSelected(res.data.quotation);
      setSuccess(`Verified & re-validated ${selected.quotation_number}.`);
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const runComparison = async () => {
    if (!compareItemId) return;
    try {
      const res = await api.get('/quotations/compare', { params: { item_id: compareItemId } });
      setComparisons(res.data.comparisons || []);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const openOriginalFile = async (qId: number, filename: string) => {
    try {
      const res = await api.get(`/quotations/${qId}/file`, { responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      window.open(url, '_blank');
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Quotations, OCR &amp; Price Fairness</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            PyMuPDF extraction + OpenCV/Tesseract OCR · Advisory flags for &gt;15% price variance, expiry &amp; arithmetic errors
          </p>
        </div>
        {canEdit && (
          <button
            onClick={() => setUploadOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold"
          >
            <Upload className="w-4 h-4" /> Upload Quotation
          </button>
        )}
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      {/* Side-by-side comparison */}
      <Card title="Compare Supplier Quotations by Item" subtitle="Normalized effective price per base unit including GST">
        <div className="flex flex-wrap items-end gap-3 mb-3">
          <div className="flex-1 min-w-[220px]">
            <select
              value={compareItemId}
              onChange={(e) => setCompareItemId(e.target.value)}
              className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
            >
              {items.map((it) => <option key={it.id} value={it.id}>{it.item_code} — {it.name}</option>)}
            </select>
          </div>
          <button onClick={runComparison} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-semibold">
            <Scale className="w-4 h-4" /> Compare Quotes
          </button>
        </div>
        {comparisons.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 px-2">Quote #</th>
                  <th className="py-2 px-2">Supplier</th>
                  <th className="py-2 px-2 text-right">Unit Price</th>
                  <th className="py-2 px-2 text-right">GST</th>
                  <th className="py-2 px-2 text-right">Effective Incl. GST</th>
                  <th className="py-2 px-2 text-right">Lead Time</th>
                  <th className="py-2 px-2">Valid Until</th>
                  <th className="py-2 px-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {comparisons.map((c, idx) => (
                  <tr key={idx} className={idx === 0 ? 'bg-emerald-50/50' : ''}>
                    <td className="py-2 px-2 font-mono">{c.quotation_number}</td>
                    <td className="py-2 px-2 font-medium">{c.supplier_name}</td>
                    <td className="py-2 px-2 text-right">{formatINR(c.unit_price)}</td>
                    <td className="py-2 px-2 text-right">{c.gst_rate}%</td>
                    <td className="py-2 px-2 text-right font-bold text-navy-800">{formatINR(c.effective_price_incl_gst)}</td>
                    <td className="py-2 px-2 text-right">{c.lead_time_days ? `${c.lead_time_days}d` : '—'}</td>
                    <td className="py-2 px-2">{formatDate(c.validity_date)}</td>
                    <td className="py-2 px-2">
                      {c.flags?.length > 0 ? <StatusBadge status="high" label={`${c.flags.length} flag(s)`} /> : <StatusBadge status={c.is_verified ? 'verified' : 'warning'} />}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Quotations list */}
      <Card
        title={`Uploaded Quotations (${quotations.length})`}
        action={
          <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 cursor-pointer">
            <input type="checkbox" checked={flaggedOnly} onChange={(e) => setFlaggedOnly(e.target.checked)} />
            Flagged Only
          </label>
        }
      >
        {loading ? (
          <LoadingState />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2.5 px-2">Quote #</th>
                  <th className="py-2.5 px-2">Supplier</th>
                  <th className="py-2.5 px-2">Source</th>
                  <th className="py-2.5 px-2">Valid Until</th>
                  <th className="py-2.5 px-2 text-right">OCR Conf.</th>
                  <th className="py-2.5 px-2">Status</th>
                  <th className="py-2.5 px-2">Flags</th>
                  <th className="py-2.5 px-2 text-right">Review</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {quotations.map((q) => (
                  <tr key={q.id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-2 font-mono font-semibold text-navy-700">{q.quotation_number}</td>
                    <td className="py-2.5 px-2 font-medium text-slate-900">{q.supplier_name || 'Unidentified'}</td>
                    <td className="py-2.5 px-2">
                      <span className={`inline-flex items-center gap-1 text-[11px] font-medium ${q.is_scanned ? 'text-amber-700' : 'text-blue-700'}`}>
                        {q.is_scanned ? <ScanLine className="w-3.5 h-3.5" /> : <FileText className="w-3.5 h-3.5" />}
                        {q.is_scanned ? `Scan (${q.file_type.toUpperCase()})` : 'Digital PDF'}
                      </span>
                    </td>
                    <td className="py-2.5 px-2">{formatDate(q.validity_date)}</td>
                    <td className="py-2.5 px-2 text-right font-semibold">
                      <span className={(q.extraction_confidence || 0) < 80 ? 'text-amber-700' : 'text-emerald-700'}>
                        {q.extraction_confidence !== null ? `${q.extraction_confidence}%` : '—'}
                      </span>
                    </td>
                    <td className="py-2.5 px-2"><StatusBadge status={q.extraction_status} /></td>
                    <td className="py-2.5 px-2">
                      {q.has_flags ? (
                        <span className="inline-flex items-center gap-1 text-rose-600 font-semibold text-[11px]">
                          <AlertTriangle className="w-3.5 h-3.5" /> {q.flags.length}
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-emerald-600 text-[11px]">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Clear
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-2 text-right">
                      <button
                        onClick={() => openDetail(q)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 hover:bg-slate-100 text-[11px] font-medium"
                      >
                        <Eye className="w-3 h-3" /> {canEdit ? 'Verify' : 'View'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Upload Modal */}
      <Modal open={uploadOpen} onClose={() => setUploadOpen(false)} title="Upload Supplier Quotation (PDF / JPG / PNG ≤ 10 MB)">
        <form onSubmit={handleUpload} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Quotation File *</label>
            <input
              type="file"
              required
              accept=".pdf,.jpg,.jpeg,.png"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Link to Purchase Request (Optional)</label>
            <select value={uploadPrId} onChange={(e) => setUploadPrId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
              <option value="">None</option>
              {prs.map((p) => <option key={p.id} value={p.id}>{p.pr_number} — {p.school_name}</option>)}
            </select>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Supplier (Optional — auto-detected if present)</label>
            <select value={uploadSupId} onChange={(e) => setUploadSupId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
              <option value="">Auto-detect</option>
              {suppliers.map((sp) => <option key={sp.id} value={sp.id}>{sp.name}</option>)}
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setUploadOpen(false)} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
            <button type="submit" disabled={uploading} className="px-4 py-2 bg-navy-900 text-white rounded-lg font-semibold">
              {uploading ? 'Extracting & Validating...' : 'Upload & Extract'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Verification & Flags Modal */}
      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected ? `Quotation Verification — ${selected.quotation_number}` : ''} size="xl">
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-50 p-3 rounded-lg">
              <div>
                <p className="font-semibold text-slate-900">{selected.original_filename} ({(selected.file_size_bytes / 1024).toFixed(1)} KB)</p>
                <p className="text-slate-600 mt-0.5">{selected.extraction_notes}</p>
              </div>
              <button
                onClick={() => openOriginalFile(selected.id, selected.original_filename)}
                className="px-3 py-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100 font-semibold"
              >
                Open Original Document
              </button>
            </div>

            {selected.flags?.length > 0 && (
              <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 space-y-2">
                <p className="font-bold text-rose-800 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4" /> Advisory Validation Flags ({selected.flags.length})
                </p>
                {selected.flags.map((fl, i) => (
                  <div key={i} className="bg-white/80 rounded p-2 border border-rose-200">
                    <div className="flex items-center gap-2">
                      <StatusBadge status={fl.severity} label={fl.flag_type.replace(/_/g, ' ')} />
                      {fl.item && <span className="font-semibold text-slate-800">{fl.item}</span>}
                    </div>
                    <p className="text-slate-700 mt-1">{fl.explanation}</p>
                    <p className="text-[11px] text-slate-500 mt-0.5">Detected: <strong>{fl.detected_value}</strong> · Expected/Ref: <strong>{fl.expected_value}</strong></p>
                  </div>
                ))}
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Verified Supplier</label>
                <select disabled={!canEdit} value={editSupId} onChange={(e) => setEditSupId(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
                  <option value="">Select supplier...</option>
                  {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Validity Date</label>
                <input disabled={!canEdit} type="date" value={editValDate} onChange={(e) => setEditValDate(e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
              </div>
            </div>

            <div className="overflow-x-auto border border-slate-200 rounded-lg">
              <table className="w-full">
                <thead className="bg-slate-50 text-left text-slate-500">
                  <tr>
                    <th className="p-2">Extracted Description</th>
                    <th className="p-2">Matched Catalogue Item</th>
                    <th className="p-2 text-right">Match %</th>
                    <th className="p-2 text-right">Qty</th>
                    <th className="p-2 text-right">Unit Price</th>
                    <th className="p-2 text-right">GST%</th>
                    <th className="p-2 text-right">Line Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {editLines.map((ln, idx) => {
                    const lowConf = (ln.match_confidence || 0) < 75;
                    return (
                      <tr key={ln.id || idx} className={lowConf ? 'bg-amber-50/70' : ''}>
                        <td className="p-2">
                          <input
                            disabled={!canEdit}
                            value={ln.raw_description}
                            onChange={(e) => setEditLines(editLines.map((x, i) => i === idx ? { ...x, raw_description: e.target.value } : x))}
                            className="w-full px-2 py-1 border border-slate-200 rounded"
                          />
                        </td>
                        <td className="p-2">
                          <select
                            disabled={!canEdit}
                            value={ln.matched_item_id}
                            onChange={(e) => setEditLines(editLines.map((x, i) => i === idx ? { ...x, matched_item_id: e.target.value } : x))}
                            className="w-48 px-2 py-1 border border-slate-200 rounded bg-white"
                          >
                            <option value="">Unmatched</option>
                            {items.map((it) => <option key={it.id} value={it.id}>{it.item_code} — {it.name}</option>)}
                          </select>
                        </td>
                        <td className={`p-2 text-right font-semibold ${lowConf ? 'text-amber-700' : 'text-emerald-700'}`}>
                          {ln.match_confidence ?? 0}%
                        </td>
                        <td className="p-2 text-right">
                          <input
                            disabled={!canEdit}
                            type="number"
                            value={ln.quantity}
                            onChange={(e) => setEditLines(editLines.map((x, i) => i === idx ? { ...x, quantity: Number(e.target.value) } : x))}
                            className="w-16 px-1.5 py-1 border border-slate-200 rounded text-right"
                          />
                        </td>
                        <td className="p-2 text-right">
                          <input
                            disabled={!canEdit}
                            type="number"
                            step="0.01"
                            value={ln.unit_price}
                            onChange={(e) => setEditLines(editLines.map((x, i) => i === idx ? { ...x, unit_price: Number(e.target.value) } : x))}
                            className="w-20 px-1.5 py-1 border border-slate-200 rounded text-right"
                          />
                        </td>
                        <td className="p-2 text-right">
                          <input
                            disabled={!canEdit}
                            type="number"
                            value={ln.gst_rate}
                            onChange={(e) => setEditLines(editLines.map((x, i) => i === idx ? { ...x, gst_rate: Number(e.target.value) } : x))}
                            className="w-14 px-1.5 py-1 border border-slate-200 rounded text-right"
                          />
                        </td>
                        <td className="p-2 text-right">
                          <input
                            disabled={!canEdit}
                            type="number"
                            step="0.01"
                            value={ln.line_total}
                            onChange={(e) => setEditLines(editLines.map((x, i) => i === idx ? { ...x, line_total: Number(e.target.value) } : x))}
                            className="w-24 px-1.5 py-1 border border-slate-200 rounded text-right"
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {canEdit && (
              <div className="flex justify-end gap-2">
                <button onClick={() => setSelected(null)} className="px-4 py-2 border border-slate-300 rounded-lg">Close</button>
                <button onClick={handleVerify} className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg font-semibold">
                  Confirm Verification &amp; Re-validate
                </button>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};
