import React, { useEffect, useState, useCallback } from 'react';
import { Plus, Save } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, Modal } from '../../components/UI';

export default function AdminRolesPage() {
  const { pushToast } = useAuth();
  const [roles, setRoles] = useState([]);
  const [perms, setPerms] = useState([]);
  const [history, setHistory] = useState([]);
  const [selected, setSelected] = useState(null);
  const [draftPerms, setDraftPerms] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ name: '', display_name: '', portal_type: 'internal', department: '', description: '' });

  const load = useCallback(async () => {
    try {
      const [rRes, pRes, hRes] = await Promise.all([api.get('/roles'), api.get('/roles/permissions'), api.get('/roles/history')]);
      const roleList = rRes.data.items || [];
      setRoles(roleList);
      setPerms(pRes.data.items || []);
      setHistory(hRes.data.items || []);
      if (roleList.length && !selected) {
        setSelected(roleList[0]);
        setDraftPerms(roleList[0].permissions || []);
      }
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load roles', 'error');
    }
  }, [pushToast]);

  useEffect(() => { load(); }, []);

  const selectRole = (r) => {
    setSelected(r);
    setDraftPerms(r.permissions || []);
  };

  const togglePerm = (code) => {
    setDraftPerms((prev) => (prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]));
  };

  const savePermissions = async () => {
    if (!selected) return;
    await api.put(`/roles/${selected.id}`, { permissions: draftPerms });
    pushToast(`Saved permissions for ${selected.display_name}`, 'success');
    load();
  };

  const createRole = async (e) => {
    e.preventDefault();
    try {
      const res = await api.post('/roles', { ...form, permissions: ['projects.view', 'collaboration.view'] });
      pushToast('Custom role created', 'success');
      setShowCreate(false);
      await load();
      selectRole(res.data);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Create failed', 'error');
    }
  };

  const modules = Array.from(new Set(perms.map((p) => p.module)));
  const actions = ['view', 'create', 'edit', 'delete', 'approve', 'reject', 'download', 'export', 'share', 'assign', 'escalate'];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Roles & Granular RBAC Matrix"
        subtitle="Configure custom roles and module × action permissions with full permission-change history."
        actions={<button onClick={() => setShowCreate(true)} className="btn-primary"><Plus className="w-4 h-4" /> Create Custom Role</button>}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="card p-3 lg:col-span-3 space-y-1.5 max-h-[600px] overflow-y-auto">
          {roles.map((r) => (
            <button
              key={r.id}
              onClick={() => selectRole(r)}
              className={`w-full text-left p-2.5 rounded-lg border text-xs transition-colors ${
                selected?.id === r.id ? 'bg-sky-50 border-sky-400 dark:bg-sky-950/50 dark:border-sky-600' : 'border-transparent hover:bg-slate-50 dark:hover:bg-slate-800'
              }`}
            >
              <p className="font-semibold text-slate-900 dark:text-white">{r.display_name}</p>
              <p className="text-[10px] text-slate-500 uppercase">{r.portal_type} · {(r.permissions || []).length} perms</p>
            </button>
          ))}
        </div>

        <div className="card p-4 lg:col-span-9 space-y-3 overflow-x-auto">
          {selected && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-slate-200 dark:border-slate-800">
                <div>
                  <h3 className="text-sm font-semibold">{selected.display_name}</h3>
                  <p className="text-xs text-slate-500">{selected.description}</p>
                </div>
                <button onClick={savePermissions} className="btn-primary text-xs"><Save className="w-3.5 h-3.5" /> Save Permissions</button>
              </div>
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-[10px] uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                    <th className="py-2 pr-3">Module</th>
                    {actions.map((a) => <th key={a} className="py-2 px-1 text-center">{a}</th>)}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {modules.map((m) => (
                    <tr key={m}>
                      <td className="py-2 pr-3 font-medium capitalize">{m}</td>
                      {actions.map((a) => {
                        const code = `${m}.${a}`;
                        return (
                          <td key={a} className="py-2 px-1 text-center">
                            <input
                              type="checkbox"
                              checked={draftPerms.includes(code)}
                              onChange={() => togglePerm(code)}
                              className="rounded text-sky-600 focus:ring-sky-500"
                            />
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      </div>

      <div className="card p-4">
        <h3 className="text-sm font-semibold mb-2">Permission Change History</h3>
        <div className="space-y-1.5 text-xs max-h-48 overflow-y-auto">
          {history.length === 0 ? <p className="text-slate-500">No changes recorded yet.</p> : history.map((h) => (
            <div key={h.id} className="flex items-center justify-between py-1.5 border-b border-slate-100 dark:border-slate-800 last:border-0">
              <span><strong>{h.change_type}</strong> — {h.role_name || h.target_user_name || ''} by {h.actor_name}</span>
              <span className="text-[11px] text-slate-400">{new Date(h.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create Custom Role">
        <form onSubmit={createRole} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Display Name</label><input required className="input-field" value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value, name: e.target.value.toLowerCase().replace(/\s+/g, '_') })} /></div>
            <div><label className="label">Portal Type</label><select className="input-field" value={form.portal_type} onChange={(e) => setForm({ ...form, portal_type: e.target.value })}><option value="internal">Internal</option><option value="customer">Customer</option></select></div>
          </div>
          <div><label className="label">Department</label><input className="input-field" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} /></div>
          <div><label className="label">Description</label><textarea rows={2} className="input-field" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create Role</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
