import React, { useEffect, useState, useCallback } from 'react';
import { Plus, CheckCircle2, AlertTriangle, Package } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, ProgressBar, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function ProductionPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const navigate = useNavigate();
  const [orders, setOrders] = useState([]);
  const [workCenters, setWorkCenters] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ customer_id: '', site: 'Plant Austin-1', line_name: 'SMT-Line 1', shift: 'Shift A', planned_qty: 100 });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [oRes, wRes] = await Promise.all([api.get('/production/orders'), api.get('/production/work-centers')]);
      setOrders(oRes.data.items || []);
      setWorkCenters(wRes.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load production orders', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'production_order') load();
  }, [liveEvent, load]);
  useEffect(() => {
    if (hasPermission('customers', 'view')) {
      api.get('/customers?per_page=100').then((r) => setCustomers(r.data.items || [])).catch(() => {});
    }
  }, [hasPermission]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/production/orders', form);
      pushToast('Work order scheduled', 'success');
      setShowCreate(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Create failed', 'error');
    }
  };

  const exportSelected = async () => {
    try {
      await api.post('/exports', {
        package_type: 'production',
        title: `Production Package (${selectedIds.length} Orders)`,
        selected_items: { production_order_ids: selectedIds },
      });
      pushToast('Production ZIP queued', 'success');
      navigate('/exports');
    } catch (err) {
      pushToast(err.response?.data?.error || 'Export failed', 'error');
    }
  };

  const columns = [
    { key: 'order_number', label: 'Work Order', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.order_number}</span> },
    { key: 'customer_name', label: 'Customer' },
    { key: 'product_name', label: 'Product' },
    { key: 'site', label: 'Site / Line', render: (r) => <span>{r.site} · <span className="text-slate-500">{r.line_name}</span></span> },
    { key: 'material_ready', label: 'Materials', render: (r) => r.material_ready ? <span className="inline-flex items-center gap-1 text-xs text-emerald-600"><CheckCircle2 className="w-3.5 h-3.5" /> Ready</span> : <span className="inline-flex items-center gap-1 text-xs text-rose-600"><AlertTriangle className="w-3.5 h-3.5" /> Shortage</span> },
    { key: 'completion_pct', label: 'Output vs Plan', render: (r) => <div className="w-36"><div className="text-[10px] text-slate-500 mb-0.5">{r.completed_qty} / {r.planned_qty} (WIP {r.wip_qty})</div><ProgressBar value={r.completion_pct} /></div> },
    { key: 'yield_pct', label: 'Yield', render: (r) => <span className={`font-semibold text-xs ${r.yield_pct >= 96 ? 'text-emerald-600' : 'text-amber-600'}`}>{r.yield_pct}%</span> },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Production Planning & Multi-Site Visibility"
        subtitle="Work orders, site/line capacity, material readiness, WIP, output vs plan & changeovers."
        actions={
          <>
            {selectedIds.length > 0 && hasPermission('exports', 'export') && (
              <button onClick={exportSelected} className="btn-secondary text-xs"><Package className="w-3.5 h-3.5" /> Export ZIP ({selectedIds.length})</button>
            )}
            {hasPermission('production', 'create') && (
              <button onClick={() => setShowCreate(true)} className="btn-primary"><Plus className="w-4 h-4" /> Schedule Work Order</button>
            )}
          </>
        }
      />

      {/* Site & Line Capacity Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {workCenters.map((wc) => (
          <div key={wc.id} className="card p-4">
            <div className="flex items-center justify-between mb-2">
              <div>
                <p className="text-xs font-mono text-sky-700 dark:text-sky-400">{wc.code}</p>
                <p className="text-sm font-semibold">{wc.site} — {wc.line_name}</p>
              </div>
              <StatusBadge status={wc.status} />
            </div>
            <p className="text-xs text-slate-500 mb-2">{wc.capability} · {wc.capacity_per_shift} pcs/shift</p>
            <ProgressBar value={wc.utilization_pct} color={wc.utilization_pct > 90 ? 'bg-amber-500' : 'bg-emerald-600'} />
          </div>
        ))}
      </div>

      <DataTable
        columns={columns}
        data={orders}
        loading={loading}
        selectable={hasPermission('exports', 'export')}
        selectedIds={selectedIds}
        onSelectionChange={setSelectedIds}
      />

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Schedule Production Order">
        <form onSubmit={handleCreate} className="space-y-3">
          {customers.length > 0 && (
            <div><label className="label">Customer</label><select required className="input-field" value={form.customer_id} onChange={(e) => setForm({ ...form, customer_id: e.target.value })}><option value="">Select…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Site</label><select className="input-field" value={form.site} onChange={(e) => setForm({ ...form, site: e.target.value })}><option>Plant Austin-1</option><option>Plant Detroit-2</option><option>Plant Boston-1</option></select></div>
            <div><label className="label">Line</label><input className="input-field" value={form.line_name} onChange={(e) => setForm({ ...form, line_name: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Shift</label><select className="input-field" value={form.shift} onChange={(e) => setForm({ ...form, shift: e.target.value })}><option>Shift A</option><option>Shift B</option><option>Shift C</option></select></div>
            <div><label className="label">Planned Qty</label><input type="number" min="1" required className="input-field" value={form.planned_qty} onChange={(e) => setForm({ ...form, planned_qty: Number(e.target.value) })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Schedule</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
