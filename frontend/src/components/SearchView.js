import React, { useState } from 'react';
import axios from 'axios';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';

export default function SearchView({ apiBase, modelConfig }) {
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(5);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const { track } = useTracking();

  const search = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    setResults(null);
    const startTime = Date.now();

    try {
      const res = await axios.get(`${apiBase}/api/v1/search`, { params: { query, topK } });
      const latencyMs = Date.now() - startTime;
      setResults(res.data);
      track({
        feature: 'search',
        provider: modelConfig.provider,
        model: modelConfig.model,
        latencyMs,
        tokens: 0,
        success: true,
        inputPreview: query.slice(0, 100),
        outputPreview: `Found ${res.data.results?.length || 0} results`,
      });
    } catch (err) {
      const latencyMs = Date.now() - startTime;
      setError(err.response?.data?.message || err.message);
      track({
        feature: 'search',
        provider: modelConfig.provider,
        model: modelConfig.model,
        latencyMs,
        tokens: 0,
        success: false,
        inputPreview: query.slice(0, 100),
        outputPreview: err.message?.slice(0, 100) || '',
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2 style={{ color: 'var(--color-search)', marginBottom: '20px' }}>Search (Qdrant)</h2>

      <div className="card feature-search">
        <div className="input-group" style={{ marginBottom: '16px' }}>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && search()}
            placeholder="Search query..."
            className="input"
          />
          <input
            type="number"
            value={topK}
            onChange={(e) => setTopK(parseInt(e.target.value) || 5)}
            min="1" max="20"
            className="select"
            style={{ width: '80px', padding: '10px' }}
          />
          <button onClick={search} disabled={loading} className="btn btn-success">
            {loading ? 'Searching...' : 'Search'}
          </button>
        </div>

        <div className="flex-gap" style={{ marginBottom: '12px' }}>
          <span className="metric-chip">
            <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
          </span>
        </div>
      </div>

      {error && <div className="error-box">Error: {error}</div>}

      {results && (
        <div className="card feature-search">
          <div className="result-block-header">
            <span className="result-title">
              Found {results.results?.length || 0} results
            </span>
            <div className="flex-gap" style={{ gap: '12px' }}>
              <span className="metric-chip">Query: {results.query}</span>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {(results.results || []).map((item, i) => (
              <div key={i} className="result-block" style={{ padding: '14px', backgroundColor: 'var(--bg-tertiary)' }}>
                <div className="flex-gap" style={{ gap: '8px', marginBottom: '6px' }}>
                  <span className="badge badge-info">#{i + 1}</span>
                  {item.metadata?.source_type && (
                    <span className="badge badge-muted">{item.metadata.source_type}</span>
                  )}
                  {item.metadata?.file_name && (
                    <span className="badge badge-muted" style={{ fontSize: '11px' }}>{item.metadata.file_name}</span>
                  )}
                </div>
                <div className="result-block-content" style={{ marginTop: '8px' }}>
                  {item.content || item.text || JSON.stringify(item)}
                </div>
                {item.metadata && (
                  <div style={{ marginTop: '8px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
                    Metadata: {JSON.stringify(item.metadata)}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
