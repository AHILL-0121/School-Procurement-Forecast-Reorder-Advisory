import React, { useEffect, useState, useCallback } from 'react';
import { RefreshCw, TrendingUp } from 'lucide-react';
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { School, Item, Forecast, ForecastEvaluation } from '../types';
import { Card, StatusBadge, LoadingState, ErrorBanner, SuccessBanner } from '../components/ui';

export const ForecastingPage: React.FC = () => {
  const { hasRole } = useAuth();
  const canRun = hasRole('admin', 'purchase_officer');

  const [evaluations, setEvaluations] = useState<ForecastEvaluation[]>([]);
  const [methodology, setMethodology] = useState('');
  const [schools, setSchools] = useState<School[]>([]);
  const [items, setItems] = useState<Item[]>([]);

  const [selectedSchool, setSelectedSchool] = useState('');
  const [selectedItem, setSelectedItem] = useState('');
  const [forecasts, setForecasts] = useState<Forecast[]>([]);
  const [history, setHistory] = useState<Array<{ month: string; actual: number }>>([]);

  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadBase = useCallback(async () => {
    setLoading(true);
    try {
      const [evRes, sRes, iRes] = await Promise.all([
        api.get('/forecasts/evaluation'),
        api.get('/schools'),
        api.get('/items', { params: { per_page: 250 } }),
      ]);
      setEvaluations(evRes.data.evaluations || []);
      setMethodology(evRes.data.methodology || '');
      const scs = sRes.data.schools || [];
      const its = iRes.data.items || [];
      setSchools(scs);
      setItems(its);
      if (!selectedSchool && scs.length) setSelectedSchool(String(scs[0].id));
      if (!selectedItem && its.length) setSelectedItem(String(its[0].id));
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBase();
  }, [loadBase]);

  useEffect(() => {
    if (!selectedSchool || !selectedItem) return;
    api
      .get('/forecasts', { params: { school_id: selectedSchool, item_id: selectedItem } })
      .then((res) => {
        setForecasts(res.data.forecasts || []);
        setHistory(res.data.history || []);
      })
      .catch(() => {});
  }, [selectedSchool, selectedItem]);

  const handleRun = async () => {
    setRunning(true);
    setError('');
    setSuccess('');
    try {
      const res = await api.post('/forecasts/run');
      setSuccess(
        `Generated ${res.data.forecasts_generated} forecasts for ${res.data.forecast_months.join(', ')} and ${res.data.reorder_recommendations_generated} reorder advisories.`
      );
      loadBase();
      if (selectedSchool && selectedItem) {
        const fcRes = await api.get('/forecasts', { params: { school_id: selectedSchool, item_id: selectedItem } });
        setForecasts(fcRes.data.forecasts || []);
        setHistory(fcRes.data.history || []);
      }
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setRunning(false);
    }
  };

  // Combine history + forecast into unified chart series
  const chartData = [
    ...history.map((h) => ({ month: h.month, actual: h.actual })),
    ...forecasts.map((f) => ({
      month: f.target_month,
      predicted: f.predicted_qty,
      baseline: f.baseline_qty,
      band: [f.lower_bound, f.upper_bound],
      lower: f.lower_bound,
      upper: f.upper_bound,
    })),
  ];

  const catEvalChart = evaluations.filter((e) => e.category_id !== null);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">AI Demand Forecasting &amp; Evaluation</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Next 3 months predicted using calendar-aware Ridge Regression vs. 3-month rolling average baseline
          </p>
        </div>
        {canRun && (
          <button
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-semibold disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${running ? 'animate-spin' : ''}`} />
            {running ? 'Training & Forecasting...' : 'Run Forecasting Engine'}
          </button>
        )}
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      {loading ? (
        <LoadingState />
      ) : (
        <>
          {/* Evaluation Comparison */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card title="Holdout MAE Comparison by Category" subtitle="Lower MAE = better accuracy · Includes categories where baseline wins">
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={catEvalChart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="category_name" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="model_mae" name="ML Model MAE" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="baseline_mae" name="Baseline MAE" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Category Evaluation Metrics" subtitle={methodology}>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-slate-500 border-b border-slate-200">
                      <th className="py-2 px-2">Category</th>
                      <th className="py-2 px-2 text-right">Samples</th>
                      <th className="py-2 px-2 text-right">ML MAE</th>
                      <th className="py-2 px-2 text-right">Base MAE</th>
                      <th className="py-2 px-2 text-right">Diff %</th>
                      <th className="py-2 px-2">Winner</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {evaluations.map((ev) => (
                      <tr key={ev.id} className={ev.category_id === null ? 'bg-slate-50 font-semibold' : ''}>
                        <td className="py-2 px-2">{ev.category_name}</td>
                        <td className="py-2 px-2 text-right">{ev.sample_count}</td>
                        <td className="py-2 px-2 text-right">{ev.model_mae.toFixed(2)}</td>
                        <td className="py-2 px-2 text-right">{ev.baseline_mae.toFixed(2)}</td>
                        <td className={`py-2 px-2 text-right font-semibold ${(ev.improvement_pct || 0) > 0 ? 'text-emerald-700' : 'text-amber-700'}`}>
                          {ev.improvement_pct !== null ? `${ev.improvement_pct > 0 ? '+' : ''}${ev.improvement_pct.toFixed(1)}%` : '—'}
                        </td>
                        <td className="py-2 px-2">
                          <StatusBadge status={ev.winner} label={ev.winner === 'ml_model' ? 'ML Model' : 'Baseline'} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {evaluations[0] && (
                <p className="text-[11px] text-slate-500 mt-3">
                  Train window: <strong>{evaluations[0].train_window}</strong> · Holdout test window: <strong>{evaluations[0].holdout_window}</strong>
                </p>
              )}
            </Card>
          </div>

          {/* Item-level forecast chart */}
          <Card
            title="Item Demand History & 3-Month Forecast"
            subtitle="Inspect historical monthly consumption, ML forecast, prediction range, and baseline"
          >
            <div className="flex flex-wrap gap-3 mb-4">
              <select
                value={selectedSchool}
                onChange={(e) => setSelectedSchool(e.target.value)}
                className="px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                {schools.map((sc) => <option key={sc.id} value={sc.id}>{sc.school_code} — {sc.name}</option>)}
              </select>
              <select
                value={selectedItem}
                onChange={(e) => setSelectedItem(e.target.value)}
                className="flex-1 min-w-[240px] px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                {items.map((it) => <option key={it.id} value={it.id}>{it.item_code} — {it.name} ({it.category_name})</option>)}
              </select>
            </div>

            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Area type="monotone" dataKey="band" name="Likely Range (80%)" fill="#bfdbfe" stroke="none" fillOpacity={0.5} />
                  <Line type="monotone" dataKey="actual" name="Actual Usage" stroke="#0f172a" strokeWidth={2.2} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="predicted" name="ML Forecast" stroke="#2563eb" strokeWidth={2.4} strokeDasharray="5 3" dot={{ r: 4 }} />
                  <Line type="monotone" dataKey="baseline" name="3M Avg Baseline" stroke="#64748b" strokeWidth={1.8} strokeDasharray="2 2" dot={{ r: 3 }} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mt-4">
              {forecasts.map((f) => (
                <div key={f.id} className="p-3 rounded-lg border border-blue-200 bg-blue-50/40 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-navy-800 inline-flex items-center gap-1">
                      <TrendingUp className="w-3.5 h-3.5 text-blue-600" /> {f.target_month}
                    </span>
                    <span className="text-[11px] text-slate-500">Range: {f.lower_bound}–{f.upper_bound}</span>
                  </div>
                  <p className="text-lg font-bold text-slate-900 mt-1">{f.predicted_qty} <span className="text-xs font-normal text-slate-500">{f.base_unit}s</span></p>
                  <p className="text-[11px] text-slate-600 mt-1">{f.explanation}</p>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}
    </div>
  );
};
