import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Package,
  IndianRupee,
  AlertTriangle,
  ShoppingCart,
  Clock,
  ShieldAlert,
  ArrowRight,
  Filter,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { School, Category, Supplier, ReorderRecommendation } from '../types';
import {
  Card,
  StatCard,
  StatusBadge,
  LoadingState,
  ErrorBanner,
  formatINR,
  formatINRCompact,
  formatDate,
} from '../components/ui';

const COLORS = ['#1e3a8a', '#2563eb', '#0ea5e9', '#64748b'];

interface DashboardData {
  summary: {
    total_catalogue_items: number;
    total_stock_value: number;
    items_below_safety_stock: number;
    open_purchase_orders: number;
    pending_principal_approvals: number;
    total_late_deliveries: number;
    pending_reorder_recommendations: number;
    total_spend: number;
  };
  stock_value_by_school: Array<{
    school_id: number;
    school_code: string;
    school_name: string;
    stock_value: number;
    low_stock_items: number;
  }>;
  monthly_spending_by_category: Array<Record<string, string | number>>;
  spending_by_category: Array<{ category: string; total: number }>;
  supplier_performance: Array<{
    supplier_id: number;
    supplier_name: string;
    completed_orders: number;
    on_time_orders: number;
    late_deliveries: number;
    on_time_rate: number;
    is_provisional: boolean;
  }>;
  below_safety_stock: Array<{
    school_id: number;
    school_code: string;
    item_id: number;
    item_code: string;
    item_name: string;
    category_name: string;
    current_stock: number;
    safety_stock: number;
    shortfall: number;
  }>;
  upcoming_shortages: ReorderRecommendation[];
  scope: { calculation_basis: string };
}

export const DashboardPage: React.FC = () => {
  const { user, hasRole } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [schools, setSchools] = useState<School[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);

  const [schoolFilter, setSchoolFilter] = useState<string>('all');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const [supplierFilter, setSupplierFilter] = useState<string>('all');
  const [dateFrom, setDateFrom] = useState<string>('');
  const [dateTo, setDateTo] = useState<string>('');

  useEffect(() => {
    Promise.all([api.get('/schools'), api.get('/categories'), api.get('/suppliers')])
      .then(([sRes, cRes, spRes]) => {
        setSchools(sRes.data.schools || []);
        setCategories(cRes.data.categories || []);
        setSuppliers(spRes.data.suppliers || []);
      })
      .catch(() => {});
  }, []);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params: Record<string, string> = {};
      if (schoolFilter !== 'all') params.school_id = schoolFilter;
      if (categoryFilter !== 'all') params.category_id = categoryFilter;
      if (supplierFilter !== 'all') params.supplier_id = supplierFilter;
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;
      const res = await api.get('/dashboard', { params });
      setData(res.data);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, [schoolFilter, categoryFilter, supplierFilter, dateFrom, dateTo]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const s = data?.summary;
  const catNames = data?.spending_by_category.map((c) => c.category) || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Procurement Dashboard</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Live database metrics · {user?.assigned_school_name || 'Consolidated view across all 3 schools'}
          </p>
        </div>
        {hasRole('principal') && (s?.pending_principal_approvals || 0) > 0 && (
          <Link
            to="/purchase-orders?pending_approval=true"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-amber-500 hover:bg-amber-600 text-white text-xs font-semibold shadow-sm"
          >
            <ShieldAlert className="w-4 h-4" />
            {s?.pending_principal_approvals} PO(s) Awaiting Your Approval
          </Link>
        )}
      </div>

      {/* Filters */}
      <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm flex flex-wrap items-end gap-3">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-600 pb-2 pr-1">
          <Filter className="w-3.5 h-3.5" /> Filters
        </div>
        {hasRole('admin', 'purchase_officer') && (
          <div className="min-w-[160px]">
            <label className="block text-[11px] font-medium text-slate-500 mb-1">School</label>
            <select
              value={schoolFilter}
              onChange={(e) => setSchoolFilter(e.target.value)}
              className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
            >
              <option value="all">All Schools</option>
              {schools.map((sc) => (
                <option key={sc.id} value={sc.id}>{sc.school_code} — {sc.name}</option>
              ))}
            </select>
          </div>
        )}
        <div className="min-w-[150px]">
          <label className="block text-[11px] font-medium text-slate-500 mb-1">Category</label>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
          >
            <option value="all">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </div>
        <div className="min-w-[160px]">
          <label className="block text-[11px] font-medium text-slate-500 mb-1">Supplier</label>
          <select
            value={supplierFilter}
            onChange={(e) => setSupplierFilter(e.target.value)}
            className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
          >
            <option value="all">All Suppliers</option>
            {suppliers.map((sp) => (
              <option key={sp.id} value={sp.id}>{sp.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">From</label>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
          />
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">To</label>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
          />
        </div>
        {(schoolFilter !== 'all' || categoryFilter !== 'all' || supplierFilter !== 'all' || dateFrom || dateTo) && (
          <button
            onClick={() => {
              setSchoolFilter('all');
              setCategoryFilter('all');
              setSupplierFilter('all');
              setDateFrom('');
              setDateTo('');
            }}
            className="px-2.5 py-1.5 text-xs font-medium text-blue-600 hover:text-blue-800"
          >
            Reset
          </button>
        )}
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}

      {loading || !data ? (
        <LoadingState label="Computing live dashboard metrics..." />
      ) : (
        <>
          {/* KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <StatCard
              label="Catalogue Items"
              value={s!.total_catalogue_items}
              sublabel="Active SKU records"
              icon={<Package className="w-5 h-5" />}
              tone="navy"
            />
            <StatCard
              label="Stock Value"
              value={formatINRCompact(s!.total_stock_value)}
              sublabel={formatINR(s!.total_stock_value)}
              icon={<IndianRupee className="w-5 h-5" />}
              tone="blue"
            />
            <StatCard
              label="Below Safety Stock"
              value={s!.items_below_safety_stock}
              sublabel="School-item alerts"
              icon={<AlertTriangle className="w-5 h-5" />}
              tone="rose"
            />
            <StatCard
              label="Open Purchase Orders"
              value={s!.open_purchase_orders}
              sublabel={`${s!.pending_principal_approvals} awaiting >₹25k approval`}
              icon={<ShoppingCart className="w-5 h-5" />}
              tone="amber"
            />
            <StatCard
              label="Late Deliveries"
              value={s!.total_late_deliveries}
              sublabel={`${s!.pending_reorder_recommendations} pending AI advisories`}
              icon={<Clock className="w-5 h-5" />}
              tone="emerald"
            />
          </div>

          {/* Charts Row 1 */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <Card
              title="Monthly Spending by Category (INR)"
              subtitle="Approved & completed PO line totals including GST"
              className="lg:col-span-2"
            >
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.monthly_spending_by_category}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => formatINRCompact(v)} />
                    <Tooltip formatter={(val: number) => formatINR(val)} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    {catNames.map((cn, idx) => (
                      <Bar key={cn} dataKey={cn} stackId="a" fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Stock Value by School" subtitle="Current ledger stock × item reference unit cost">
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={data.stock_value_by_school}
                      dataKey="stock_value"
                      nameKey="school_code"
                      cx="50%"
                      cy="50%"
                      innerRadius={45}
                      outerRadius={78}
                      paddingAngle={3}
                    >
                      {data.stock_value_by_school.map((_, i) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(v: number) => formatINR(v)} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-2 mt-2">
                {data.stock_value_by_school.map((sc, i) => (
                  <div key={sc.school_id} className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-2 text-slate-700 truncate">
                      <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: COLORS[i % COLORS.length] }} />
                      {sc.school_name}
                    </span>
                    <span className="font-semibold text-slate-900 ml-2">{formatINRCompact(sc.stock_value)}</span>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {/* Charts Row 2 */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card title="Supplier On-Time Delivery Rate (%)" subtitle="Completed orders received in full on or before promised date">
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.supplier_performance} layout="vertical" margin={{ left: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} unit="%" />
                    <YAxis dataKey="supplier_name" type="category" width={140} tick={{ fontSize: 10 }} />
                    <Tooltip
                      formatter={(val: number, name: string) => [
                        name === 'on_time_rate' ? `${val}%` : val,
                        name === 'on_time_rate' ? 'On-Time Rate' : name,
                      ]}
                    />
                    <Bar dataKey="on_time_rate" fill="#2563eb" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Late Deliveries by Supplier" subtitle="Count of completed POs delivered after promised date">
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.supplier_performance}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="supplier_name" tick={{ fontSize: 9 }} interval={0} angle={-20} textAnchor="end" height={60} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="late_deliveries" name="Late Deliveries" fill="#e11d48" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {/* Tables Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card
              title="Items Below Safety Stock"
              subtitle="Highest shortfall school-item balances"
              action={
                <Link to="/inventory" className="text-xs font-medium text-blue-600 hover:text-blue-800 inline-flex items-center gap-1">
                  Open Ledger <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              }
            >
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-slate-500 border-b border-slate-200">
                      <th className="pb-2 font-semibold">School</th>
                      <th className="pb-2 font-semibold">Item</th>
                      <th className="pb-2 font-semibold text-right">Stock</th>
                      <th className="pb-2 font-semibold text-right">Safety</th>
                      <th className="pb-2 font-semibold text-right">Shortfall</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.below_safety_stock.slice(0, 8).map((row) => (
                      <tr key={`${row.school_id}-${row.item_id}`} className="hover:bg-slate-50">
                        <td className="py-2 font-mono text-[11px] text-slate-600">{row.school_code}</td>
                        <td className="py-2 font-medium text-slate-800">{row.item_name}</td>
                        <td className="py-2 text-right font-semibold text-rose-600">{row.current_stock}</td>
                        <td className="py-2 text-right text-slate-600">{row.safety_stock}</td>
                        <td className="py-2 text-right font-semibold text-slate-900">-{row.shortfall}</td>
                      </tr>
                    ))}
                    {data.below_safety_stock.length === 0 && (
                      <tr>
                        <td colSpan={5} className="py-8 text-center text-slate-500">All items are at or above safety stock.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card
              title="Upcoming Shortages & AI Reorder Advisories"
              subtitle="Predicted breach within Supplier Lead Time + 7 days"
              action={
                hasRole('admin', 'purchase_officer', 'principal') && (
                  <Link to="/reorder-advisory" className="text-xs font-medium text-blue-600 hover:text-blue-800 inline-flex items-center gap-1">
                    Review All <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                )
              }
            >
              <div className="space-y-2.5">
                {data.upcoming_shortages.slice(0, 6).map((rec) => (
                  <div key={rec.id} className="p-3 rounded-lg border border-slate-200 hover:border-blue-300 transition">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[10px] text-slate-500">{rec.school_code}</span>
                          <span className="text-xs font-semibold text-slate-900 truncate">{rec.item_name}</span>
                        </div>
                        <p className="text-[11px] text-slate-600 mt-1 line-clamp-2">{rec.explanation}</p>
                      </div>
                      <StatusBadge status={rec.urgency} />
                    </div>
                    <div className="flex flex-wrap items-center gap-3 mt-2 text-[11px] text-slate-500">
                      <span>Order: <strong className="text-navy-800">{rec.suggested_qty} {rec.base_unit}s</strong></span>
                      <span>Breach: <strong>{formatDate(rec.predicted_shortage_date)}</strong></span>
                      <span>Supplier: <strong>{rec.recommended_supplier_name || 'Unmapped'}</strong></span>
                    </div>
                  </div>
                ))}
                {data.upcoming_shortages.length === 0 && (
                  <p className="py-8 text-center text-xs text-slate-500">No imminent shortages predicted.</p>
                )}
              </div>
            </Card>
          </div>

          <p className="text-[11px] text-slate-400 text-right">
            Calculation basis: {data.scope.calculation_basis}
          </p>
        </>
      )}
    </div>
  );
};
