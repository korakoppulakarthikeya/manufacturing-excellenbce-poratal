import React, { useEffect, useState } from 'react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import api from '../../api/client';
import { PageHeader, StatCard } from '../../components/UI';
import { Truck, CheckCircle2, AlertTriangle, RefreshCw } from 'lucide-react';

export default function ReportsPage() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.get('/reports/analytics').then((r) => setData(r.data)).catch(() => {});
  }, []);

  if (!data) return <div className="card p-8 text-center text-sm text-slate-500">Loading analytics…</div>;

  return (
    <div className="space-y-4">
      <PageHeader title="Reports & Lifecycle Analytics" subtitle="Cross-department quality Pareto, failure trends, on-time delivery & procurement spend." />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatCard label="On-Time Delivery" value={`${data.on_time_delivery_pct}%`} icon={Truck} accent="emerald" />
        <StatCard label="Total Units Planned" value={data.production_summary.total_planned} icon={CheckCircle2} accent="navy" />
        <StatCard label="Total Completed" value={data.production_summary.total_completed} icon={CheckCircle2} accent="sky" />
        <StatCard label="Total Rework / Scrap" value={`${data.production_summary.total_rework} / ${data.production_summary.total_scrap}`} icon={AlertTriangle} accent="amber" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="card p-4">
          <h3 className="text-sm font-semibold mb-3">NCR Defect Pareto</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.defect_pareto}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-4">
          <h3 className="text-sm font-semibold mb-3">After-Sales Failure Trends</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.failure_trends}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="reason" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-4">
          <h3 className="text-sm font-semibold mb-3">PO Spend by Status ($)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.po_spend_by_status}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="amount" fill="#0284c7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
