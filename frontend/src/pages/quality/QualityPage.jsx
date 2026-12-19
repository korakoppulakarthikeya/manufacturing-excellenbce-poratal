import React, { useEffect, useState, useCallback } from 'react';
import { Check, AlertTriangle, Package } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, Modal } from '../../components/UI';
import DataTable from '../../components/DataTable';

export default function QualityPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useState('inspections');
  const [inspections, setInspections] = useState([]);
  const [ncrs, setNcrs] = useState([]);
  const [audits, setAudits] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedNcr, setSelectedNcr] = useState(null);
  const [selectedIds, setSelectedIds] = useState([]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [iRes, nRes, aRes] = await Promise.all([
        api.get('/quality/inspections'),
        api.get('/quality/ncrs'),
        api.get('/quality/audits'),
      ]);
      setInspections(iRes.data.items || []);
      setNcrs(nRes.data.items || []);
      setAudits(aRes.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load quality data', 'error');
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (['quality_inspection', 'ncr'].includes(liveEvent?.payload?.entity_type)) load();
  }, [liveEvent, load]);

  const approveQI = async (qi) => {
    try {
      await api.post(`/quality/inspections/${qi.id}/approve`, { result: 'Passed' });
      pushToast(`${qi.inspection_code} approved`, 'success');
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Approval denied', 'error');
    }
  };

  const exportQuality = async () => {
    try {
      await api.post('/exports', {
        package_type: 'quality',
        title: 'Quality & CAPA Package',
        selected_items: { ncr_ids: selectedIds },
      });
      pushToast('Quality ZIP package queued', 'success');
      navigate('/exports');
    } catch (err) {
      pushToast(err.response?.data?.error || 'Export failed', 'error');
    }
  };

  const qiCols = [
    { key: 'inspection_code', label: 'Code', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.inspection_code}</span> },
    { key: 'customer_name', label: 'Customer' },
    { key: 'order_number', label: 'Work Order' },
    { key: 'inspection_type', label: 'Type' },
    { key: 'lot_number', label: 'Lot #' },
    { key: 'cpk', label: 'SPC Cpk', render: (r) => <span className={`font-semibold text-xs ${r.oos_alert ? 'text-rose-600 inline-flex items-center gap-1' : 'text-emerald-600'}`}>{r.oos_alert && <AlertTriangle className="w-3.5 h-3.5" />}{r.cpk ?? '—'}</span> },
    { key: 'defects_found', label: 'Defects', render: (r) => `${r.defects_found} / ${r.sample_size}` },
    { key: 'result', label: 'Result', render: (r) => <StatusBadge status={r.result} /> },
    {
      key: 'actions', label: 'Action', sortable: false,
      render: (r) => r.result === 'Pending' && hasPermission('quality', 'approve') ? (
        <button onClick={(e) => { e.stopPropagation(); approveQI(r); }} className="px-2 py-1 text-[11px] font-medium rounded bg-emerald-600 text-white hover:bg-emerald-700 inline-flex items-center gap-1">
          <Check className="w-3 h-3" /> Approve
        </button>
      ) : <span className="text-xs text-slate-400">{r.approved_by_name || '—'}</span>,
    },
  ];

  const ncrCols = [
    { key: 'ncr_number', label: 'NCR #', render: (r) => <span className="font-mono text-xs font-semibold text-rose-700 dark:text-rose-400">{r.ncr_number}</span> },
    { key: 'capa_number', label: 'CAPA #' },
    { key: 'customer_name', label: 'Customer' },
    { key: 'title', label: 'Issue Title', render: (r) => <span className="font-medium">{r.title}</span> },
    { key: 'defect_category', label: 'Category' },
    { key: 'severity', label: 'Severity', render: (r) => <StatusBadge status={r.severity} /> },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  const auditCols = [
    { key: 'audit_code', label: 'Audit #', render: (r) => <span className="font-mono text-xs font-semibold">{r.audit_code}</span> },
    { key: 'title', label: 'Title' },
    { key: 'standard', label: 'Standard' },
    { key: 'auditor', label: 'Auditor' },
    { key: 'scheduled_date', label: 'Date' },
    { key: 'findings', label: 'Findings', render: (r) => `${r.findings_closed} / ${r.findings_count} closed` },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Quality Management, SPC & CAPA"
        subtitle="Inspections, Cp/Cpk control analytics, OOS alerts, NCR/CAPA with 5-Why, Fishbone & 8D reports."
        actions={
          hasPermission('exports', 'export') && (
            <button onClick={exportQuality} className="btn-secondary text-xs"><Package className="w-3.5 h-3.5" /> Export Quality ZIP</button>
          )
        }
      />

      <div className="flex gap-1 border-b border-slate-200 dark:border-slate-800">
        {[['inspections', 'Inspections & SPC'], ['ncrs', 'NCR / CAPA / 8D'], ['audits', 'Audits & Findings']].map(([k, lbl]) => (
          <button key={k} onClick={() => setTab(k)} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === k ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>
            {lbl}
          </button>
        ))}
      </div>

      {tab === 'inspections' && <DataTable columns={qiCols} data={inspections} loading={loading} />}
      {tab === 'ncrs' && <DataTable columns={ncrCols} data={ncrs} loading={loading} selectable={hasPermission('exports', 'export')} selectedIds={selectedIds} onSelectionChange={setSelectedIds} onRowClick={setSelectedNcr} />}
      {tab === 'audits' && <DataTable columns={auditCols} data={audits} loading={loading} />}

      {/* NCR 5-Why / Fishbone / 8D Detail Modal */}
      <Modal open={!!selectedNcr} onClose={() => setSelectedNcr(null)} title={selectedNcr ? `${selectedNcr.ncr_number} — ${selectedNcr.capa_number || 'CAPA'}` : ''} maxWidth="max-w-2xl">
        {selectedNcr && (
          <div className="space-y-4 text-xs">
            <div>
              <div className="flex items-center gap-2 mb-1">
                <StatusBadge status={selectedNcr.severity} />
                <StatusBadge status={selectedNcr.status} />
                <span className="text-slate-500">{selectedNcr.customer_name}</span>
              </div>
              <h4 className="text-sm font-semibold text-slate-900 dark:text-white">{selectedNcr.title}</h4>
              <p className="text-slate-600 dark:text-slate-300 mt-1"><strong>Containment:</strong> {selectedNcr.containment_action || '—'}</p>
            </div>

            {selectedNcr.root_cause_5why?.length > 0 && (
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <p className="font-semibold mb-1.5">5-Why Root Cause Analysis</p>
                <ol className="list-decimal list-inside space-y-1 text-slate-700 dark:text-slate-300">
                  {selectedNcr.root_cause_5why.map((w, i) => <li key={i}>{w}</li>)}
                </ol>
              </div>
            )}

            {selectedNcr.fishbone && Object.keys(selectedNcr.fishbone).length > 0 && (
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <p className="font-semibold mb-1.5">Fishbone (Ishikawa) Factors</p>
                <div className="grid grid-cols-2 gap-2">
                  {Object.entries(selectedNcr.fishbone).map(([cat, vals]) => (
                    <div key={cat}><span className="font-semibold text-sky-700 dark:text-sky-400">{cat}:</span> {(vals || []).join(', ')}</div>
                  ))}
                </div>
              </div>
            )}

            {selectedNcr.eight_d_report && Object.keys(selectedNcr.eight_d_report).length > 0 && (
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <p className="font-semibold mb-1.5">8D Report Summary</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                  {Object.entries(selectedNcr.eight_d_report).map(([k, v]) => (
                    <div key={k}><span className="font-mono font-bold mr-1">{k}:</span> {v}</div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
