import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { PROVIDER_INFO } from '../config/models';

export default function ProvidersView({ apiBase }) {
  const [providers, setProviders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchProviders = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await axios.get(`${apiBase}/api/v1/providers`);
      setProviders(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      setError(err.response?.data?.message || err.message);
      setProviders([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchProviders(); }, []);

  return (
    <div>
      <h2 style={{ color: 'var(--color-ollama)', marginBottom: '20px' }}>AI Providers (Local Only)</h2>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="flex-between">
          <button onClick={fetchProviders} disabled={loading} className="btn btn-outline btn-sm">
            {loading ? 'Loading...' : 'Refresh'}
          </button>
          <div className="metric-chip">
            {providers.length} providers registered
          </div>
        </div>
      </div>

      {error && <div className="error-box">Error: {error}</div>}

      {providers.length === 0 && !loading && !error && (
        <div className="empty-state">
          <div className="empty-icon">No providers</div>
          <div>No providers available</div>
        </div>
      )}

      <div className="grid grid-2">
        {providers.map((provider) => {
          const info = PROVIDER_INFO[provider] || { label: provider, colorClass: 'muted', icon: '🏠', description: 'Local provider' };
          return (
            <div key={provider} className="card" style={{ borderLeft: `3px solid var(--color-${info.colorClass === 'muted' ? 'ollama' : info.colorClass})` }}>
              <div className="flex-between" style={{ marginBottom: '12px' }}>
                <div className="flex-gap" style={{ gap: '8px' }}>
                  <span style={{ fontSize: '20px' }}>{info.icon}</span>
                  <div>
                    <div className="flex-gap" style={{ gap: '8px' }}>
                      <span className={`badge badge-${info.colorClass}`}>{info.label}</span>
                      <span className="badge badge-muted">{provider}</span>
                    </div>
                  </div>
                </div>
              </div>
              {info.description && (
                <div style={{ color: 'var(--text-tertiary)', fontSize: '13px', marginTop: '8px' }}>
                  {info.description}
                </div>
              )}
              {info.latency && (
                <div style={{ color: 'var(--text-tertiary)', fontSize: '12px', marginTop: '4px' }}>
                  Latency: {info.latency} · Quality: {info.quality}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
