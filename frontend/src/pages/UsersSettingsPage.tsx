import React, { useEffect, useState } from 'react';
import { Plus, Shield, Activity } from 'lucide-react';
import api, { getApiError } from '../services/api';
import type { User, School } from '../types';
import { Card, StatusBadge, Modal, LoadingState, ErrorBanner, SuccessBanner, formatDate } from '../components/ui';

export const UsersSettingsPage: React.FC = () => {
  const [tab, setTab] = useState<'users' | 'schools' | 'audit'>('users');
  const [users, setUsers] = useState<User[]>([]);
  const [schools, setSchools] = useState<School[]>([]);
  const [roles, setRoles] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [userModal, setUserModal] = useState(false);
  const [form, setForm] = useState({
    username: '', email: '', full_name: '', password: '', role: 'store_keeper', assigned_school_id: '',
  });

  const load = async () => {
    setLoading(true);
    try {
      const [uRes, sRes, rRes, lRes] = await Promise.all([
        api.get('/users'),
        api.get('/schools'),
        api.get('/roles'),
        api.get('/audit-logs', { params: { per_page: 50 } }),
      ]);
      setUsers(uRes.data.users || []);
      setSchools(sRes.data.schools || []);
      setRoles(rRes.data.roles || []);
      setLogs(lRes.data.logs || []);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await api.post('/users', {
        ...form,
        assigned_school_id: form.assigned_school_id ? Number(form.assigned_school_id) : null,
      });
      setSuccess(`User '${form.username}' created.`);
      setUserModal(false);
      setForm({ username: '', email: '', full_name: '', password: '', role: 'store_keeper', assigned_school_id: '' });
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  const toggleActive = async (u: User) => {
    try {
      await api.put(`/users/${u.id}`, { is_active: !u.is_active });
      load();
    } catch (err) {
      setError(getApiError(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Administration: Users, Schools &amp; Audit</h1>
          <p className="text-xs text-slate-500 mt-0.5">Role-based access control and system-wide activity monitoring</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs">
            <button onClick={() => setTab('users')} className={`px-3 py-1.5 rounded-md font-semibold ${tab === 'users' ? 'bg-navy-900 text-white' : 'text-slate-600'}`}>Users</button>
            <button onClick={() => setTab('schools')} className={`px-3 py-1.5 rounded-md font-semibold ${tab === 'schools' ? 'bg-navy-900 text-white' : 'text-slate-600'}`}>Schools</button>
            <button onClick={() => setTab('audit')} className={`px-3 py-1.5 rounded-md font-semibold inline-flex items-center gap-1 ${tab === 'audit' ? 'bg-navy-900 text-white' : 'text-slate-600'}`}><Activity className="w-3.5 h-3.5" /> Audit Logs</button>
          </div>
          {tab === 'users' && (
            <button onClick={() => setUserModal(true)} className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold">
              <Plus className="w-4 h-4" /> Add User
            </button>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} onClose={() => setError('')} />}
      {success && <SuccessBanner message={success} onClose={() => setSuccess('')} />}

      {loading ? (
        <LoadingState />
      ) : tab === 'users' ? (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 px-2">Username</th>
                  <th className="py-2 px-2">Full Name</th>
                  <th className="py-2 px-2">Email</th>
                  <th className="py-2 px-2">Role</th>
                  <th className="py-2 px-2">Assigned School</th>
                  <th className="py-2 px-2">Status</th>
                  <th className="py-2 px-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-2 font-mono font-semibold text-navy-700">{u.username}</td>
                    <td className="py-2.5 px-2 font-medium text-slate-900">{u.full_name}</td>
                    <td className="py-2.5 px-2 text-slate-600">{u.email}</td>
                    <td className="py-2.5 px-2 inline-flex items-center gap-1"><Shield className="w-3 h-3 text-blue-600" /> {u.role_display_name}</td>
                    <td className="py-2.5 px-2 text-slate-600">{u.assigned_school_name || 'All Schools'}</td>
                    <td className="py-2.5 px-2"><StatusBadge status={u.is_active ? 'active' : 'inactive'} /></td>
                    <td className="py-2.5 px-2 text-right">
                      <button onClick={() => toggleActive(u)} className="text-xs font-medium text-blue-600 hover:underline">
                        {u.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : tab === 'schools' ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {schools.map((sc) => (
            <Card key={sc.id} title={sc.name} subtitle={sc.school_code}>
              <div className="text-xs space-y-1.5 text-slate-600">
                <p><strong>City:</strong> {sc.city || '—'}</p>
                <p><strong>Address:</strong> {sc.address || '—'}</p>
                <p><strong>Email:</strong> {sc.contact_email || '—'}</p>
                <p><strong>Students:</strong> {sc.student_count}</p>
                <div className="pt-2"><StatusBadge status={sc.is_active ? 'active' : 'inactive'} /></div>
              </div>
            </Card>
          ))}
        </div>
      ) : (
        <Card title="Recent System Audit Trail">
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-200">
                  <th className="py-2 px-2">Timestamp</th>
                  <th className="py-2 px-2">User</th>
                  <th className="py-2 px-2">Role</th>
                  <th className="py-2 px-2">Action</th>
                  <th className="py-2 px-2">Entity</th>
                  <th className="py-2 px-2">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50">
                    <td className="py-2 px-2 text-slate-500 whitespace-nowrap">{formatDate(l.created_at)}</td>
                    <td className="py-2 px-2 font-mono">{l.username}</td>
                    <td className="py-2 px-2">{l.role_name}</td>
                    <td className="py-2 px-2 font-semibold text-navy-700">{l.action}</td>
                    <td className="py-2 px-2">{l.entity_type} #{l.entity_id || '—'}</td>
                    <td className="py-2 px-2 font-mono text-[10px] text-slate-500 truncate max-w-xs">{l.details ? JSON.stringify(l.details) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Modal open={userModal} onClose={() => setUserModal(false)} title="Create New User">
        <form onSubmit={handleCreateUser} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Username *</label>
              <input required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Full Name *</label>
              <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
            </div>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Email *</label>
            <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Temporary Password (min 6 chars) *</label>
            <input type="password" minLength={6} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Role *</label>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
                {roles.map((r) => <option key={r.id} value={r.name}>{r.display_name}</option>)}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Assigned School</label>
              <select value={form.assigned_school_id} onChange={(e) => setForm({ ...form, assigned_school_id: e.target.value })} className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white">
                <option value="">All Schools (PO/Admin)</option>
                {schools.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setUserModal(false)} className="px-4 py-2 border border-slate-300 rounded-lg">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-navy-900 text-white rounded-lg font-semibold">Create User</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
