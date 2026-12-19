import React, { useEffect, useState, useCallback } from 'react';
import { Plus, Building2, AlertCircle } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function CustomersPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({
    customer_code: '', name: '', industry: 'Aerospace & Defense', tier: 'Enterprise',
    primary_contact_name: '', primary_contact_email: '', headquarters: '', contract_value: 0,
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/customers', { params: statusFilter ? { status: statusFilter } : {} });
      setRows(res.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load customers', 'error');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'customer') load();
  }, [liveEvent, load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/customers', form);
      pushToast('Customer onboarded successfully', 'success');
      setShowCreate(false);
      setForm({ customer_code: '', name: '', industry: 'Aerospace & Defense', tier: 'Enterprise', primary_contact_name: '', primary_contact_email: '', headquarters: '', contract_value: 0 });
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Create failed', 'error');
    }
  };

  const columns = [
    { key: 'customer_code', label: 'Customer ID', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.customer_code}</span> },
    { key: 'name', label: 'Customer Name', render: (r) => <span className="font-medium text-slate-900 dark:text-white">{r.name}</span> },
    { key: 'industry', label: 'Industry' },
    { key: 'tier', label: 'Tier' },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
    { key: 'health_score', label: 'Health', render: (r) => <span className={`font-semibold ${r.health_score >= 85 ? 'text-emerald-600' : r.health_score >= 70 ? 'text-amber-600' : 'text-rose-600'}`}>{r.health_score}%</span> },
    { key: 'account_manager_name', label: 'Account Manager' },
    { key: 'contract_value', label: 'Contract Value', render: (r) => `$${Number(r.contract_value || 0).toLocaleString()}` },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Customers & Account Management"
        subtitle="Multi-tenant customer accounts, onboarding status, health scores, and escalations."
        actions={
          hasPermission('customers', 'create') && (
            <button onClick={() => setShowCreate(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> Onboard Customer
            </button>
          )
        }
      />

      <DataTable
        columns={columns}
        data={rows}
        loading={loading}
        onRowClick={setSelected}
        filterSlot={
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="input-field w-auto py-1.5 text-xs">
            <option value="">All Statuses</option>
            <option value="Active">Active</option>
            <option value="Onboarding">Onboarding</option>
            <option value="Escalated">Escalated</option>
          </select>
        }
      />

      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected ? `${selected.name} (${selected.customer_code})` : ''}>
        {selected && (
          <div className="space-y-3 text-sm">
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div><p className="text-slate-500">Industry</p><p className="font-medium">{selected.industry}</p></div>
              <div><p className="text-slate-500">Tier / Status</p><StatusBadge status={selected.status} /></div>
              <div><p className="text-slate-500">Primary Contact</p><p className="font-medium">{selected.primary_contact_name}</p><p className="text-slate-500">{selected.primary_contact_email}</p></div>
              <div><p className="text-slate-500">Headquarters</p><p className="font-medium">{selected.headquarters || '—'}</p></div>
              <div><p className="text-slate-500">Onboarding Stage</p><p className="font-medium">{selected.onboarding_stage}</p></div>
              <div><p className="text-slate-500">Health Score</p><p className="font-semibold">{selected.health_score}%</p></div>
            </div>
            {selected.escalation_notes && (
              <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 flex items-start gap-2 text-xs text-rose-800 dark:text-rose-200">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <div><p className="font-semibold">Escalation Notes</p><p className="mt-0.5">{selected.escalation_notes}</p></div>
              </div>
            )}
          </div>
        )}
      </Modal>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Onboard New Customer">
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Customer Code</label><input required className="input-field" placeholder="CUST-ACME" value={form.customer_code} onChange={(e) => setForm({ ...form, customer_code: e.target.value })} /></div>
            <div><label className="label">Tier</label><select className="input-field" value={form.tier} onChange={(e) => setForm({ ...form, tier: e.target.value })}><option>Strategic</option><option>Enterprise</option><option>Growth</option></select></div>
          </div>
          <div><label className="label">Company Name</label><input required className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Industry</label><input className="input-field" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} /></div>
            <div><label className="label">Contract Value ($)</label><input type="number" className="input-field" value={form.contract_value} onChange={(e) => setForm({ ...form, contract_value: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Primary Contact</label><input className="input-field" value={form.primary_contact_name} onChange={(e) => setForm({ ...form, primary_contact_name: e.target.value })} /></div>
            <div><label className="label">Contact Email</label><input type="email" className="input-field" value={form.primary_contact_email} onChange={(e) => setForm({ ...form, primary_contact_email: e.target.value })} /></div>
          </div>
          <div><label className="label">Headquarters</label><input className="input-field" value={form.headquarters} onChange={(e) => setForm({ ...form, headquarters: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary"><Building2 className="w-4 h-4" /> Create Customer</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
