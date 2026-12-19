import React, { useEffect, useState, useCallback } from 'react';
import { Plus, Check, X } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function EngineeringPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const [tab, setTab] = useState('ecos');
  const [ecos, setEcos] = useState([]);
  const [products, setProducts] = useState([]);
  const [bom, setBom] = useState([]);
  const [reqs, setReqs] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ change_type: 'ECR', title: '', customer_id: '', from_revision: 'Rev A', to_revision: 'Rev B', priority: 'High', reason: '', description: '', impact_assessment: '' });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [eRes, pRes, bRes, rRes] = await Promise.all([
        api.get('/engineering/ecos'),
        api.get('/engineering/products'),
        api.get('/engineering/bom'),
        api.get('/engineering/requirements'),
      ]);
      setEcos(eRes.data.items || []);
      setProducts(pRes.data.items || []);
      setBom(bRes.data.items || []);
      setReqs(rRes.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load engineering data', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'eco') load();
  }, [liveEvent, load]);
  useEffect(() => {
    if (hasPermission('customers', 'view')) {
      api.get('/customers?per_page=100').then((r) => setCustomers(r.data.items || [])).catch(() => {});
    }
  }, [hasPermission]);

  const handleCreateEco = async (e) => {
    e.preventDefault();
    try {
      await api.post('/engineering/ecos', form);
      pushToast('ECR/ECO submitted for review', 'success');
      setShowCreate(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to submit ECO', 'error');
    }
  };

  const decide = async (eco, decision) => {
    try {
      await api.post(`/engineering/ecos/${eco.id}/decision`, { decision, notes: `${decision} via Engineering Portal` });
      pushToast(`${eco.eco_number} ${decision}`, 'success');
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Action denied', 'error');
    }
  };

  const ecoCols = [
    { key: 'eco_number', label: 'ECO/ECR #', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.eco_number}</span> },
    { key: 'title', label: 'Title', render: (r) => <span className="font-medium">{r.title}</span> },
    { key: 'customer_name', label: 'Customer' },
    { key: 'rev', label: 'Revision', render: (r) => <span className="text-xs">{r.from_revision} → <strong>{r.to_revision}</strong></span> },
    { key: 'priority', label: 'Priority', render: (r) => <StatusBadge status={r.priority} /> },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
    {
      key: 'actions', label: 'Review', sortable: false,
      render: (r) => r.status === 'Pending Review' && hasPermission('engineering', 'approve') ? (
        <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
          <button onClick={() => decide(r, 'Approved')} className="px-2 py-1 text-[11px] font-medium rounded bg-emerald-600 text-white hover:bg-emerald-700 inline-flex items-center gap-1"><Check className="w-3 h-3" /> Approve</button>
          <button onClick={() => decide(r, 'Rejected')} className="px-2 py-1 text-[11px] font-medium rounded bg-rose-600 text-white hover:bg-rose-700 inline-flex items-center gap-1"><X className="w-3 h-3" /> Reject</button>
        </div>
      ) : <span className="text-xs text-slate-400">{r.approved_by_name || '—'}</span>,
    },
  ];

  const prodCols = [
    { key: 'sku', label: 'SKU', render: (r) => <span className="font-mono text-xs font-semibold">{r.sku}</span> },
    { key: 'name', label: 'Product Name' },
    { key: 'customer_name', label: 'Customer' },
    { key: 'revision', label: 'Rev' },
    { key: 'lifecycle_stage', label: 'Stage', render: (r) => <StatusBadge status={r.lifecycle_stage} /> },
    { key: 'unit_cost', label: 'Unit Cost', render: (r) => `$${Number(r.unit_cost || 0).toLocaleString()}` },
  ];

  const bomCols = [
    { key: 'part_number', label: 'Part Number', render: (r) => <span className="font-mono text-xs font-semibold">{r.part_number}</span> },
    { key: 'product_sku', label: 'Assembly SKU' },
    { key: 'description', label: 'Description' },
    { key: 'manufacturer', label: 'Manufacturer' },
    { key: 'quantity', label: 'Qty' },
    { key: 'obsolescence_status', label: 'Lifecycle', render: (r) => <StatusBadge status={r.obsolescence_status} /> },
    { key: 'alternate_part', label: 'Alternate Source' },
  ];

  const reqCols = [
    { key: 'req_code', label: 'Req ID', render: (r) => <span className="font-mono text-xs font-semibold">{r.req_code}</span> },
    { key: 'project_code', label: 'Project' },
    { key: 'title', label: 'Requirement' },
    { key: 'category', label: 'Category' },
    { key: 'verification_method', label: 'Verification' },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="R&D & Engineering Management"
        subtitle="Engineering Change Orders (ECO/ECR), product revisions, BOM management, obsolescence & requirements traceability."
        actions={
          hasPermission('engineering', 'create') && (
            <button onClick={() => setShowCreate(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> Submit ECR / ECO
            </button>
          )
        }
      />

      <div className="flex gap-1 border-b border-slate-200 dark:border-slate-800">
        {[['ecos', 'ECO / ECR Queue'], ['products', 'Products & Specs'], ['bom', 'BOM & Alternates'], ['reqs', 'Requirements Traceability']].map(([k, lbl]) => (
          <button key={k} onClick={() => setTab(k)} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === k ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>
            {lbl}
          </button>
        ))}
      </div>

      {tab === 'ecos' && <DataTable columns={ecoCols} data={ecos} loading={loading} />}
      {tab === 'products' && <DataTable columns={prodCols} data={products} loading={loading} />}
      {tab === 'bom' && <DataTable columns={bomCols} data={bom} loading={loading} />}
      {tab === 'reqs' && <DataTable columns={reqCols} data={reqs} loading={loading} />}

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Submit Engineering Change Request / Order">
        <form onSubmit={handleCreateEco} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Type</label><select className="input-field" value={form.change_type} onChange={(e) => setForm({ ...form, change_type: e.target.value })}><option>ECR</option><option>ECO</option></select></div>
            <div><label className="label">Priority</label><select className="input-field" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}><option>Critical</option><option>High</option><option>Medium</option></select></div>
          </div>
          {customers.length > 0 && (
            <div><label className="label">Customer</label><select required className="input-field" value={form.customer_id} onChange={(e) => setForm({ ...form, customer_id: e.target.value })}><option value="">Select…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          )}
          <div><label className="label">Title</label><input required className="input-field" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">From Revision</label><input className="input-field" value={form.from_revision} onChange={(e) => setForm({ ...form, from_revision: e.target.value })} /></div>
            <div><label className="label">To Revision</label><input className="input-field" value={form.to_revision} onChange={(e) => setForm({ ...form, to_revision: e.target.value })} /></div>
          </div>
          <div><label className="label">Reason</label><input className="input-field" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></div>
          <div><label className="label">Impact Assessment</label><textarea rows={2} className="input-field" value={form.impact_assessment} onChange={(e) => setForm({ ...form, impact_assessment: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Submit Change</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
