import React, { useEffect, useState, useCallback } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { Search, Bookmark, Clock } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge } from '../../components/UI';

export default function SearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { pushToast } = useAuth();
  const [q, setQ] = useState(searchParams.get('q') || '');
  const [entityType, setEntityType] = useState('');
  const [results, setResults] = useState([]);
  const [history, setHistory] = useState([]);
  const [saved, setSaved] = useState([]);
  const [recent, setRecent] = useState([]);
  const [loading, setLoading] = useState(false);

  const runSearch = useCallback(async (queryText, eType) => {
    setLoading(true);
    try {
      const res = await api.get('/search', { params: { q: queryText, entity_type: eType } });
      setResults(res.data.results || []);
      setHistory(res.data.history_records || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Search failed', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  const loadSaved = useCallback(async () => {
    try {
      const res = await api.get('/search/saved');
      setSaved(res.data.saved || []);
      setRecent(res.data.recent || []);
    } catch {}
  }, []);

  useEffect(() => {
    const initial = searchParams.get('q') || '';
    setQ(initial);
    runSearch(initial, entityType);
    loadSaved();
  }, [searchParams, entityType, runSearch, loadSaved]);

  const handleSubmit = (e) => {
    e.preventDefault();
    setSearchParams(q ? { q } : {});
    runSearch(q, entityType);
    loadSaved();
  };

  const saveCurrentSearch = async () => {
    const name = window.prompt('Name this saved search:', q || 'My Lifecycle Filter');
    if (!name) return;
    await api.post('/search/saved', { name, query_text: q, filters: { entity_type: entityType } });
    pushToast('Saved search created', 'success');
    loadSaved();
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Global & Historical Search"
        subtitle="Search all authorized projects, ECOs, BOMs, orders, inspections, NCRs, POs, shipments, RMAs & historical change trails."
        actions={<button onClick={saveCurrentSearch} className="btn-secondary text-xs"><Bookmark className="w-3.5 h-3.5" /> Save Search</button>}
      />

      <form onSubmit={handleSubmit} className="card p-4 flex flex-wrap gap-2.5">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Keyword, code (e.g., ECO-2026-101, WO-2026-501, NCR, RMA)..." className="input-field pl-9" />
        </div>
        <select value={entityType} onChange={(e) => setEntityType(e.target.value)} className="input-field w-auto">
          <option value="">All Record Types</option>
          {['project', 'eco', 'product', 'npi', 'production', 'inspection', 'ncr', 'compliance', 'purchase_order', 'shipment', 'service_ticket'].map((t) => (
            <option key={t} value={t}>{t.replace('_', ' ')}</option>
          ))}
        </select>
        <button type="submit" className="btn-primary">Search</button>
      </form>

      {/* Saved & Recent pills */}
      {(saved.length > 0 || recent.length > 0) && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {saved.map((s) => (
            <button key={s.id} onClick={() => { setQ(s.query_text); setSearchParams(s.query_text ? { q: s.query_text } : {}); }} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-950/50 dark:text-sky-300">
              <Bookmark className="w-3 h-3" /> {s.name}
            </button>
          ))}
          {recent.slice(0, 5).map((r) => (
            <button key={r.id} onClick={() => { setQ(r.query_text); setSearchParams({ q: r.query_text }); }} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              <Clock className="w-3 h-3" /> {r.query_text}
            </button>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="card p-4 lg:col-span-2">
          <h3 className="text-sm font-semibold mb-3">Authorized Records ({results.length})</h3>
          {loading ? (
            <p className="text-xs text-slate-500 py-6 text-center">Searching…</p>
          ) : results.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">No matching authorized records found.</p>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {results.map((r, i) => (
                <button key={`${r.entity_type}-${r.id}-${i}`} onClick={() => navigate(r.link_path)} className="w-full text-left py-2.5 px-2 hover:bg-slate-50 dark:hover:bg-slate-800/40 rounded flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-navy-100 text-navy-800 dark:bg-navy-800 dark:text-sky-300">{r.entity_type.replace('_', ' ')}</span>
                      <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.code}</span>
                    </div>
                    <p className="text-xs font-medium text-slate-800 dark:text-slate-200 truncate mt-0.5">{r.title}</p>
                    <p className="text-[11px] text-slate-500">{r.customer_name || 'Shared'}</p>
                  </div>
                  <StatusBadge status={r.status} />
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="card p-4">
          <h3 className="text-sm font-semibold mb-3">Historical Change Log ({history.length})</h3>
          <div className="space-y-2.5 max-h-[500px] overflow-y-auto pr-1 text-xs">
            {history.map((h) => (
              <div key={h.id} className="pb-2.5 border-b border-slate-100 dark:border-slate-800 last:border-0">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-navy-800 dark:text-sky-300">{h.action} · {h.entity_type}</span>
                  <span className="text-[10px] text-slate-400">{h.created_at ? new Date(h.created_at).toLocaleDateString() : ''}</span>
                </div>
                <p className="text-slate-700 dark:text-slate-300 mt-0.5">{h.summary}</p>
                <p className="text-[10px] text-slate-400 mt-0.5">By {h.user_name}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
