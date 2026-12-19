import React, { useEffect, useState, useCallback } from 'react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function AuditLogsPage() {
  const { pushToast } = useAuth();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [actionFilter, setActionFilter] = useState('');
  const [selected, setSelected] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/audit', { params: actionFilter ? { action: actionFilter, per_page: 100 } : { per_page: 100 } });
      setLogs(res.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load audit logs', 'error');
    } finally {
      setLoading(false);
    }
  }, [actionFilter, pushToast]);

  useEffect(() => { load(); }, [load]);

  const columns = [
    { key: 'created_at', label: 'Timestamp', render: (r) => <span className="text-xs font-mono">{r.created_at ? new Date(r.created_at).toLocaleString() : ''}</span> },
    { key: 'action', label: 'Action', render: (r) => <span className="px-2 py-0.5 text-[10px] font-bold rounded bg-navy-100 text-navy-800 dark:bg-navy-800 dark:text-sky-300">{r.action}</span> },
    { key: 'entity_type', label: 'Entity' },
    { key: 'user_name', label: 'User' },
    { key: 'customer_name', label: 'Customer', render: (r) => r.customer_name || 'Global' },
    { key: 'summary', label: 'Summary', render: (r) => <span className="truncate max-w-xs inline-block">{r.summary}</span> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader title="Audit Logs & Compliance Trail" subtitle="Immutable history of logins, approvals, edits, downloads, exports & RBAC changes." />
      <DataTable
        columns={columns}
        data={logs}
        loading={loading}
        onRowClick={setSelected}
        filterSlot={
          <select value={actionFilter} onChange={(e) => setActionFilter(e.target.value)} className="input-field w-auto py-1.5 text-xs">
            <option value="">All Actions</option>
            {['CREATE', 'UPDATE', 'APPROVE', 'REJECT', 'DOWNLOAD', 'EXPORT', 'PERMISSION_CHANGE', 'LOGIN'].map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
        }
      />
      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected ? `Audit Entry #${selected.id}` : ''} maxWidth="max-w-2xl">
        {selected && (
          <div className="space-y-3 text-xs">
            <p><strong>Summary:</strong> {selected.summary}</p>
            <p><strong>Actor:</strong> {selected.user_name} ({selected.user_portal}) · <strong>IP:</strong> {selected.ip_address || '—'}</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800 overflow-x-auto">
                <p className="font-semibold mb-1">Previous Values</p>
                <pre className="text-[11px]">{JSON.stringify(selected.previous_values || {}, null, 2)}</pre>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800 overflow-x-auto">
                <p className="font-semibold mb-1">New Values</p>
                <pre className="text-[11px]">{JSON.stringify(selected.new_values || {}, null, 2)}</pre>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
