import React, { useEffect, useState, useCallback } from 'react';
import { Plus, Search, Edit2, Shield, Scale } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { Item, Category, School } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, Pagination, formatINR } from '../components/ui';

export const CataloguePage: React.FC = () => {
  const { hasRole } = useAuth();
  const canEdit = hasRole('admin', 'purchase_officer');

  const [items, setItems] = useState<Item[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [schools, setSchools] = useState<School[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [search, setSearch] = useState('');
  const [catFilter, setCatFilter] = useState('all');
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Item | null>(null);
  const [form, setForm] = useState({
    item_code: '',
    name: '',
    description: '',
    category_id: '',
    base_unit: 'piece',
    pack_unit: 'pack',
    pack_size: 10,
    moq: 10,
    standard_gst_rate: 12,
    reference_unit_cost: 0,
    is_active: true,
  });

  const [ssModalItem, setSsModalItem] = useState<Item | null>(null);
  const [ssValues, setSsValues] = useState<Record<number, { safety_stock: number; minimum_level: number }>>({});

  useEffect(() => {
    Promise.all([api.get('/categories'), api.get('/schools')])
      .then(([cRes, sRes]) => {
        setCategories(cRes.data.categories || []);
        setSchools(sRes.data.schools || []);
      })
      .catch(() => {});
  }, []);

  const loadItems = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/items', {
        params: { search, category_id: catFilter, page, per_page: 25, include_settings: 'true' },
      });
      setItems(res.data.items || []);
      setPages(res.data.pages || 1);
      setTotal(res.data.total || 0);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, [search, catFilter, page]);

  useEffect(() => {
    loadItems();
  }, [loadItems]);

  const openCreate = () => {
    setEditing(null);
    setForm({
      item_code: '',
      name: '',
      description: '',
      category_id: String(categories[0]?.id || ''),
      base_unit: 'piece',
      pack_unit: 'pack',
      pack_size: 10,
      moq: 10,
      standard_gst_rate: 12,
      reference_unit_cost: 50,
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (it: Item) => {
    setEditing(it);
    setForm({
      item_code: it.item_code,
      name: it.name,
      description: it.description || '',
      category_id: String(it.category_id),
      base_unit: it.base_unit,
      pack_unit: it.pack_unit,
      pack_size: it.pack_size,
      moq: it.moq,
      standard_gst_rate: it.standard_gst_rate,
      reference_unit_cost: it.reference_unit_cost,
      is_active: it.is_active,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      if (editing) {
        await api.put(`/items/${editing.id}`, form);
        setSuccess(`Updated ${form.item_code}`);
      } else {
        await api.post('/items', form);
        setSuccess(`Created ${form.item_code}`);
      }
      setModalOpen(false);
      loadItems();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const openSafetyModal = (it: Item) => {
    setSsModalItem(it);
    const map: Record<number, { safety_stock: number; minimum_level: number }> = {};
    schools.forEach((sc) => {
      const existing = it.school_settings?.find((s) => s.school_id === sc.id);
      map[sc.id] = {
        safety_stock: existing?.safety_stock ?? 10,
        minimum_level: existing?.minimum_level ?? 5,
      };
    });
    setSsValues(map);
  };

  const saveSafety = async (schoolId: number) => {
    if (!ssModalItem) return;
    try {
      await api.put(`/items/${ssModalItem.id}/school-settings`, {
        school_id: schoolId,
        ...ssValues[schoolId],
      });
      setSuccess(`Updated safety stock for ${ssModalItem.name}`);
      loadItems();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Item Catalogue</h1>
          <p className="text-xs text-slate-500 mt-0.5">{total} SKU items across {categories.length} categories</p>
        </div>
        {canEdit && (
          <button
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Item
          </button>
        )}
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder="Search item code, name, or description..."
              className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-lg"
            />
          </div>
          <select
            value={catFilter}
            onChange={(e) => { setCatFilter(e.target.value); setPage(1); }}
            className="px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white"
          >
            <option value="all">All Categories</option>
            {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </div>

        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-2.5 px-2 font-semibold">Item Code</th>
                    <th className="py-2.5 px-2 font-semibold">Name</th>
                    <th className="py-2.5 px-2 font-semibold">Category</th>
                    <th className="py-2.5 px-2 font-semibold">Unit / Pack</th>
                    <th className="py-2.5 px-2 font-semibold text-right">MOQ</th>
                    <th className="py-2.5 px-2 font-semibold text-right">GST</th>
                    <th className="py-2.5 px-2 font-semibold text-right">Ref. Cost</th>
                    <th className="py-2.5 px-2 font-semibold">Status</th>
                    <th className="py-2.5 px-2 font-semibold text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((it) => (
                    <tr key={it.id} className="hover:bg-slate-50">
                      <td className="py-2.5 px-2 font-mono text-[11px] font-semibold text-navy-700">{it.item_code}</td>
                      <td className="py-2.5 px-2">
                        <p className="font-medium text-slate-900">{it.name}</p>
                        <p className="text-[11px] text-slate-500 truncate max-w-xs">{it.description}</p>
                      </td>
                      <td className="py-2.5 px-2 text-slate-600">{it.category_name}</td>
                      <td className="py-2.5 px-2 text-slate-600">
                        {it.base_unit} <span className="text-slate-400">({it.pack_size}/{it.pack_unit})</span>
                      </td>
                      <td className="py-2.5 px-2 text-right font-medium">{it.moq}</td>
                      <td className="py-2.5 px-2 text-right text-slate-600">{it.standard_gst_rate}%</td>
                      <td className="py-2.5 px-2 text-right font-medium text-slate-900">{formatINR(it.reference_unit_cost)}</td>
                      <td className="py-2.5 px-2">
                        <StatusBadge status={it.is_active ? 'active' : 'inactive'} />
                      </td>
                      <td className="py-2.5 px-2 text-right whitespace-nowrap">
                        <button
                          onClick={() => openSafetyModal(it)}
                          title="School Safety Stock"
                          className="p-1.5 rounded-md text-slate-500 hover:text-blue-700 hover:bg-blue-50"
                        >
                          <Shield className="w-3.5 h-3.5" />
                        </button>
                        {canEdit && (
                          <button
                            onClick={() => openEdit(it)}
                            title="Edit Item"
                            className="p-1.5 rounded-md text-slate-500 hover:text-navy-700 hover:bg-slate-100 ml-1"
                          >
                            <Edit2 className="w-3.5 h-3.5" />
                          </button>
                        )}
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

      {/* Add/Edit Item Modal */}
      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? `Edit ${editing.item_code}` : 'Add Catalogue Item'} size="lg">
        <form onSubmit={handleSave} className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Item Code *</label>
            <input
              required
              disabled={!!editing}
              value={form.item_code}
              onChange={(e) => setForm({ ...form, item_code: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg disabled:bg-slate-100"
              placeholder="e.g. STN-051"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Category *</label>
            <select
              required
              value={form.category_id}
              onChange={(e) => setForm({ ...form, category_id: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
            >
              {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="block font-semibold text-slate-700 mb-1">Item Name *</label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block font-semibold text-slate-700 mb-1">Description</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Base Unit *</label>
            <input
              required
              value={form.base_unit}
              onChange={(e) => setForm({ ...form, base_unit: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Pack Unit *</label>
            <input
              required
              value={form.pack_unit}
              onChange={(e) => setForm({ ...form, pack_unit: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Pack Size (base units/pack) *</label>
            <input
              type="number"
              min={1}
              required
              value={form.pack_size}
              onChange={(e) => setForm({ ...form, pack_size: Number(e.target.value) })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">MOQ (base units) *</label>
            <input
              type="number"
              min={1}
              required
              value={form.moq}
              onChange={(e) => setForm({ ...form, moq: Number(e.target.value) })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Standard GST (%)</label>
            <input
              type="number"
              step="0.01"
              min={0}
              value={form.standard_gst_rate}
              onChange={(e) => setForm({ ...form, standard_gst_rate: Number(e.target.value) })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Reference Unit Cost (INR)</label>
            <input
              type="number"
              step="0.01"
              min={0}
              value={form.reference_unit_cost}
              onChange={(e) => setForm({ ...form, reference_unit_cost: Number(e.target.value) })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg"
            />
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border border-slate-300 font-medium">Cancel</button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-navy-900 text-white font-semibold">Save Item</button>
          </div>
        </form>
      </Modal>

      {/* School-Specific Safety Stock Modal */}
      <Modal
        open={!!ssModalItem}
        onClose={() => setSsModalItem(null)}
        title={`School Safety Stock — ${ssModalItem?.name}`}
      >
        <div className="space-y-3 text-xs">
          <p className="text-slate-500">
            Configure school-specific safety stock and minimum warning level (in {ssModalItem?.base_unit}s).
          </p>
          {schools.map((sc) => (
            <div key={sc.id} className="p-3 rounded-lg border border-slate-200 flex flex-wrap items-end gap-3">
              <div className="flex-1 min-w-[140px]">
                <p className="font-semibold text-slate-800">{sc.name}</p>
                <p className="text-[11px] text-slate-500 font-mono">{sc.school_code}</p>
              </div>
              <div>
                <label className="block text-[10px] font-medium text-slate-500 mb-0.5">Safety Stock</label>
                <input
                  type="number"
                  min={0}
                  value={ssValues[sc.id]?.safety_stock ?? 0}
                  onChange={(e) => setSsValues({
                    ...ssValues,
                    [sc.id]: { ...ssValues[sc.id], safety_stock: Number(e.target.value) },
                  })}
                  className="w-24 px-2 py-1.5 border border-slate-300 rounded-md"
                />
              </div>
              <div>
                <label className="block text-[10px] font-medium text-slate-500 mb-0.5">Min Level</label>
                <input
                  type="number"
                  min={0}
                  value={ssValues[sc.id]?.minimum_level ?? 0}
                  onChange={(e) => setSsValues({
                    ...ssValues,
                    [sc.id]: { ...ssValues[sc.id], minimum_level: Number(e.target.value) },
                  })}
                  className="w-24 px-2 py-1.5 border border-slate-300 rounded-md"
                />
              </div>
              {hasRole('admin', 'purchase_officer', 'store_keeper') && (
                <button
                  onClick={() => saveSafety(sc.id)}
                  className="px-3 py-1.5 rounded-md bg-blue-600 text-white font-semibold hover:bg-blue-700 inline-flex items-center gap-1"
                >
                  <Scale className="w-3 h-3" /> Save
                </button>
              )}
            </div>
          ))}
        </div>
      </Modal>
    </div>
  );
};
