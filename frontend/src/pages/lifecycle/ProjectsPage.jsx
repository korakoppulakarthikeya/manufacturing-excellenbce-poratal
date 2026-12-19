import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Plus, ArrowLeft, CheckCircle2, Package } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge, ProgressBar, Modal, VisibilityBadge } from '../../components/UI';
import { CommentThread, AttachmentPanel } from '../../components/Collaboration';
import DataTable from '../../components/DataTable';

export function ProjectsPage() {
  const { hasPermission, pushToast, liveEvent } = useAuth();
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [phaseFilter, setPhaseFilter] = useState('');
  const [selectedIds, setSelectedIds] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ name: '', customer_id: '', phase: 'R&D', priority: 'High', description: '', budget: 0 });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get('/projects', { params: phaseFilter ? { phase: phaseFilter } : {} });
      setRows(res.data.items || []);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to load projects', 'error');
    } finally {
      setLoading(false);
    }
  }, [phaseFilter, pushToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.payload?.entity_type === 'project') load();
  }, [liveEvent, load]);

  useEffect(() => {
    if (hasPermission('customers', 'view')) {
      api.get('/customers?per_page=100').then((r) => setCustomers(r.data.items || [])).catch(() => {});
    }
  }, [hasPermission]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/projects', form);
      pushToast('Project created', 'success');
      setShowCreate(false);
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to create project', 'error');
    }
  };

  const handleBulkExport = async () => {
    try {
      await api.post('/exports', {
        package_type: 'customer_project',
        title: `Selected Projects Package (${selectedIds.length})`,
        selected_items: { project_ids: selectedIds },
      });
      pushToast('ZIP package queued! Check Bulk ZIP Packages.', 'success');
      navigate('/exports');
    } catch (err) {
      pushToast(err.response?.data?.error || 'Export failed', 'error');
    }
  };

  const columns = [
    { key: 'project_code', label: 'Code', render: (r) => <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{r.project_code}</span> },
    { key: 'name', label: 'Project Name', render: (r) => <span className="font-medium text-slate-900 dark:text-white">{r.name}</span> },
    { key: 'customer_name', label: 'Customer' },
    { key: 'phase', label: 'Phase', render: (r) => <StatusBadge status={r.phase} /> },
    { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
    { key: 'progress_pct', label: 'Progress', render: (r) => <div className="w-32"><ProgressBar value={r.progress_pct} /></div> },
    { key: 'target_date', label: 'Target Date' },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Projects & Program Management"
        subtitle="Track milestones, tasks, risks, timelines, and cross-department execution."
        actions={
          <>
            {selectedIds.length > 0 && hasPermission('exports', 'export') && (
              <button onClick={handleBulkExport} className="btn-secondary text-xs">
                <Package className="w-3.5 h-3.5" /> Export {selectedIds.length} as ZIP
              </button>
            )}
            {hasPermission('projects', 'create') && (
              <button onClick={() => setShowCreate(true)} className="btn-primary">
                <Plus className="w-4 h-4" /> New Project
              </button>
            )}
          </>
        }
      />

      <DataTable
        columns={columns}
        data={rows}
        loading={loading}
        selectable={hasPermission('exports', 'export')}
        selectedIds={selectedIds}
        onSelectionChange={setSelectedIds}
        onRowClick={(r) => navigate(`/projects/${r.id}`)}
        filterSlot={
          <select value={phaseFilter} onChange={(e) => setPhaseFilter(e.target.value)} className="input-field w-auto py-1.5 text-xs">
            <option value="">All Phases</option>
            <option value="R&D">R&D</option>
            <option value="NPI">NPI</option>
            <option value="Production">Production</option>
            <option value="Sustaining">Sustaining</option>
          </select>
        }
      />

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create Project">
        <form onSubmit={handleCreate} className="space-y-3">
          <div><label className="label">Project Name</label><input required className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
          {customers.length > 0 && (
            <div>
              <label className="label">Customer Account</label>
              <select required className="input-field" value={form.customer_id} onChange={(e) => setForm({ ...form, customer_id: e.target.value })}>
                <option value="">Select customer…</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.customer_code})</option>)}
              </select>
            </div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Phase</label><select className="input-field" value={form.phase} onChange={(e) => setForm({ ...form, phase: e.target.value })}><option>R&D</option><option>NPI</option><option>Production</option></select></div>
            <div><label className="label">Priority</label><select className="input-field" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}><option>Critical</option><option>High</option><option>Medium</option></select></div>
          </div>
          <div><label className="label">Budget ($)</label><input type="number" className="input-field" value={form.budget} onChange={(e) => setForm({ ...form, budget: e.target.value })} /></div>
          <div><label className="label">Description</label><textarea rows={3} className="input-field" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create Project</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export function ProjectDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { hasPermission, pushToast } = useAuth();
  const [project, setProject] = useState(null);
  const [tab, setTab] = useState('milestones');
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get(`/projects/${id}`);
      setProject(res.data);
    } catch (err) {
      pushToast(err.response?.data?.error || 'Unable to access project', 'error');
      navigate('/projects');
    } finally {
      setLoading(false);
    }
  }, [id, navigate, pushToast]);

  useEffect(() => { load(); }, [load]);

  const completeMilestone = async (m) => {
    try {
      await api.put(`/projects/milestones/${m.id}`, { status: 'Completed' });
      pushToast(`Milestone "${m.title}" completed`, 'success');
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to update milestone', 'error');
    }
  };

  if (loading || !project) {
    return <div className="card p-8 text-center text-sm text-slate-500">Loading project details…</div>;
  }

  return (
    <div className="space-y-5">
      <button onClick={() => navigate('/projects')} className="text-xs text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 inline-flex items-center gap-1">
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Projects
      </button>

      <div className="card p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="font-mono text-xs font-semibold text-sky-700 dark:text-sky-400">{project.project_code}</span>
              <StatusBadge status={project.phase} />
              <StatusBadge status={project.status} />
            </div>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">{project.name}</h1>
            <p className="text-xs text-slate-500 mt-1">{project.customer_name} · Owner: {project.owner_name || '—'} · Target: {project.target_date || 'TBD'}</p>
            {project.description && <p className="text-sm text-slate-600 dark:text-slate-300 mt-2 max-w-3xl">{project.description}</p>}
          </div>
          <div className="w-48">
            <p className="text-xs text-slate-500 mb-1">Overall Progress</p>
            <ProgressBar value={project.progress_pct} />
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 border-b border-slate-200 dark:border-slate-800">
        {['milestones', 'tasks', 'risks', 'requirements', 'comments', 'documents'].map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-xs font-semibold capitalize border-b-2 transition-colors ${
              tab === t ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      <div className="card p-5">
        {tab === 'milestones' && (
          <div className="space-y-2.5">
            {(project.milestones || []).map((m) => (
              <div key={m.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-medium text-slate-900 dark:text-white">
                    <span className="text-xs font-mono mr-2 px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800">{m.gate}</span>
                    {m.title}
                  </p>
                  <p className="text-xs text-slate-500 mt-0.5">Owner: {m.owner_name} · Due: {m.due_date || '—'}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={m.status} />
                  {m.status !== 'Completed' && hasPermission('projects', 'edit') && (
                    <button onClick={() => completeMilestone(m)} className="btn-secondary py-1 px-2 text-xs">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> Complete
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === 'tasks' && (
          <div className="space-y-2.5">
            {(project.tasks || []).map((t) => (
              <div key={t.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-medium">{t.title}</p>
                  <p className="text-xs text-slate-500">{t.department} · Assignee: {t.assignee_name || 'Unassigned'} · Due: {t.due_date || '—'}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={t.priority} />
                  <StatusBadge status={t.status} />
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === 'risks' && (
          <div className="space-y-2.5">
            {(project.risks || []).map((r) => (
              <div key={r.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium">{r.title}</p>
                  <div className="flex items-center gap-2">
                    <VisibilityBadge visibility={r.visibility} />
                    <StatusBadge status={r.severity} />
                    <StatusBadge status={r.status} />
                  </div>
                </div>
                <p className="text-xs text-slate-500 mt-1">Category: {r.category} · Mitigation: {r.mitigation_plan}</p>
              </div>
            ))}
          </div>
        )}

        {tab === 'requirements' && (
          <div className="space-y-2.5">
            {(project.requirements || []).map((rq) => (
              <div key={rq.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-medium"><span className="font-mono text-xs text-sky-700 mr-2">{rq.req_code}</span>{rq.title}</p>
                  <p className="text-xs text-slate-500">{rq.category} · Verify: {rq.verification_method} · Ref: {rq.trace_ref || '—'}</p>
                </div>
                <StatusBadge status={rq.status} />
              </div>
            ))}
          </div>
        )}

        {tab === 'comments' && <CommentThread entityType="project" entityId={project.id} customerId={project.customer_id} />}
        {tab === 'documents' && <AttachmentPanel entityType="project" entityId={project.id} customerId={project.customer_id} />}
      </div>
    </div>
  );
}
