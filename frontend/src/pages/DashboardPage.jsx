import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Users, FolderKanban, Cpu, Rocket, Factory, ShieldCheck,
  ShoppingCart, Truck, Wrench, CheckCircle2, SlidersHorizontal, ArrowRight
} from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
  PieChart, Pie, Cell, LineChart, Line, Legend
} from 'recharts';
import api from '../api/client';
import { useAuth } from '../context/AuthContext';
import { PageHeader, StatCard, StatusBadge, ProgressBar, Modal } from '../components/UI';

const PIE_COLORS = ['#0284c7', '#10b981', '#f59e0b', '#ef4444', '#6366f1'];

const DEFAULT_WIDGETS = {
  kpis: true,
  charts: true,
  approvals: true,
  departments: true,
  projects: true,
  activity: true,
};

export default function DashboardPage() {
  const { user, liveEvent, pushToast } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showCustomize, setShowCustomize] = useState(false);
  const [widgets, setWidgets] = useState(() => ({
    ...DEFAULT_WIDGETS,
    ...(user?.dashboard_preferences?.widgets || {}),
  }));

  const load = useCallback(async () => {
    try {
      const res = await api.get('/dashboard/summary');
      setData(res.data);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load dashboard', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);

  // Real-time refresh when authorized entity events arrive
  useEffect(() => {
    if (liveEvent?.type === 'entity_updated' || liveEvent?.type === 'notification_created') {
      load();
    }
  }, [liveEvent, load]);

  const saveWidgets = async () => {
    try {
      await api.put('/auth/preferences', { widgets });
      pushToast('Dashboard layout saved', 'success');
      setShowCustomize(false);
    } catch {
      pushToast('Failed to save layout', 'error');
    }
  };

  if (loading || !data) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-8 w-64 bg-slate-200 dark:bg-slate-800 rounded" />
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          {Array.from({ length: 10 }).map((_, i) => (
            <div key={i} className="h-24 bg-slate-200 dark:bg-slate-800 rounded-xl" />
          ))}
        </div>
      </div>
    );
  }

  const k = data.kpis;

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Welcome back, ${user?.full_name?.split(' ')[0]}`}
        subtitle={
          user?.portal_type === 'customer'
            ? `Customer Portal — Strictly scoped to ${user.primary_customer_name}`
            : user?.portal_type === 'admin'
            ? 'Enterprise Administrator — Full multi-tenant visibility'
            : `Internal Operations — ${user?.department} (assigned customer accounts)`
        }
        actions={
          <button onClick={() => setShowCustomize(true)} className="btn-secondary text-xs">
            <SlidersHorizontal className="w-3.5 h-3.5" /> Customize Dashboard
          </button>
        }
      />

      {/* 10 Enterprise KPI Cards */}
      {widgets.kpis && (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
          <StatCard label="Authorized Customers" value={k.total_customers} icon={Users} accent="navy" />
          <StatCard label="Active Projects" value={k.active_projects} icon={FolderKanban} accent="sky" />
          <StatCard label="Products in Dev / NPI" value={k.products_under_dev} icon={Cpu} accent="indigo" />
          <StatCard label="Active NPI Programs" value={k.active_npi} icon={Rocket} accent="indigo" />
          <StatCard label="Production Orders" value={k.production_orders} sub={`${k.production_completion_pct}% complete`} icon={Factory} accent="emerald" />
          <StatCard label="Production Completion" value={`${k.production_completion_pct}%`} sub={`Avg Yield ${k.avg_yield_pct}%`} icon={CheckCircle2} accent="emerald" />
          <StatCard label="Pending Inspections" value={k.pending_inspections} sub={`${k.open_ncrs} open NCRs`} icon={ShieldCheck} accent="amber" />
          <StatCard label="Open Purchase Orders" value={k.open_pos} icon={ShoppingCart} accent="sky" />
          <StatCard label="Delayed Shipments" value={k.delayed_shipments} icon={Truck} accent={k.delayed_shipments > 0 ? 'rose' : 'emerald'} />
          <StatCard label="Open Service Tickets" value={k.open_service_tickets} sub={`${k.expiring_compliance} certs expiring`} icon={Wrench} accent={k.open_service_tickets > 0 ? 'amber' : 'emerald'} />
        </div>
      )}

      {/* Charts */}
      {widgets.charts && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="card p-4 lg:col-span-2">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">Production Output vs Plan</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.charts.production_vs_plan}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="planned" name="Planned Qty" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="completed" name="Completed Qty" fill="#0284c7" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card p-4">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">Projects by Lifecycle Phase</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.charts.projects_by_phase}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={3}
                  >
                    {data.charts.projects_by_phase.map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Middle Row: SPC Quality + Department Summary + Pending Approvals */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {widgets.charts && (
          <div className="card p-4">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">Quality SPC Trend (Cpk)</h3>
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.charts.quality_spc}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis domain={[0, 2.5]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="cpk" name="Cpk" stroke="#0284c7" strokeWidth={2} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {widgets.departments && (
          <div className="card p-4">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">Department-Wise Summary</h3>
            <div className="space-y-2.5">
              {data.department_summary.map((d) => (
                <div key={d.department} className="flex items-center justify-between text-xs py-1.5 border-b border-slate-100 dark:border-slate-800 last:border-0">
                  <div>
                    <p className="font-medium text-slate-800 dark:text-slate-200">{d.department}</p>
                    <p className="text-[11px] text-slate-500">{d.metric}</p>
                  </div>
                  <span className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 font-semibold text-slate-900 dark:text-white tabular-nums">
                    {d.open} / {d.total}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {widgets.approvals && (
          <div className="card p-4">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">Pending Approvals</h3>
            {data.pending_approvals.length === 0 ? (
              <p className="text-xs text-slate-500 py-8 text-center">All approvals are up to date.</p>
            ) : (
              <div className="space-y-2">
                {data.pending_approvals.map((a) => (
                  <button
                    key={`${a.type}-${a.id}`}
                    onClick={() => navigate(a.link)}
                    className="w-full text-left p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 hover:border-sky-400 transition-colors flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-navy-100 text-navy-800 dark:bg-navy-800 dark:text-sky-300">{a.type}</span>
                        <span className="text-xs font-semibold truncate">{a.code}</span>
                      </div>
                      <p className="text-[11px] text-slate-500 truncate mt-0.5">{a.title}</p>
                    </div>
                    <StatusBadge status={a.priority} />
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Bottom Row: Projects Overview + Live Activity Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {widgets.projects && (
          <div className="card p-4">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Active Project Overview</h3>
              <button onClick={() => navigate('/projects')} className="text-xs text-sky-600 hover:underline inline-flex items-center gap-1">
                View all <ArrowRight className="w-3 h-3" />
              </button>
            </div>
            <div className="space-y-3">
              {data.projects_overview.map((p) => (
                <div
                  key={p.id}
                  onClick={() => navigate(`/projects/${p.id}`)}
                  className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/40 cursor-pointer"
                >
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-slate-900 dark:text-white truncate">
                        {p.project_code} — {p.name}
                      </p>
                      <p className="text-[11px] text-slate-500">{p.customer_name} · Phase: {p.phase}</p>
                    </div>
                    <StatusBadge status={p.status} />
                  </div>
                  <ProgressBar value={p.progress_pct} color={p.status === 'Delayed' ? 'bg-rose-500' : p.status === 'At Risk' ? 'bg-amber-500' : 'bg-sky-600'} />
                </div>
              ))}
            </div>
          </div>
        )}

        {widgets.activity && (
          <div className="card p-4">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">Recent Activity Feed</h3>
            <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
              {data.recent_activities.map((act) => (
                <div key={act.id} className="flex items-start gap-2.5 text-xs pb-2.5 border-b border-slate-100 dark:border-slate-800 last:border-0">
                  <span className="mt-0.5 px-1.5 py-0.5 text-[10px] font-semibold rounded bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 shrink-0">
                    {act.action}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-slate-800 dark:text-slate-200">{act.summary}</p>
                    <p className="text-[10px] text-slate-400 mt-0.5">
                      {act.user_name} · {act.created_at ? new Date(act.created_at).toLocaleString() : ''}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Dashboard Customization Modal */}
      <Modal open={showCustomize} onClose={() => setShowCustomize(false)} title="Customize Dashboard Widgets" maxWidth="max-w-sm">
        <div className="space-y-2.5">
          {Object.keys(DEFAULT_WIDGETS).map((key) => (
            <label key={key} className="flex items-center justify-between p-2 rounded-lg border border-slate-200 dark:border-slate-800 cursor-pointer">
              <span className="text-sm capitalize">{key.replace('_', ' ')}</span>
              <input
                type="checkbox"
                checked={!!widgets[key]}
                onChange={(e) => setWidgets((w) => ({ ...w, [key]: e.target.checked }))}
                className="rounded text-sky-600"
              />
            </label>
          ))}
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <button className="btn-secondary" onClick={() => setShowCustomize(false)}>Cancel</button>
          <button className="btn-primary" onClick={saveWidgets}>Save Layout</button>
        </div>
      </Modal>
    </div>
  );
}
