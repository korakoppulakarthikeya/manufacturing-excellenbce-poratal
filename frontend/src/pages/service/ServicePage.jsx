import React, { useEffect, useState, useCallback } from 'react';
import { Plus, Package } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, Modal } from '../../components/UI';
import { CommentThread } from '../../components/Collaboration';
import DataTable from '../../components/DataTable';

export default function ServicePage() {
  const { user, hasPermission, pushToast, liveEvent } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useState('tickets');
  const [tickets, setTickets] = useState([]);
  const [parts, setParts] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ customer_id: '', ticket_type: 'RMA', subject: '', serial_number: '', return_reason_code: 'RC-FUNC', priority: 'High', description: '' });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [tRes, pRes] = await Promise.all([api.get('/service/tickets'), api.get('/service/spare-parts')]);
      setTickets(tRes.data.items || []);
      setParts(pRes.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load service data', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'service_ticket') load();
  }, [liveEvent, load]);
  useEffect(() => {
    if (user?.portal_type !== 'customer' && hasPermission('customers', 'view')) {
      api.get('/customers?per_page=100').then((r) => setCustomers(r.data.items || [])).catch(() => {});
    }
  }, [user, hasPermission]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/service/tickets', form);
      pushToast('Service / RMA ticket opened', 'success');
      setShowCreate(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to open ticket', 'error');
    }
  };

  const exportService = async () => {
    try {
      await api.post('/exports', { package_type: 'after_sales', title: 'After-Sales & RMA Package' });
      pushToast('After-sales ZIP queued', 'success');
      navigate('/exports');
    } catch (err) {
      pushToast(err.response?.data?.error || 'Export failed', 'error');
    }
  };

  const ticketCols = [
    { key: 'ticket_number', label: 'Ticket #', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.ticket_number}</span> },
    { key: 'rma_number', label: 'RMA #' },
    { key: 'customer_name', label: 'Customer' },
    { key: 'ticket_type', label: 'Type' },
    { key: 'subject', label: 'Subject', render: (r) => <span className="font-medium">{r.subject}</span> },
    { key: 'warranty_status', label: 'Warranty', render: (r) => <StatusBadge status={r.warranty_status} /> },
    { key: 'priority', label: 'Priority', render: (r) => <StatusBadge status={r.priority} /> },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  const partCols = [
    { key: 'part_number', label: 'Part #', render: (r) => <span className="font-mono text-xs font-semibold">{r.part_number}</span> },
    { key: 'name', label: 'Name' },
    { key: 'compatible_sku', label: 'Compatible SKU' },
    { key: 'cross_reference', label: 'Cross-Ref' },
    { key: 'stock_qty', label: 'Stock', render: (r) => <span className={r.stock_qty <= r.reorder_point ? 'text-rose-600 font-bold' : 'font-semibold'}>{r.stock_qty}</span> },
    { key: 'unit_price', label: 'Price', render: (r) => `$${Number(r.unit_price || 0).toFixed(2)}` },
    { key: 'lifecycle_status', label: 'Lifecycle', render: (r) => <StatusBadge status={r.lifecycle_status} /> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="After-Sales Service, RMAs & Repairs"
        subtitle="RMA self-service requests, warranty checks, diagnostics, repair action logs & spare parts catalog."
        actions={
          <>
            {hasPermission('exports', 'export') && (
              <button onClick={exportService} className="btn-secondary text-xs"><Package className="w-3.5 h-3.5" /> Export Service ZIP</button>
            )}
            {hasPermission('service', 'create') && (
              <button onClick={() => setShowCreate(true)} className="btn-primary"><Plus className="w-4 h-4" /> New RMA / Ticket</button>
            )}
          </>
        }
      />

      <div className="flex gap-1 border-b border-slate-200 dark:border-slate-800">
        <button onClick={() => setTab('tickets')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'tickets' ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>Service Tickets & RMAs</button>
        <button onClick={() => setTab('parts')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'parts' ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>Spare Parts Catalog</button>
      </div>

      {tab === 'tickets' ? <DataTable columns={ticketCols} data={tickets} loading={loading} onRowClick={setSelected} /> : <DataTable columns={partCols} data={parts} loading={loading} />}

      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected ? `${selected.ticket_number} — ${selected.subject}` : ''} maxWidth="max-w-2xl">
        {selected && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <div><p className="text-slate-500">Customer</p><p className="font-medium">{selected.customer_name}</p></div>
              <div><p className="text-slate-500">Serial Number</p><p className="font-mono font-medium">{selected.serial_number || '—'}</p></div>
              <div><p className="text-slate-500">Triage Level</p><p className="font-medium">{selected.triage_level}</p></div>
              <div><p className="text-slate-500">Reason Code</p><p className="font-mono">{selected.return_reason_code}</p></div>
              <div><p className="text-slate-500">Warranty</p><StatusBadge status={selected.warranty_status} /></div>
              <div><p className="text-slate-500">Status</p><StatusBadge status={selected.status} /></div>
            </div>
            {(selected.repairs || []).length > 0 && (
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs space-y-2">
                <p className="font-semibold">Repair Logs</p>
                {selected.repairs.map((rep) => (
                  <div key={rep.id} className="border-t border-slate-200 dark:border-slate-700 pt-2 first:border-0 first:pt-0">
                    <p><strong>Diagnostics:</strong> {rep.diagnostics}</p>
                    <p><strong>Actions:</strong> {rep.repair_actions}</p>
                    <p><strong>Parts:</strong> {rep.spare_parts_used || 'None'} · <strong>Test:</strong> <StatusBadge status={rep.final_test_result} /></p>
                  </div>
                ))}
              </div>
            )}
            <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
              <p className="text-xs font-semibold mb-2">Ticket Collaboration</p>
              <CommentThread entityType="ticket" entityId={selected.id} customerId={selected.customer_id} />
            </div>
          </div>
        )}
      </Modal>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Open RMA / Service Request">
        <form onSubmit={handleCreate} className="space-y-3">
          {user?.portal_type !== 'customer' && customers.length > 0 && (
            <div><label className="label">Customer</label><select required className="input-field" value={form.customer_id} onChange={(e) => setForm({ ...form, customer_id: e.target.value })}><option value="">Select…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Ticket Type</label><select className="input-field" value={form.ticket_type} onChange={(e) => setForm({ ...form, ticket_type: e.target.value })}><option>RMA</option><option>Warranty Claim</option><option>Complaint</option><option>Technical Support</option></select></div>
            <div><label className="label">Priority</label><select className="input-field" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}><option>Critical</option><option>High</option><option>Medium</option><option>Low</option></select></div>
          </div>
          <div><label className="label">Subject</label><input required className="input-field" value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Serial Number</label><input className="input-field" value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} /></div>
            <div><label className="label">Return Reason Code</label><select className="input-field" value={form.return_reason_code} onChange={(e) => setForm({ ...form, return_reason_code: e.target.value })}><option>RC-FUNC</option><option>RC-COMM</option><option>RC-THERM</option><option>RC-MECH</option><option>RC-SW</option></select></div>
          </div>
          <div><label className="label">Description</label><textarea rows={3} className="input-field" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Submit Request</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
