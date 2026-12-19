import React, { useEffect, useState, useCallback } from 'react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function InventoryPage() {
  const { pushToast, liveEvent } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [alertFilter, setAlertFilter] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/inventory', { params: alertFilter ? { obsolescence_alert: alertFilter } : {} });
      setItems(res.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load inventory', 'error');
    } finally {
      setLoading(false);
    }
  }, [alertFilter, pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'inventory') load();
  }, [liveEvent, load]);

  const columns = [
    { key: 'part_number', label: 'Part #', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.part_number}</span> },
    { key: 'description', label: 'Description' },
    { key: 'customer_name', label: 'Account' },
    { key: 'site', label: 'Site / Bin', render: (r) => `${r.site} · ${r.location}` },
    { key: 'available_qty', label: 'Available / On-Hand', render: (r) => <span><strong>{r.available_qty}</strong> / {r.on_hand_qty}</span> },
    { key: 'min_max', label: 'Min / Max', sortable: false, render: (r) => `${r.min_threshold} / ${r.max_threshold}` },
    { key: 'stock_status', label: 'Stock Health', render: (r) => <StatusBadge status={r.stock_status} /> },
    { key: 'obsolescence_alert', label: 'Obsolescence', render: (r) => r.obsolescence_alert === 'None' ? <span className="text-xs text-slate-400">Active</span> : <StatusBadge status={r.obsolescence_alert} /> },
    { key: 'alternate_part', label: 'Alternate Part' },
    { key: 'forecast_90d', label: '90d Forecast' },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Inventory & Material Availability"
        subtitle="Multi-site inventory thresholds, obsolescence alerts (NRND/EOL), alternate sourcing & 90-day demand forecast."
      />
      <DataTable
        columns={columns}
        data={items}
        loading={loading}
        filterSlot={
          <select value={alertFilter} onChange={(e) => setAlertFilter(e.target.value)} className="input-field w-auto py-1.5 text-xs">
            <option value="">All Lifecycle States</option>
            <option value="None">Active Only</option>
            <option value="NRND">NRND Alerts</option>
            <option value="EOL">EOL Alerts</option>
          </select>
        }
      />
    </div>
  );
}
