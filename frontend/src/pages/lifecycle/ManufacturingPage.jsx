import React, { useEffect, useState, useCallback } from 'react';
import { Plus } from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function ManufacturingPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const [updates, setUpdates] = useState([]);
  const [orders, setOrders] = useState([]);
  const [pareto, setPareto] = useState({ defect_pareto: [], downtime_by_reason: [] });
  const [loading, setLoading] = useState(true);
  const [showLog, setShowLog] = useState(false);
  const [form, setForm] = useState({
    production_order_id: '', shift: 'Shift A', produced_qty: 20, rework_qty: 0,
    downtime_minutes: 0, downtime_reason: '', inspection_stage: 'AOI', inspection_result: 'Pass', defect_category: '', notes: '',
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [uRes, pRes, oRes] = await Promise.all([
        api.get('/manufacturing/updates'),
        api.get('/manufacturing/pareto'),
        api.get('/production/orders?per_page=50'),
      ]);
      setUpdates(uRes.data.items || []);
      setPareto(pRes.data || { defect_pareto: [], downtime_by_reason: [] });
      setOrders(oRes.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load manufacturing data', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'production_order') load();
  }, [liveEvent, load]);

  const handleLog = async (e) => {
    e.preventDefault();
    try {
      await api.post('/manufacturing/updates', form);
      pushToast('Production execution log saved & order updated in real time', 'success');
      setShowLog(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to record update', 'error');
    }
  };

  const columns = [
    { key: 'order_number', label: 'Work Order', render: (r) => <span className="font-mono text-xs font-semibold">{r.order_number}</span> },
    { key: 'shift', label: 'Shift' },
    { key: 'produced_qty', label: 'Produced', render: (r) => <span className="font-semibold text-emerald-600">+{r.produced_qty}</span> },
    { key: 'rework_qty', label: 'Rework' },
    { key: 'inspection_stage', label: 'Inspection' },
    { key: 'inspection_result', label: 'Result', render: (r) => <StatusBadge status={r.inspection_result} /> },
    { key: 'downtime_minutes', label: 'Downtime', render: (r) => r.downtime_minutes ? `${r.downtime_minutes}m (${r.downtime_reason || '—'})` : '0m' },
    { key: 'defect_category', label: 'Defect Category' },
    { key: 'recorded_by_name', label: 'Operator' },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Manufacturing Operations"
        subtitle="Real-time shift output, AOI / X-Ray / Visual inspection logs, downtime tracking & defect Pareto."
        actions={
          hasPermission('manufacturing', 'create') && (
            <button onClick={() => setShowLog(true)} className="btn-primary"><Plus className="w-4 h-4" /> Log Shift Execution</button>
          )
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-4">
          <h3 className="text-sm font-semibold mb-3">Defect Pareto Analysis</h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={pareto.defect_pareto}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card p-4">
          <h3 className="text-sm font-semibold mb-3">Downtime by Reason (Minutes)</h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={pareto.downtime_by_reason}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="reason" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="minutes" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <DataTable columns={columns} data={updates} loading={loading} />

      <Modal open={showLog} onClose={() => setShowLog(false)} title="Record Shift Production Execution">
        <form onSubmit={handleLog} className="space-y-3">
          <div>
            <label className="label">Work Order</label>
            <select required className="input-field" value={form.production_order_id} onChange={(e) => setForm({ ...form, production_order_id: e.target.value })}>
              <option value="">Select work order…</option>
              {orders.map((o) => <option key={o.id} value={o.id}>{o.order_number} — {o.customer_name} ({o.completed_qty}/{o.planned_qty})</option>)}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label">Produced Qty</label><input type="number" min="0" className="input-field" value={form.produced_qty} onChange={(e) => setForm({ ...form, produced_qty: Number(e.target.value) })} /></div>
            <div><label className="label">Rework Qty</label><input type="number" min="0" className="input-field" value={form.rework_qty} onChange={(e) => setForm({ ...form, rework_qty: Number(e.target.value) })} /></div>
            <div><label className="label">Downtime (min)</label><input type="number" min="0" className="input-field" value={form.downtime_minutes} onChange={(e) => setForm({ ...form, downtime_minutes: Number(e.target.value) })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Inspection Stage</label><select className="input-field" value={form.inspection_stage} onChange={(e) => setForm({ ...form, inspection_stage: e.target.value })}><option>AOI</option><option>X-Ray</option><option>Visual</option><option>ICT</option><option>FCT</option></select></div>
            <div><label className="label">Result</label><select className="input-field" value={form.inspection_result} onChange={(e) => setForm({ ...form, inspection_result: e.target.value })}><option>Pass</option><option>Conditional</option><option>Fail</option></select></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Downtime Reason</label><input className="input-field" value={form.downtime_reason} onChange={(e) => setForm({ ...form, downtime_reason: e.target.value })} /></div>
            <div><label className="label">Defect Category</label><input className="input-field" value={form.defect_category} onChange={(e) => setForm({ ...form, defect_category: e.target.value })} /></div>
          </div>
          <div><label className="label">Notes</label><textarea rows={2} className="input-field" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowLog(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Save Log</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
