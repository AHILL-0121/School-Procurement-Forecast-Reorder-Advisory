import React, { useEffect, useState } from 'react';
import { Send, ShieldCheck, MessageSquare, BarChart3 } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { Card, StatusBadge, LoadingState, ErrorBanner } from '../components/ui';

const SAMPLE_QUESTIONS = [
  'What is the total stationery spending this term?',
  'Which school has the highest procurement cost?',
  'Which supplier has the most delayed deliveries?',
  'Which items are below safety stock?',
  'What is the monthly spending for laboratory supplies?',
  'Which supplier has the best on-time delivery performance?',
  'How many open purchase orders are there?',
];

export const ReportsAssistantPage: React.FC = () => {
  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [history, setHistory] = useState<any[]>([]);
  const [suppliers, setSuppliers] = useState<any[]>([]);
  const [loadingRep, setLoadingRep] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get('/reports/supplier-performance')
      .then((res) => setSuppliers(res.data.suppliers || []))
      .catch(() => {})
      .finally(() => setLoadingRep(false));
  }, []);

  const askQuestion = async (qText?: string) => {
    const q = (qText ?? question).trim();
    if (!q) return;
    setAsking(true);
    setError('');
    try {
      const res = await api.post('/assistant/query', { question: q });
      setHistory((prev) => [res.data, ...prev]);
      setQuestion('');
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setAsking(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Reports &amp; AI Procurement Assistant</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Read-only evidence-based query assistant · Dedicated read-only DB connection · Write queries strictly blocked
        </p>
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}

      {/* Natural Language Procurement Assistant */}
      <Card
        title="Natural Language Procurement Assistant"
        subtitle="Ask plain-language questions — answers include scope, database evidence, and calculation methodology"
        action={
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-[11px] font-semibold">
            <ShieldCheck className="w-3.5 h-3.5" /> Read-Only Guardrail Active
          </span>
        }
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            askQuestion();
          }}
          className="flex gap-2 mb-3"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g. Which supplier has the most delayed deliveries?"
            className="flex-1 px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={asking}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-semibold disabled:opacity-50"
          >
            <Send className="w-4 h-4" /> {asking ? 'Querying...' : 'Ask'}
          </button>
        </form>

        <div className="flex flex-wrap gap-1.5 mb-5">
          {SAMPLE_QUESTIONS.map((sq) => (
            <button
              key={sq}
              type="button"
              onClick={() => askQuestion(sq)}
              className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-blue-50 hover:text-blue-700 text-[11px] text-slate-600 transition"
            >
              {sq}
            </button>
          ))}
        </div>

        <div className="space-y-4">
          {history.map((item, idx) => (
            <div
              key={idx}
              className={`p-4 rounded-xl border text-xs ${
                item.refused ? 'bg-rose-50 border-rose-200' : 'bg-slate-50 border-slate-200'
              }`}
            >
              <p className="font-semibold text-slate-500 flex items-center gap-1.5">
                <MessageSquare className="w-3.5 h-3.5" /> {item.question}
              </p>
              <p className={`text-sm font-semibold mt-2 ${item.refused ? 'text-rose-800' : 'text-slate-900'}`}>
                {item.answer}
              </p>
              <div className="flex flex-wrap gap-3 mt-2 text-[11px] text-slate-500">
                <span>Scope: <strong>{item.scope}</strong></span>
                <span>Method: <strong>{item.calculation_method}</strong></span>
                <span>Connection: <strong className="font-mono">{item.db_connection_mode}</strong></span>
              </div>
              {item.data && item.data.length > 0 && (
                <div className="overflow-x-auto mt-3 bg-white border border-slate-200 rounded-lg">
                  <table className="w-full text-[11px]">
                    <thead className="bg-slate-100 text-left text-slate-600">
                      <tr>
                        {Object.keys(item.data[0]).map((col) => (
                          <th key={col} className="p-2 capitalize">{col.replace(/_/g, ' ')}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {item.data.slice(0, 15).map((row: any, rIdx: number) => (
                        <tr key={rIdx}>
                          {Object.values(row).map((val: any, cIdx: number) => (
                            <td key={cIdx} className="p-2">{val !== null && val !== undefined ? String(val) : '—'}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ))}
        </div>
      </Card>

      {/* Supplier Scorecard Report */}
      <Card
        title="Supplier Performance Scorecard"
        subtitle="On-time rate = completed orders received in full on or before promised date ÷ completed orders × 100"
        action={<BarChart3 className="w-4 h-4 text-slate-400" />}
      >
        {loadingRep ? (
          <LoadingState />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 px-2">Supplier</th>
                  <th className="py-2 px-2 text-right">Completed (n)</th>
                  <th className="py-2 px-2 text-right">On-Time</th>
                  <th className="py-2 px-2 text-right">Late</th>
                  <th className="py-2 px-2 text-right">On-Time %</th>
                  <th className="py-2 px-2 text-right">Avg Delay (d)</th>
                  <th className="py-2 px-2 text-right">Price Score</th>
                  <th className="py-2 px-2 text-right">Overall</th>
                  <th className="py-2 px-2">Note</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {suppliers.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50">
                    <td className="py-2 px-2 font-medium text-slate-900">{s.supplier_name}</td>
                    <td className="py-2 px-2 text-right">{s.total_completed_orders}</td>
                    <td className="py-2 px-2 text-right text-emerald-700 font-semibold">{s.on_time_orders}</td>
                    <td className="py-2 px-2 text-right text-rose-600 font-semibold">{s.late_orders}</td>
                    <td className="py-2 px-2 text-right font-bold">{s.on_time_rate ?? 'N/A'}%</td>
                    <td className="py-2 px-2 text-right">{s.avg_delay_days}</td>
                    <td className="py-2 px-2 text-right">{s.price_competitiveness_score ?? '—'}</td>
                    <td className="py-2 px-2 text-right font-bold text-navy-800">{s.overall_score ?? '—'}</td>
                    <td className="py-2 px-2">{s.is_provisional ? <StatusBadge status="warning" label="Provisional" /> : <StatusBadge status="active" label="Reliable n" />}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};
