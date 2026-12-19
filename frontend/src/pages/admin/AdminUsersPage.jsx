import React, { useEffect, useState, useCallback } from 'react';
import { Plus, Trash2, UserCog } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function AdminUsersPage() {
  const { pushToast } = useAuth();
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [manageUser, setManageUser] = useState(null);
  const [form, setForm] = useState({ email: '', full_name: '', password: 'Password@123', portal_type: 'internal', department: '', primary_customer_id: '', role_ids: [], customer_ids: [] });
  const [addRoleId, setAddRoleId] = useState('');
  const [addRoleExp, setAddRoleExp] = useState('');
  const [addCustId, setAddCustId] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [uRes, rRes, cRes] = await Promise.all([api.get('/users'), api.get('/roles'), api.get('/customers?per_page=100')]);
      setUsers(uRes.data.items || []);
      setRoles(rRes.data.items || []);
      setCustomers(cRes.data.items || []);
      if (manageUser) {
        const refreshed = (uRes.data.items || []).find((x) => x.id === manageUser.id);
        if (refreshed) setManageUser(refreshed);
      }
    } catch (err) {
      pushToast(err.response?.data?.error || 'Admin access required', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast, manageUser?.id]);

  useEffect(() => { load(); }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/users', {
        ...form,
        role_ids: form.role_ids.map(Number),
        customer_ids: form.customer_ids.map(Number),
        primary_customer_id: form.portal_type === 'customer' ? form.primary_customer_id : null,
      });
      pushToast('User created successfully', 'success');
      setShowCreate(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to create user', 'error');
    }
  };

  const assignRole = async () => {
    if (!addRoleId) return;
    await api.post(`/users/${manageUser.id}/roles`, { role_id: Number(addRoleId), expires_at: addRoleExp || null });
    pushToast('Role assigned', 'success');
    setAddRoleId(''); setAddRoleExp('');
    load();
  };

  const revokeRole = async (urId) => {
    await api.delete(`/users/${manageUser.id}/roles/${urId}`);
    pushToast('Role revoked', 'success');
    load();
  };

  const assignCustomer = async () => {
    if (!addCustId) return;
    await api.post(`/users/${manageUser.id}/customers`, { customer_id: Number(addCustId) });
    pushToast('Customer access granted', 'success');
    setAddCustId('');
    load();
  };

  const revokeCustomer = async (caId) => {
    await api.delete(`/users/${manageUser.id}/customers/${caId}`);
    pushToast('Customer access revoked', 'success');
    load();
  };

  const columns = [
    { key: 'full_name', label: 'Name', render: (r) => <div><p className="font-medium text-slate-900 dark:text-white">{r.full_name}</p><p className="text-[11px] text-slate-500">{r.email}</p></div> },
    { key: 'portal_type', label: 'Portal', render: (r) => <span className="uppercase text-[10px] font-bold px-2 py-0.5 rounded bg-navy-50 text-navy-800 dark:bg-navy-800 dark:text-sky-300">{r.portal_type}</span> },
    { key: 'department', label: 'Department' },
    { key: 'roles', label: 'Active Roles', sortable: false, render: (r) => <div className="flex flex-wrap gap-1">{(r.roles || []).map((ro) => <span key={ro.id} className="text-[10px] px-1.5 py-0.5 rounded bg-sky-50 text-sky-700 dark:bg-sky-950 dark:text-sky-300">{ro.display_name}</span>)}</div> },
    { key: 'tenant', label: 'Tenant / Customers', sortable: false, render: (r) => r.portal_type === 'customer' ? r.primary_customer_name : r.all_customers ? <span className="text-xs font-semibold text-emerald-600">All Customers</span> : `${(r.assigned_customers || []).filter((c) => c.is_active).length} assigned` },
    { key: 'is_active', label: 'Status', render: (r) => <StatusBadge status={r.is_active ? 'Active' : 'Inactive'} /> },
    { key: 'actions', label: 'Manage', sortable: false, render: (r) => <button onClick={(e) => { e.stopPropagation(); setManageUser(r); }} className="btn-secondary py-1 px-2 text-xs"><UserCog className="w-3.5 h-3.5" /> Access</button> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Users & Multi-Tenant Access Control"
        subtitle="Create users, assign multiple roles with optional temporary expiry, and strictly manage customer-level data access."
        actions={<button onClick={() => setShowCreate(true)} className="btn-primary"><Plus className="w-4 h-4" /> Create User</button>}
      />

      <DataTable columns={columns} data={users} loading={loading} onRowClick={setManageUser} />

      {/* Manage User Roles & Customer Access Modal */}
      <Modal open={!!manageUser} onClose={() => setManageUser(null)} title={manageUser ? `Access Governance: ${manageUser.full_name}` : ''} maxWidth="max-w-2xl">
        {manageUser && (
          <div className="space-y-5 text-xs">
            <div>
              <h4 className="font-semibold text-sm mb-2">Role Assignments (Supports Temporary Expiry)</h4>
              <div className="space-y-1.5 mb-3">
                {(manageUser.user_roles || []).map((ur) => (
                  <div key={ur.id} className="p-2 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold">{ur.role_display_name}</span>
                      {ur.expires_at && <span className="ml-2 text-amber-600">Expires: {new Date(ur.expires_at).toLocaleDateString()}</span>}
                      {ur.is_revoked && <span className="ml-2 text-rose-600 font-semibold">REVOKED</span>}
                    </div>
                    {!ur.is_revoked && (
                      <button onClick={() => revokeRole(ur.id)} className="text-rose-600 hover:underline inline-flex items-center gap-1"><Trash2 className="w-3 h-3" /> Revoke</button>
                    )}
                  </div>
                ))}
              </div>
              <div className="flex flex-wrap gap-2">
                <select value={addRoleId} onChange={(e) => setAddRoleId(e.target.value)} className="input-field flex-1 text-xs py-1.5">
                  <option value="">Select role to assign…</option>
                  {roles.map((r) => <option key={r.id} value={r.id}>{r.display_name} ({r.portal_type})</option>)}
                </select>
                <input type="datetime-local" value={addRoleExp} onChange={(e) => setAddRoleExp(e.target.value)} className="input-field w-auto text-xs py-1.5" title="Optional expiry" />
                <button onClick={assignRole} className="btn-primary py-1.5 text-xs">Assign</button>
              </div>
            </div>

            {manageUser.portal_type !== 'customer' && (
              <div className="border-t border-slate-200 dark:border-slate-800 pt-4">
                <h4 className="font-semibold text-sm mb-2">Authorized Customer Accounts</h4>
                <div className="space-y-1.5 mb-3">
                  {(manageUser.assigned_customers || []).map((ca) => (
                    <div key={ca.id} className="p-2 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold">{ca.customer_name}</span> <span className="text-slate-400">({ca.customer_code})</span>
                        {ca.is_revoked && <span className="ml-2 text-rose-600 font-semibold">REVOKED</span>}
                      </div>
                      {!ca.is_revoked && (
                        <button onClick={() => revokeCustomer(ca.id)} className="text-rose-600 hover:underline inline-flex items-center gap-1"><Trash2 className="w-3 h-3" /> Revoke</button>
                      )}
                    </div>
                  ))}
                </div>
                <div className="flex gap-2">
                  <select value={addCustId} onChange={(e) => setAddCustId(e.target.value)} className="input-field flex-1 text-xs py-1.5">
                    <option value="">Grant customer account…</option>
                    {customers.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.customer_code})</option>)}
                  </select>
                  <button onClick={assignCustomer} className="btn-primary py-1.5 text-xs">Grant Access</button>
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Create User Modal */}
      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create Enterprise User">
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Full Name</label><input required className="input-field" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
            <div><label className="label">Email</label><input required type="email" className="input-field" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Portal Type</label><select className="input-field" value={form.portal_type} onChange={(e) => setForm({ ...form, portal_type: e.target.value })}><option value="internal">Internal Ops</option><option value="customer">Customer Portal</option><option value="admin">Admin Portal</option></select></div>
            <div><label className="label">Department</label><input className="input-field" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} /></div>
          </div>
          <div><label className="label">Temporary Password</label><input required className="input-field" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></div>
          {form.portal_type === 'customer' && (
            <div><label className="label">Primary Customer (Tenant Isolation)</label><select required className="input-field" value={form.primary_customer_id} onChange={(e) => setForm({ ...form, primary_customer_id: e.target.value })}><option value="">Select customer…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          )}
          <div>
            <label className="label">Initial Role</label>
            <select className="input-field" value={form.role_ids[0] || ''} onChange={(e) => setForm({ ...form, role_ids: e.target.value ? [e.target.value] : [] })}>
              <option value="">Select role…</option>
              {roles.map((r) => <option key={r.id} value={r.id}>{r.display_name}</option>)}
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create User</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
