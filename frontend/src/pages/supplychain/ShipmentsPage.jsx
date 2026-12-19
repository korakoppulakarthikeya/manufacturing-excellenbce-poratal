import React, { useEffect, useState, useCallback } from 'react';
import { Plus, Truck, AlertTriangle, CheckCircle2, Clock } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, StatCard, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function ShipmentsPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const [shipments, setShipments] = useState([]);
  const [overview, setOverview] = useState({});
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ customer_id: '', carrier: 'DHL Aerospace', destination: '', quantity: 50, eta_date: '' });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [sRes, oRes] = await Promise.all([api.get('/shipments'), api.get('/logistics/overview')]);
      setShipments(sRes.data.items || []);
      setOverview(oRes.data || {});
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load shipments', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'shipment') load();
  }, [liveEvent, load]);
  useEffect(() => {
    if (hasPermission('customers', 'view')) {
      api.get('/customers?per_page=100').then((r) => setCustomers(r.data.items || [])).catch(() => {});
    }
  }, [hasPermission]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/shipments', form);
      pushToast('Shipment created', 'success');
      setShowCreate(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Create failed', 'error');
    }
  };

  const columns = [
    { key: 'shipment_number', label: 'Shipment #', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.shipment_number}</span> },
    { key: 'customer_name', label: 'Customer' },
    { key: 'order_number', label: 'Work Order' },
    { key: 'carrier', label: 'Carrier' },
    { key: 'tracking_number', label: 'Tracking #' },
    { key: 'destination', label: 'Destination' },
    { key: 'quantity', label: 'Qty' },
    { key: 'eta_date', label: 'ETA' },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Logistics & Shipment Tracking"
        subtitle="Real-time shipment visibility, carrier tracking, ETA updates, and delay alerts."
        actions={
          hasPermission('shipments', 'create') && (
            <button onClick={() => setShowCreate(true)} className="btn-primary"><Plus className="w-4 h-4" /> Create Shipment</button>
          )
        }
      />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatCard label="Total Shipments" value={overview.total_shipments ?? 0} icon={Truck} accent="navy" />
        <StatCard label="In Transit" value={overview.in_transit ?? 0} icon={Clock} accent="sky" />
        <StatCard label="Delayed" value={overview.delayed ?? 0} icon={AlertTriangle} accent={overview.delayed > 0 ? 'rose' : 'emerald'} />
        <StatCard label="Delivered" value={overview.delivered ?? 0} icon={CheckCircle2} accent="emerald" />
      </div>

      <DataTable columns={columns} data={shipments} loading={loading} />

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create Shipment">
        <form onSubmit={handleCreate} className="space-y-3">
          {customers.length > 0 && (
            <div><label className="label">Customer</label><select required className="input-field" value={form.customer_id} onChange={(e) => setForm({ ...form, customer_id: e.target.value })}><option value="">Select…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Carrier</label><input className="input-field" value={form.carrier} onChange={(e) => setForm({ ...form, carrier: e.target.value })} /></div>
            <div><label className="label">Quantity</label><input type="number" min="1" className="input-field" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: Number(e.target.value) })} /></div>
          </div>
          <div><label className="label">Destination</label><input required className="input-field" value={form.destination} onChange={(e) => setForm({ ...form, destination: e.target.value })} /></div>
          <div><label className="label">ETA Date</label><input type="date" className="input-field" value={form.eta_date} onChange={(e) => setForm({ ...form, eta_date: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
