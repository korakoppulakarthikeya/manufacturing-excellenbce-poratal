import React, { useEffect, useState, useCallback } from 'react';
import { CheckSquare, Square } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, ProgressBar } from '../../components/UI';

export default function NpiPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/npi');
      setItems(res.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load NPI projects', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'npi') load();
  }, [liveEvent, load]);

  const toggleChecklist = async (npi, idx) => {
    if (!hasPermission('npi', 'edit')) return;
    const next = (npi.qualification_checklist || []).map((c, i) => (i === idx ? { ...c, done: !c.done } : c));
    const pct = next.length ? Math.round((next.filter((c) => c.done).length / next.length) * 100) : npi.readiness_pct;
    try {
      await api.put(`/npi/${npi.id}`, { qualification_checklist: next, readiness_pct: pct });
      pushToast(`Updated ${npi.npi_code} readiness to ${pct}%`, 'success');
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Update denied', 'error');
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="New Product Introduction (NPI) Stage-Gate"
        subtitle="Track stage-gate progression, FAI / PPAP readiness, and qualification checklists."
      />
      {loading ? (
        <div className="card p-8 text-center text-sm text-slate-500">Loading NPI programs…</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {items.map((npi) => (
            <div key={npi.id} className="card p-5 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{npi.npi_code}</span>
                  <h3 className="text-base font-semibold text-slate-900 dark:text-white mt-0.5">{npi.name}</h3>
                  <p className="text-xs text-slate-500">{npi.customer_name} · Owner: {npi.owner_name} · Launch: {npi.target_launch_date || 'TBD'}</p>
                </div>
                <StatusBadge status={npi.status} />
              </div>

              <div className="grid grid-cols-3 gap-2 text-xs bg-slate-50 dark:bg-slate-800/60 p-3 rounded-lg">
                <div><p className="text-slate-500">Stage Gate</p><p className="font-semibold mt-0.5">{npi.current_gate}</p></div>
                <div><p className="text-slate-500">FAI Status</p><StatusBadge status={npi.fai_status} className="mt-0.5" /></div>
                <div><p className="text-slate-500">PPAP ({npi.ppap_level})</p><StatusBadge status={npi.ppap_status} className="mt-0.5" /></div>
              </div>

              <div>
                <p className="text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Launch Readiness</p>
                <ProgressBar value={npi.readiness_pct} color="bg-indigo-600" />
              </div>

              <div className="space-y-1.5">
                <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">Qualification Checklist</p>
                {(npi.qualification_checklist || []).map((c, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => toggleChecklist(npi, idx)}
                    className="w-full flex items-center gap-2 p-2 rounded-lg border border-slate-200 dark:border-slate-800 text-xs text-left hover:bg-slate-50 dark:hover:bg-slate-800/60"
                  >
                    {c.done ? <CheckSquare className="w-4 h-4 text-emerald-600 shrink-0" /> : <Square className="w-4 h-4 text-slate-400 shrink-0" />}
                    <span className={c.done ? 'line-through text-slate-400' : 'text-slate-800 dark:text-slate-200'}>{c.item}</span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
