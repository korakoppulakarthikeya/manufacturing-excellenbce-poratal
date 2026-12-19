import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCheck } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { PageHeader, StatusBadge } from '../../components/UI';

export default function NotificationsPage() {
  const { setUnreadCount, liveEvent, pushToast } = useAuth();
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [priority, setPriority] = useState('');
  const [prefs, setPrefs] = useState({ email_enabled: false, min_priority: 'Low' });

  const load = useCallback(async () => {
    try {
      const params = { per_page: 50 };
      if (unreadOnly) params.unread_only = 'true';
      if (priority) params.priority = priority;
      const [nRes, pRes] = await Promise.all([api.get('/notifications', { params }), api.get('/notifications/preferences')]);
      setItems(nRes.data.items || []);
      setUnreadCount(nRes.data.unread_count || 0);
      setPrefs(pRes.data || {});
    } catch {}
  }, [unreadOnly, priority, setUnreadCount]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (liveEvent?.type === 'notification_created') load();
  }, [liveEvent, load]);

  const markRead = async (n) => {
    if (!n.is_read) {
      await api.post(`/notifications/${n.id}/read`);
      load();
    }
    if (n.link_path) navigate(n.link_path);
  };

  const markAllRead = async () => {
    await api.post('/notifications/read-all');
    pushToast('All notifications marked read', 'success');
    load();
  };

  const savePrefs = async (next) => {
    setPrefs(next);
    await api.put('/notifications/preferences', next);
    pushToast('Notification preferences updated', 'success');
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Notification Center"
        subtitle="Real-time alerts across engineering, production, quality, compliance, supply chain & after-sales."
        actions={
          <button onClick={markAllRead} className="btn-secondary text-xs"><CheckCheck className="w-3.5 h-3.5" /> Mark all as read</button>
        }
      />

      <div className="card p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={unreadOnly} onChange={(e) => setUnreadOnly(e.target.checked)} className="rounded text-sky-600" />
            Unread only
          </label>
          <select value={priority} onChange={(e) => setPriority(e.target.value)} className="input-field w-auto py-1 text-xs">
            <option value="">All Priorities</option>
            <option>Critical</option>
            <option>High</option>
            <option>Medium</option>
            <option>Low</option>
          </select>
        </div>
        <div className="flex items-center gap-3">
          <label className="inline-flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={!!prefs.email_enabled}
              onChange={(e) => savePrefs({ ...prefs, email_enabled: e.target.checked })}
              className="rounded text-sky-600"
            />
            Email alerts (queued architecture)
          </label>
        </div>
      </div>

      <div className="card divide-y divide-slate-100 dark:divide-slate-800">
        {items.length === 0 ? (
          <p className="p-8 text-center text-sm text-slate-500">No notifications matching your filter.</p>
        ) : (
          items.map((n) => (
            <button
              key={n.id}
              onClick={() => markRead(n)}
              className={`w-full text-left p-4 hover:bg-slate-50 dark:hover:bg-slate-800/40 flex items-start justify-between gap-4 ${!n.is_read ? 'bg-sky-50/50 dark:bg-sky-950/20' : ''}`}
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2 mb-0.5">
                  {!n.is_read && <span className="w-2 h-2 rounded-full bg-sky-600" />}
                  <span className="text-sm font-semibold text-slate-900 dark:text-white">{n.title}</span>
                  <span className="text-[11px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">{n.category}</span>
                  <StatusBadge status={n.priority} />
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">{n.message}</p>
                <p className="text-[11px] text-slate-400 mt-1">{n.created_at ? new Date(n.created_at).toLocaleString() : ''} · Email: {n.email_status}</p>
              </div>
              <span className="text-xs text-sky-600 shrink-0">Open →</span>
            </button>
          ))
        )}
      </div>
    </div>
  );
}
