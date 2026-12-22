import React, { useEffect, useState } from 'react';
import { Plus, Trash2, CalendarDays } from 'lucide-react';
import api, { getApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { School } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, formatDate } from '../components/ui';

export const CalendarPage: React.FC = () => {
  const { hasRole } = useAuth();
  const canCreate = hasRole('admin', 'purchase_officer', 'principal');
  const [events, setEvents] = useState<any[]>([]);
  const [schools, setSchools] = useState<School[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [modalOpen, setModalOpen] = useState(false);

  const [form, setForm] = useState({
    school_id: 'all', event_name: '', event_type: 'exam', start_date: '', end_date: '', demand_factor: 1.35, notes: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const [eRes, sRes] = await Promise.all([api.get('/calendar'), api.get('/schools')]);
      setEvents(eRes.data.events || []);
      setSchools(sRes.data.schools || []);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/calendar', form);
      setSuccess('Calendar event added. Re-run AI Forecasting to incorporate new event.');
      setModalOpen(false);
      setForm({ school_id: 'all', event_name: '', event_type: 'exam', start_date: '', end_date: '', demand_factor: 1.35, notes: '' });
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.delete(`/calendar/${id}`);
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">School Academic Calendar</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Terms, exams, holidays, and vacations feed directly into the AI demand forecasting model
          </p>
        </div>
        {canCreate && (
          <button
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Event
          </button>
        )}
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      <Card>
        {loading ? (
          <LoadingState />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2.5 px-2">Event</th>
                  <th className="py-2.5 px-2">Type</th>
                  <th className="py-2.5 px-2">Scope</th>
                  <th className="py-2.5 px-2">Start Date</th>
                  <th className="py-2.5 px-2">End Date</th>
                  <th className="py-2.5 px-2 text-right">Demand Factor</th>
                  {hasRole('admin', 'purchase_officer') && <th className="py-2.5 px-2 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {events.map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-2 font-medium text-slate-900 inline-flex items-center gap-2">
                      <CalendarDays className="w-3.5 h-3.5 text-slate-400" />
                      {ev.event_name}
                    </td>
                    <td className="py-2.5 px-2"><StatusBadge status={ev.event_type} /></td>
                    <td className="py-2.5 px-2 text-slate-600">{ev.school_name}</td>
                    <td className="py-2.5 px-2">{formatDate(ev.start_date)}</td>
                    <td className="py-2.5 px-2">{formatDate(ev.end_date)}</td>
                    <td className="py-2.5 px-2 text-right font-semibold">{ev.demand_factor}×</td>
                    {hasRole('admin', 'purchase_officer') && (
                      <td className="py-2.5 px-2 text-right">
                        <button onClick={() => handleDelete(ev.id)} className="p-1 text-slate-400 hover:text-rose-600">
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Add Calendar Event">
        <form onSubmit={handleSave} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Event Name *</label>
            <input required value={form.event_name} onChange={(e) => setForm({ ...form, event_name: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Event Type *</label>
              <select value={form.event_type} onChange={(e) => setForm({ ...form, event_type: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
                <option value="term">Academic Term</option>
                <option value="exam">Examination Period</option>
                <option value="holiday">Holiday</option>
                <option value="vacation">Vacation Period</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">School Scope</label>
              <select value={form.school_id} onChange={(e) => setForm({ ...form, school_id: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
                {hasRole('admin', 'purchase_officer') && <option value="all">All Schools</option>}
                {schools.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Start Date *</label>
              <input type="date" required value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">End Date *</label>
              <input type="date" required value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
            </div>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Expected Demand Multiplier</label>
            <input type="number" step="0.05" min={0} value={form.demand_factor} onChange={(e) => setForm({ ...form, demand_factor: Number(e.target.value) })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-lg font-semibold">Save Event</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
