import React, { useEffect, useState, useCallback } from 'react';
import { Package, Download, RefreshCw } from 'lucide-react';
import api, { downloadAuthorizedFile } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, ProgressBar } from '../../components/UI';

const PACKAGES = [
  { type: 'customer_project', title: 'Customer Project Package', desc: 'Projects, specifications, BOM, milestones, compliance docs & customer-visible attachments.' },
  { type: 'quality', title: 'Quality & CAPA Package', desc: 'Inspection reports, NCRs, CAPA, 5-Why, Fishbone, 8D reports & compliance records.' },
  { type: 'production', title: 'Production Package', desc: 'Work orders, output metrics, inspections & authorized attachments.' },
  { type: 'after_sales', title: 'After-Sales & RMA Package', desc: 'RMA tickets, repair logs, warranty records & authorized documents.' },
];

export default function ExportsPage() {
  const { pushToast, liveEvent } = useAuth();
  const [jobs, setJobs] = useState([]);
  const [creating, setCreating] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await api.get('/exports');
      setJobs(res.data.items || []);
    } catch {}
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.type === 'export_ready') load();
  }, [liveEvent, load]);

  const requestExport = async (type, title) => {
    setCreating(type);
    try {
      await api.post('/exports', { package_type: type, title });
      pushToast(`Building ${title} in background…`, 'success');
      setTimeout(load, 600);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Export failed', 'error');
    } finally {
      setCreating(null);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Bulk Document Packages (ZIP Export)"
        subtitle="Generate organized, permission-filtered ZIP archives. Internal-only documents are automatically excluded for customer users."
        actions={<button onClick={load} className="btn-secondary text-xs"><RefreshCw className="w-3.5 h-3.5" /> Refresh Status</button>}
      />

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
        {PACKAGES.map((p) => (
          <div key={p.type} className="card p-4 flex flex-col justify-between gap-3">
            <div>
              <div className="w-9 h-9 rounded-lg bg-sky-50 text-sky-700 dark:bg-sky-950/60 dark:text-sky-300 flex items-center justify-center mb-2.5">
                <Package className="w-5 h-5" />
              </div>
              <h3 className="text-sm font-semibold">{p.title}</h3>
              <p className="text-xs text-slate-500 mt-1 leading-relaxed">{p.desc}</p>
            </div>
            <button
              disabled={creating === p.type}
              onClick={() => requestExport(p.type, p.title)}
              className="btn-primary text-xs w-full"
            >
              {creating === p.type ? 'Queueing…' : 'Generate ZIP Package'}
            </button>
          </div>
        ))}
      </div>

      <div className="card overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold">Export History</h3>
        </div>
        {jobs.length === 0 ? (
          <p className="p-8 text-center text-xs text-slate-500">No export packages generated yet.</p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {jobs.map((j) => (
              <div key={j.id} className="p-4 flex flex-wrap items-center justify-between gap-4">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{j.job_code}</span>
                    <span className="text-sm font-medium">{j.title}</span>
                    <StatusBadge status={j.status} />
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {j.customer_name} · {j.included_count} files included
                    {j.excluded_restricted_count > 0 && (
                      <span className="text-amber-600 font-medium"> · {j.excluded_restricted_count} restricted excluded</span>
                    )}
                    {j.file_size > 0 && ` · ${Math.max(1, Math.round(j.file_size / 1024))} KB`}
                  </p>
                  {j.status !== 'Ready' && j.status !== 'Failed' && (
                    <div className="w-48 mt-2"><ProgressBar value={j.progress_pct} /></div>
                  )}
                </div>
                {j.status === 'Ready' && (
                  <button
                    onClick={() => downloadAuthorizedFile(`/exports/${j.id}/download`, `${j.job_code}.zip`)}
                    className="btn-primary text-xs"
                  >
                    <Download className="w-3.5 h-3.5" /> Download ZIP
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
