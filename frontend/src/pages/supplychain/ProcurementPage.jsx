import React, { useEffect, useState, useCallback } from 'react';
import { Plus } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function ProcurementPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const [tab, setTab] = useState('pos');
  const [pos, setPos] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ customer_id: '', supplier_id: '', part_description: '', quantity: 100, unit_price: 25, expected_delivery: '' });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [pRes, sRes] = await Promise.all([api.get('/procurement/purchase-orders'), api.get('/procurement/suppliers')]);
      setPos(pRes.data.items || []);
      setSuppliers(sRes.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load procurement data', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'purchase_order') load();
  }, [liveEvent, load]);
  useEffect(() => {
    if (hasPermission('customers', 'view')) {
      api.get('/customers?per_page=100').then((r) => setCustomers(r.data.items || [])).catch(() => {});
    }
  }, [hasPermission]);

  const handleCreatePo = async (e) => {
    e.preventDefault();
    try {
      await api.post('/procurement/purchase-orders', form);
      pushToast('Purchase order issued', 'success');
      setShowCreate(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to issue PO', 'error');
    }
  };

  const poCols = [
    { key: 'po_number', label: 'PO #', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.po_number}</span> },
    { key: 'customer_name', label: 'Customer' },
    { key: 'supplier_name', label: 'Supplier' },
    { key: 'part_description', label: 'Description' },
    { key: 'quantity', label: 'Qty' },
    { key: 'total_amount', label: 'Total', render: (r) => `$${Number(r.total_amount || 0).toLocaleString()}` },
    { key: 'expected_delivery', label: 'ETA' },
    { key: 'incoming_inspection_status', label: 'Incoming Insp.', render: (r) => <StatusBadge status={r.incoming_inspection_status} /> },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  const supCols = [
    { key: 'supplier_code', label: 'Code', render: (r) => <span className="font-mono text-xs font-semibold">{r.supplier_code}</span> },
    { key: 'name', label: 'Supplier Name', render: (r) => <span className="font-medium">{r.name}</span> },
    { key: 'category', label: 'Category' },
    { key: 'country', label: 'Country' },
    { key: 'overall_score', label: 'Scorecard', render: (r) => <span className="font-bold text-emerald-600">{r.overall_score}%</span> },
    { key: 'lead_time_days', label: 'Lead Time', render: (r) => `${r.lead_time_days}d` },
    { key: 'certifications', label: 'Certifications' },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Procurement & Supplier Scorecards"
        subtitle="Purchase orders, incoming material inspection, delivery schedules, forecasts & supplier performance."
        actions={
          hasPermission('procurement', 'create') && (
            <button onClick={() => setShowCreate(true)} className="btn-primary"><Plus className="w-4 h-4" /> Issue Purchase Order</button>
          )
        }
      />

      <div className="flex gap-1 border-b border-slate-200 dark:border-slate-800">
        <button onClick={() => setTab('pos')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'pos' ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>Purchase Orders</button>
        <button onClick={() => setTab('suppliers')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'suppliers' ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>Suppliers & Scorecards</button>
      </div>

      {tab === 'pos' ? <DataTable columns={poCols} data={pos} loading={loading} /> : <DataTable columns={supCols} data={suppliers} loading={loading} />}

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Issue Purchase Order">
        <form onSubmit={handleCreatePo} className="space-y-3">
          {customers.length > 0 && (
            <div><label className="label">Customer</label><select required className="input-field" value={form.customer_id} onChange={(e) => setForm({ ...form, customer_id: e.target.value })}><option value="">Select…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          )}
          <div><label className="label">Supplier</label><select required className="input-field" value={form.supplier_id} onChange={(e) => setForm({ ...form, supplier_id: e.target.value })}><option value="">Select…</option>{suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></div>
          <div><label className="label">Material Description</label><input required className="input-field" value={form.part_description} onChange={(e) => setForm({ ...form, part_description: e.target.value })} /></div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label">Qty</label><input type="number" min="1" className="input-field" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: Number(e.target.value) })} /></div>
            <div><label className="label">Unit Price ($)</label><input type="number" step="0.01" className="input-field" value={form.unit_price} onChange={(e) => setForm({ ...form, unit_price: Number(e.target.value) })} /></div>
            <div><label className="label">ETA Date</label><input type="date" className="input-field" value={form.expected_delivery} onChange={(e) => setForm({ ...form, expected_delivery: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Issue PO</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
