import React, { useEffect, useState } from 'react';
import { Upload, Download, FileSpreadsheet, CheckCircle2, AlertTriangle } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { Card, StatusBadge, LoadingState, ErrorBanner, SuccessBanner, formatDate } from '../components/ui';

export const UsageImportPage: React.FC = () => {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [imports, setImports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadHistory = async () => {
    setLoading(true);
    try {
      const res = await api.get('/usage/imports');
      setImports(res.data.imports || []);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError('');
    setSuccess('');
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await api.post('/usage/import', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setResult(res.data.batch);
      setSuccess(
        `Processed ${res.data.batch.total_rows} row(s): ${res.data.batch.accepted_rows} accepted, ${res.data.batch.duplicate_rows} duplicate, ${res.data.batch.rejected_rows} rejected.`
      );
      setFile(null);
      loadHistory();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setUploading(false);
    }
  };

  const downloadTemplate = async () => {
    const res = await api.get('/usage/template', { responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'monthly_usage_template.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadReport = async (batchId: number, code: string) => {
    const res = await api.get(`/usage/imports/${batchId}/report`, { responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${code}_report.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Monthly Usage CSV Import</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Strict validation with row-level rejection reasons and duplicate prevention (unique school + item + month)
          </p>
        </div>
        <button
          onClick={downloadTemplate}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
        >
          <Download className="w-4 h-4" /> Download CSV Template
        </button>
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      <Card title="Upload Monthly Usage CSV" subtitle="Columns required: school_code, item_code, month (YYYY-MM), quantity_used">
        <form onSubmit={handleUpload} className="flex flex-wrap items-center gap-4">
          <label className="flex-1 min-w-[260px] flex items-center gap-3 px-4 py-4 border-2 border-dashed border-slate-300 rounded-xl cursor-pointer hover:border-blue-500 hover:bg-blue-50/30 transition">
            <FileSpreadsheet className="w-7 h-7 text-navy-600 shrink-0" />
            <div className="text-xs">
              <p className="font-semibold text-slate-800">{file ? file.name : 'Choose a .csv file to import'}</p>
              <p className="text-slate-500 mt-0.5">Re-uploading the same file will never create duplicate rows.</p>
            </div>
            <input
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </label>
          <button
            type="submit"
            disabled={!file || uploading}
            className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-semibold disabled:opacity-50"
          >
            <Upload className="w-4 h-4" /> {uploading ? 'Validating & Importing...' : 'Import CSV'}
          </button>
        </form>
      </Card>

      {result && (
        <Card
          title={`Import Result: ${result.batch_code}`}
          subtitle={`File: ${result.filename} · SHA-256: ${result.file_hash?.slice(0, 16)}...`}
          action={
            <button onClick={() => downloadReport(result.id, result.batch_code)} className="text-xs font-semibold text-blue-600 hover:text-blue-800 inline-flex items-center gap-1">
              <Download className="w-3.5 h-3.5" /> Export Report
            </button>
          }
        >
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4 text-xs">
            <div className="p-3 bg-slate-50 rounded-lg"><p className="text-slate-500">Total Rows</p><p className="text-lg font-bold">{result.total_rows}</p></div>
            <div className="p-3 bg-emerald-50 rounded-lg"><p className="text-emerald-700">Accepted</p><p className="text-lg font-bold text-emerald-800">{result.accepted_rows}</p></div>
            <div className="p-3 bg-amber-50 rounded-lg"><p className="text-amber-700">Duplicates Skipped</p><p className="text-lg font-bold text-amber-800">{result.duplicate_rows}</p></div>
            <div className="p-3 bg-rose-50 rounded-lg"><p className="text-rose-700">Rejected</p><p className="text-lg font-bold text-rose-800">{result.rejected_rows}</p></div>
          </div>
          {result.errors?.length > 0 ? (
            <div className="overflow-x-auto max-h-64 overflow-y-auto border border-slate-200 rounded-lg">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 sticky top-0 text-left text-slate-500">
                  <tr><th className="p-2">Row</th><th className="p-2">School</th><th className="p-2">Item</th><th className="p-2">Month</th><th className="p-2">Status</th><th className="p-2">Reason</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.errors.map((errRow: any, i: number) => (
                    <tr key={i}>
                      <td className="p-2 font-mono">{errRow.row}</td>
                      <td className="p-2">{errRow.school}</td>
                      <td className="p-2">{errRow.item}</td>
                      <td className="p-2">{errRow.month}</td>
                      <td className="p-2"><StatusBadge status={errRow.status === 'duplicate' ? 'warning' : 'rejected'} label={errRow.status} /></td>
                      <td className="p-2 text-slate-700">{errRow.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="flex items-center gap-2 text-xs text-emerald-700">
              <CheckCircle2 className="w-4 h-4" /> All rows imported cleanly with zero errors or duplicates.
            </div>
          )}
        </Card>
      )}

      <Card title="Import History">
        {loading ? (
          <LoadingState />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 px-2">Batch</th>
                  <th className="py-2 px-2">Filename</th>
                  <th className="py-2 px-2">Date</th>
                  <th className="py-2 px-2 text-right">Accepted</th>
                  <th className="py-2 px-2 text-right">Duplicates</th>
                  <th className="py-2 px-2 text-right">Rejected</th>
                  <th className="py-2 px-2">Uploaded By</th>
                  <th className="py-2 px-2 text-right">Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {imports.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-2 font-mono font-semibold text-navy-700">{b.batch_code}</td>
                    <td className="py-2.5 px-2">{b.filename}</td>
                    <td className="py-2.5 px-2 text-slate-500">{formatDate(b.created_at)}</td>
                    <td className="py-2.5 px-2 text-right font-semibold text-emerald-700">{b.accepted_rows}</td>
                    <td className="py-2.5 px-2 text-right text-amber-700">{b.duplicate_rows}</td>
                    <td className="py-2.5 px-2 text-right text-rose-600">{b.rejected_rows}</td>
                    <td className="py-2.5 px-2 text-slate-600">{b.uploaded_by_name}</td>
                    <td className="py-2.5 px-2 text-right">
                      <button onClick={() => downloadReport(b.id, b.batch_code)} className="text-blue-600 hover:underline font-medium">
                        CSV
                      </button>
                    </td>
                  </tr>
                ))}
                {imports.length === 0 && (
                  <tr>
                    <td colSpan={8} className="py-8 text-center text-slate-500">
                      <AlertTriangle className="w-4 h-4 inline mr-1 text-slate-400" />
                      No CSV imports recorded yet. Seeded historical usage is already loaded in the database.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};
