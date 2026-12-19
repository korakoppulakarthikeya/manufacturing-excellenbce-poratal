import React, { useEffect, useState, useCallback } from 'react';
import { Plus } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, VisibilityBadge, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function CompliancePage() {
  const { user, hasPermission, pushToast } = useAuth();
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [stdFilter, setStdFilter] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ standard: 'ISO9001', title: '', version: 'v1.0', issuing_body: 'TÜV SÜD', visibility: 'customer_visible', expiry_date: '' });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/compliance/documents', { params: stdFilter ? { standard: stdFilter } : {} });
      setDocs(res.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load compliance documents', 'error');
    } finally {
      setLoading(false);
    }
  }, [stdFilter, pushToast]);

  useEffect(() => { load(); }, [load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/compliance/documents', form);
      pushToast('Compliance document added', 'success');
      setShowCreate(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Create failed', 'error');
    }
  };

  const columns = [
    { key: 'doc_code', label: 'Doc Code', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.doc_code}</span> },
    { key: 'standard', label: 'Standard', render: (r) => <span className="px-2 py-0.5 text-xs font-semibold rounded bg-navy-50 text-navy-800 dark:bg-navy-900 dark:text-sky-300">{r.standard}</span> },
    { key: 'title', label: 'Title', render: (r) => <span className="font-medium">{r.title}</span> },
    { key: 'customer_name', label: 'Customer Scope' },
    { key: 'version', label: 'Version' },
    { key: 'visibility', label: 'Visibility', render: (r) => <VisibilityBadge visibility={r.visibility} /> },
    { key: 'expiry_date', label: 'Expiry Date' },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Compliance & Certification Library"
        subtitle="ISO 9001, IATF 16949, AS9100, EN9100, IRIS, NADCAP & FDA 21 CFR 820 packs with expiry tracking."
        actions={
          user?.portal_type !== 'customer' && hasPermission('compliance', 'create') && (
            <button onClick={() => setShowCreate(true)} className="btn-primary"><Plus className="w-4 h-4" /> Add Certificate</button>
          )
        }
      />

      <DataTable
        columns={columns}
        data={docs}
        loading={loading}
        filterSlot={
          <select value={stdFilter} onChange={(e) => setStdFilter(e.target.value)} className="input-field w-auto py-1.5 text-xs">
            <option value="">All Standards</option>
            {['ISO9001', 'IATF16949', 'AS9100', 'EN9100', 'IRIS', 'NADCAP', 'FDA21CFR820'].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        }
      />

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Publish Compliance Document">
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Standard</label><select className="input-field" value={form.standard} onChange={(e) => setForm({ ...form, standard: e.target.value })}>{['ISO9001', 'IATF16949', 'AS9100', 'EN9100', 'IRIS', 'NADCAP', 'FDA21CFR820'].map((s) => <option key={s}>{s}</option>)}</select></div>
            <div><label className="label">Version</label><input className="input-field" value={form.version} onChange={(e) => setForm({ ...form, version: e.target.value })} /></div>
          </div>
          <div><label className="label">Title</label><input required className="input-field" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Issuing Body</label><input className="input-field" value={form.issuing_body} onChange={(e) => setForm({ ...form, issuing_body: e.target.value })} /></div>
            <div><label className="label">Expiry Date</label><input type="date" className="input-field" value={form.expiry_date} onChange={(e) => setForm({ ...form, expiry_date: e.target.value })} /></div>
          </div>
          <div><label className="label">Visibility</label><select className="input-field" value={form.visibility} onChange={(e) => setForm({ ...form, visibility: e.target.value })}><option value="customer_visible">Customer Visible</option><option value="internal_only">Internal Only</option></select></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Publish</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
