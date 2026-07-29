import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import ModelSelector from './ModelSelector';

const DEMO_DOCS = [
  { id: 'doc-1', name: 'devops_interview_notes.md', size: '12 KB', uploaded: '2025-01-15', chunks: 45, status: 'indexed' },
  { id: 'doc-2', name: 'kubernetes_best_practices.pdf', size: '2.4 MB', uploaded: '2025-01-14', chunks: 128, status: 'indexed' },
  { id: 'doc-3', name: 'terraform_cheatsheet.txt', size: '8 KB', uploaded: '2025-01-13', chunks: 12, status: 'indexed' },
];

export default function KnowledgeView({ apiBase, modelConfig, setModelConfig }) {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [showModelSelector, setShowModelSelector] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState(null);
  const fileInputRef = useRef(null);
  const { track } = useTracking();

  useEffect(() => {
    setDocs(DEMO_DOCS);
  }, []);

  const uploadFile = async (file) => {
    setUploading(true);
    const start = Date.now();
    try {
      const form = new FormData();
      form.append('file', file);
      const res = await axios.post(`${apiBase}/api/v1/upload/file`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const newDoc = {
        id: crypto.randomUUID().slice(0, 8),
        name: file.name,
        size: `${Math.round(file.size / 1024)} KB`,
        uploaded: new Date().toISOString().split('T')[0],
        chunks: Math.ceil(file.size / 512),
        status: 'indexed',
      };
      setDocs(prev => [newDoc, ...prev]);
      track({ feature: 'knowledge', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - start, tokens: 0, success: true, inputPreview: file.name, outputPreview: 'uploaded' });
    } catch (e) {
      track({ feature: 'knowledge', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - start, tokens: 0, success: false, inputPreview: file.name, outputPreview: e.message });
    } finally {
      setUploading(false);
    }
  };

  const handleFileSelect = (e) => {
    const file = e.target.files[0];
    if (file) uploadFile(file);
  };

  const search = async () => {
    if (!searchQuery.trim()) return;
    setLoading(true);
    try {
      const res = await axios.get(`${apiBase}/api/v1/search`, { params: { query: searchQuery, topK: 5 } });
      setSearchResults(res.data);
    } catch (e) {
      setSearchResults({ query: searchQuery, results: [], message: e.message });
    } finally {
      setLoading(false);
    }
  };

  const deleteDoc = (id) => {
    setDocs(prev => prev.filter(d => d.id !== id));
  };

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '20px' }}>
        <h2 style={{ color: 'var(--color-knowledge)', margin: 0 }}>📚 Knowledge Base</h2>
        <div className="flex-gap" style={{ gap: '8px' }}>
          <button onClick={() => setShowModelSelector(!showModelSelector)} className="btn btn-outline btn-sm">Model</button>
          <button onClick={() => fileInputRef.current?.click()} disabled={uploading} className="btn btn-success btn-sm">
            {uploading ? 'Uploading...' : '⬆️ Upload'}
          </button>
        </div>
      </div>

      {showModelSelector && <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} />}

      {/* Upload area */}
      <div className="card" style={{ marginBottom: '20px', textAlign: 'center' }}>
        <input type="file" ref={fileInputRef} style={{ display: 'none' }} onChange={handleFileSelect} accept=".pdf,.md,.txt,.docx,.csv,.json" />
        <div style={{ padding: '20px' }}>
          <div style={{ fontSize: '32px', marginBottom: '8px' }}>📎</div>
          <div style={{ color: 'var(--text-tertiary)', fontSize: '13px' }}>
            Click upload or drag & drop documents to ingest into the knowledge base
          </div>
          <div style={{ color: 'var(--text-tertiary)', fontSize: '11px', marginTop: '4px' }}>
            Supported: PDF, Markdown, TXT, DOCX, CSV, JSON
          </div>
        </div>
      </div>

      {/* Search */}
      <div className="card" style={{ marginBottom: '20px' }}>
        <div className="input-group">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && search()}
            placeholder="Search knowledge base..."
            className="input"
          />
          <button onClick={search} disabled={loading || !searchQuery.trim()} className="btn btn-primary">
            {loading ? 'Searching...' : 'Search'}
          </button>
        </div>
      </div>

      {/* Search results */}
      {searchResults && (
        <div className="result-block" style={{ marginBottom: '20px' }}>
          <div className="result-block-header">
            <span className="result-title">Search Results: {searchResults.query}</span>
          </div>
          {searchResults.results?.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {searchResults.results.map((item, i) => (
                <div key={i} style={{ padding: '12px', background: 'var(--bg-tertiary)', borderRadius: '8px' }}>
                  <div className="flex-gap" style={{ gap: '6px', marginBottom: '4px' }}>
                    <span className="badge badge-info">#{i + 1}</span>
                    <span className="badge badge-muted" style={{ fontSize: '11px' }}>{item.metadata?.file_name || 'unknown'}</span>
                  </div>
                  <div style={{ fontSize: '13px', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                    {item.content || item.text || JSON.stringify(item).slice(0, 200)}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="empty-state" style={{ padding: '20px' }}>
              <div>No results found for "{searchResults.query}"</div>
            </div>
          )}
        </div>
      )}

      {/* Document list */}
      <div className="card">
        <div className="flex-between" style={{ marginBottom: '12px' }}>
          <h3 style={{ margin: 0, color: 'var(--text-primary)', fontSize: '16px' }}>Documents ({docs.length})</h3>
          <span className="metric-chip">{docs.filter(d => d.status === 'indexed').length} indexed</span>
        </div>
        {docs.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">📎</div>
            <div>No documents yet. Upload your first document above.</div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {docs.map((doc) => (
              <div key={doc.id} className="flex-between" style={{ padding: '10px 12px', background: 'var(--bg-tertiary)', borderRadius: '8px' }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '13px' }}>{doc.name}</div>
                  <div className="flex-gap" style={{ gap: '8px', fontSize: '11px', color: 'var(--text-tertiary)', marginTop: '2px' }}>
                    <span>{doc.size}</span>
                    <span>•</span>
                    <span>{doc.uploaded}</span>
                    <span>•</span>
                    <span>{doc.chunks} chunks</span>
                  </div>
                </div>
                <div className="flex-gap" style={{ gap: '6px' }}>
                  <span className={`badge ${doc.status === 'indexed' ? 'badge-success' : 'badge-warning'}`}>{doc.status}</span>
                  <button onClick={() => deleteDoc(doc.id)} className="btn btn-outline btn-sm" style={{ padding: '2px 8px', fontSize: '11px' }}>🗑️</button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
