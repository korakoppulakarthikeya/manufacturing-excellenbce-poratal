import React, { useEffect, useState, useCallback } from 'react';
import { BookOpen } from 'lucide-react';
import api from '../../api/client';
import { PageHeader, VisibilityBadge, Modal } from '../../components/UI';
import { CommentThread, AttachmentPanel } from '../../components/Collaboration';

export default function CollaborationPage() {
  const [tab, setTab] = useState('discussions');
  const [articles, setArticles] = useState([]);
  const [selectedArticle, setSelectedArticle] = useState(null);

  const loadKb = useCallback(async () => {
    try {
      const res = await api.get('/collaboration/knowledge');
      setArticles(res.data.items || []);
    } catch {}
  }, []);

  useEffect(() => { loadKb(); }, [loadKb]);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Collaboration, Document Vault & Knowledge Base"
        subtitle="Customer-visible vs internal-only communication, controlled document versions, SOPs & FAQs."
      />

      <div className="flex gap-1 border-b border-slate-200 dark:border-slate-800">
        <button onClick={() => setTab('discussions')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'discussions' ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>Team Discussions</button>
        <button onClick={() => setTab('vault')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'vault' ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>Document Vault</button>
        <button onClick={() => setTab('kb')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'kb' ? 'border-sky-600 text-sky-700 dark:text-sky-400' : 'border-transparent text-slate-500'}`}>Knowledge Base</button>
      </div>

      {tab === 'discussions' && (
        <div className="card p-5">
          <CommentThread entityType="project" entityId={1} />
        </div>
      )}

      {tab === 'vault' && (
        <div className="card p-5">
          <AttachmentPanel />
        </div>
      )}

      {tab === 'kb' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {articles.map((a) => (
            <button key={a.id} onClick={() => setSelectedArticle(a)} className="card p-4 text-left hover:border-sky-400 transition-colors">
              <div className="flex items-center justify-between gap-2 mb-1.5">
                <span className="inline-flex items-center gap-1.5 text-xs font-mono text-sky-700 dark:text-sky-400">
                  <BookOpen className="w-3.5 h-3.5" /> {a.article_code} · {a.category}
                </span>
                <VisibilityBadge visibility={a.visibility} />
              </div>
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white">{a.title}</h3>
              <p className="text-xs text-slate-500 mt-1">{a.summary}</p>
              <p className="text-[11px] text-slate-400 mt-2">{a.version} · {a.author_name}</p>
            </button>
          ))}
        </div>
      )}

      <Modal open={!!selectedArticle} onClose={() => setSelectedArticle(null)} title={selectedArticle?.title || ''}>
        {selectedArticle && (
          <div className="space-y-3 text-sm">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span>{selectedArticle.article_code}</span>
              <span>·</span>
              <span>{selectedArticle.category}</span>
              <span>·</span>
              <span>{selectedArticle.version}</span>
              <VisibilityBadge visibility={selectedArticle.visibility} />
            </div>
            <p className="whitespace-pre-wrap text-slate-700 dark:text-slate-200 leading-relaxed">{selectedArticle.content}</p>
          </div>
        )}
      </Modal>
    </div>
  );
}
