import React, { useEffect, useState, useCallback } from 'react';
import { Lock, Globe, Send, Paperclip, Download, Upload } from 'lucide-react';
import api, { downloadAuthorizedFile } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { VisibilityBadge } from './UI';

export function CommentThread({ entityType, entityId, customerId }) {
  const { user, liveEvent, pushToast } = useAuth();
  const [comments, setComments] = useState([]);
  const [body, setBody] = useState('');
  const [visibility, setVisibility] = useState('customer_visible');
  const [posting, setPosting] = useState(false);

  const load = useCallback(async () => {
    if (!entityType || !entityId) return;
    try {
      const res = await api.get('/collaboration/comments', {
        params: { entity_type: entityType, entity_id: entityId },
      });
      setComments(res.data.items || []);
    } catch {}
  }, [entityType, entityId]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (
      liveEvent?.type === 'comment_added' &&
      liveEvent.payload?.entity_type === entityType &&
      Number(liveEvent.payload?.entity_id) === Number(entityId)
    ) {
      load();
    }
  }, [liveEvent, entityType, entityId, load]);

  const submit = async (e) => {
    e.preventDefault();
    if (!body.trim()) return;
    setPosting(true);
    try {
      await api.post('/collaboration/comments', {
        entity_type: entityType,
        entity_id: entityId,
        customer_id: customerId,
        visibility: user?.portal_type === 'customer' ? 'customer_visible' : visibility,
        body: body.trim(),
      });
      setBody('');
      load();
      pushToast('Comment posted', 'success');
    } catch (err) {
      pushToast(err.response?.data?.error || 'Failed to post comment', 'error');
    } finally {
      setPosting(false);
    }
  };

  return (
    <div className="space-y-4">
      <form onSubmit={submit} className="space-y-2.5">
        <textarea
          rows={3}
          value={body}
          onChange={(e) => setBody(e.target.value)}
          placeholder="Write a comment or status update..."
          className="input-field resize-none"
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          {user?.portal_type !== 'customer' ? (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setVisibility('customer_visible')}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-full border font-medium ${
                  visibility === 'customer_visible'
                    ? 'bg-sky-50 text-sky-700 border-sky-300 dark:bg-sky-950/60 dark:text-sky-300'
                    : 'bg-white dark:bg-slate-800 text-slate-500 border-slate-200 dark:border-slate-700'
                }`}
              >
                <Globe className="w-3.5 h-3.5" /> Customer Visible
              </button>
              <button
                type="button"
                onClick={() => setVisibility('internal_only')}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-full border font-medium ${
                  visibility === 'internal_only'
                    ? 'bg-amber-50 text-amber-800 border-amber-300 dark:bg-amber-950/60 dark:text-amber-300'
                    : 'bg-white dark:bg-slate-800 text-slate-500 border-slate-200 dark:border-slate-700'
                }`}
              >
                <Lock className="w-3.5 h-3.5" /> Internal Only
              </button>
            </div>
          ) : (
            <span className="text-xs text-slate-500 inline-flex items-center gap-1">
              <Globe className="w-3.5 h-3.5 text-sky-600" /> Shared with your ELCP account team
            </span>
          )}
          <button type="submit" disabled={posting || !body.trim()} className="btn-primary py-1.5">
            <Send className="w-3.5 h-3.5" /> Post Comment
          </button>
        </div>
      </form>

      <div className="space-y-2.5 max-h-96 overflow-y-auto pr-1">
        {comments.length === 0 ? (
          <p className="text-xs text-slate-500 py-4 text-center">No comments yet.</p>
        ) : (
          comments.map((c) => (
            <div
              key={c.id}
              className={`p-3 rounded-lg border text-sm ${
                c.visibility === 'internal_only'
                  ? 'bg-amber-50/70 border-amber-200 dark:bg-amber-950/20 dark:border-amber-800/70'
                  : 'bg-slate-50 border-slate-200 dark:bg-slate-800/60 dark:border-slate-700'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-xs text-slate-900 dark:text-white">{c.author_name}</span>
                  <span className="text-[11px] text-slate-500">{c.author_department || c.author_portal}</span>
                  <VisibilityBadge visibility={c.visibility} />
                </div>
                <span className="text-[11px] text-slate-400">
                  {c.created_at ? new Date(c.created_at).toLocaleString() : ''}
                </span>
              </div>
              <p className="text-slate-700 dark:text-slate-200 whitespace-pre-wrap text-xs leading-relaxed">{c.body}</p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export function AttachmentPanel({ entityType, entityId, customerId }) {
  const { user, pushToast } = useAuth();
  const [items, setItems] = useState([]);
  const [visibility, setVisibility] = useState('customer_visible');
  const [uploading, setUploading] = useState(false);

  const load = useCallback(async () => {
    try {
      const params = {};
      if (entityType) params.entity_type = entityType;
      if (entityId) params.entity_id = entityId;
      const res = await api.get('/collaboration/attachments', { params });
      setItems(res.data.items || []);
    } catch {}
  }, [entityType, entityId]);

  useEffect(() => { load(); }, [load]);

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('entity_type', entityType || 'project');
      form.append('entity_id', String(entityId || 1));
      if (customerId) form.append('customer_id', String(customerId));
      form.append('visibility', user?.portal_type === 'customer' ? 'customer_visible' : visibility);
      await api.post('/collaboration/attachments', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      pushToast(`Uploaded ${file.name}`, 'success');
      load();
    } catch (err) {
      pushToast(err.response?.data?.error || 'Upload failed', 'error');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        {user?.portal_type !== 'customer' && (
          <select
            value={visibility}
            onChange={(e) => setVisibility(e.target.value)}
            className="input-field w-auto py-1.5 text-xs"
          >
            <option value="customer_visible">Customer Visible</option>
            <option value="internal_only">Internal Only</option>
          </select>
        )}
        <label className="btn-secondary py-1.5 text-xs cursor-pointer">
          <Upload className="w-3.5 h-3.5" />
          {uploading ? 'Uploading...' : 'Upload Document'}
          <input type="file" className="hidden" onChange={handleUpload} />
        </label>
      </div>

      {items.length === 0 ? (
        <p className="text-xs text-slate-500 py-4 text-center">No documents attached.</p>
      ) : (
        <div className="divide-y divide-slate-100 dark:divide-slate-800 border border-slate-200 dark:border-slate-800 rounded-lg">
          {items.map((a) => (
            <div key={a.id} className="p-2.5 flex items-center justify-between gap-3 hover:bg-slate-50 dark:hover:bg-slate-800/40">
              <div className="flex items-center gap-2.5 min-w-0">
                <Paperclip className="w-4 h-4 text-slate-400 shrink-0" />
                <div className="min-w-0">
                  <p className="text-xs font-medium text-slate-800 dark:text-slate-100 truncate">{a.filename}</p>
                  <p className="text-[11px] text-slate-500">
                    {a.doc_category} · {a.version} · {Math.max(1, Math.round((a.file_size || 0) / 1024))} KB · {a.uploaded_by_name}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <VisibilityBadge visibility={a.visibility} />
                <button
                  onClick={() => downloadAuthorizedFile(`/collaboration/attachments/${a.id}/download`, a.filename)}
                  className="p-1.5 rounded hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300"
                  title="Download"
                >
                  <Download className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
