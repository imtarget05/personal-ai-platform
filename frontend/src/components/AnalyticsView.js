import React from 'react';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import { FEATURE_CONFIG } from '../config/models';

/* ═══════════════════════════════════════════════════════════════
   AnalyticsView — Dashboard for tracking AI model & feature usage
   Shows per-model, per-feature, per-provider metrics for detection
   ═══════════════════════════════════════════════════════════════ */

export default function AnalyticsView() {
  const {
    interactions,
    track,
    clear,
    getFeatureStats,
    getModelStats,
    getProviderStats,
    totalInteractions,
    totalTokens,
    avgLatency,
    successRate,
  } = useTracking();

  const featureStats = getFeatureStats();
  const modelStats = getModelStats();
  const providerStats = getProviderStats();

  const formatTime = (iso) => {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '20px' }}>
        <h2 style={{ color: 'var(--color-analytics)', margin: 0 }}>Analytics & Tracking</h2>
        <button onClick={clear} className="btn btn-outline btn-sm" style={{ color: 'var(--text-error)' }}>
          Clear History
        </button>
      </div>

      {/* Summary cards */}
      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-value">{totalInteractions}</div>
          <div className="stat-label">Total Interactions</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{avgLatency}ms</div>
          <div className="stat-label">Avg Latency</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{totalTokens.toLocaleString()}</div>
          <div className="stat-label">Total Tokens</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{successRate}%</div>
          <div className="stat-label">Success Rate</div>
        </div>
      </div>

      {/* Per-feature tracking */}
      <div className="card" style={{ marginBottom: '20px' }}>
        <h3 style={{ color: 'var(--text-primary)', marginBottom: '12px', fontSize: '16px' }}>
          Per-Feature Tracking
        </h3>
        {featureStats.length === 0 ? (
          <div className="empty-state" style={{ padding: '20px' }}>
            <div>Chua co du lieu</div>
          </div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Feature</th>
                <th>Count</th>
                <th>Avg Latency</th>
                <th>Tokens</th>
                <th>Success</th>
              </tr>
            </thead>
            <tbody>
              {featureStats.map((f) => {
                const cfg = FEATURE_CONFIG[f.feature] || { icon: '', color: 'var(--color-openai)' };
                return (
                  <tr key={f.feature}>
                    <td>
                      <span style={{ marginRight: '6px' }}>{cfg.icon}</span>
                      {cfg.label || f.feature}
                    </td>
                    <td>{f.count}</td>
                    <td>{f.avgLatencyMs}ms</td>
                    <td>{f.totalTokens.toLocaleString()}</td>
                    <td>
                      <span className={`badge ${f.successRate >= 80 ? 'badge-success' : f.successRate >= 50 ? 'badge-warning' : 'badge-error'}`}>
                        {f.successRate}%
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Per-model tracking */}
      <div className="card" style={{ marginBottom: '20px' }}>
        <h3 style={{ color: 'var(--text-primary)', marginBottom: '12px', fontSize: '16px' }}>
          Per-Model Tracking
        </h3>
        {modelStats.length === 0 ? (
          <div className="empty-state" style={{ padding: '20px' }}>
            <div>Chua co du lieu model</div>
          </div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Provider</th>
                <th>Model</th>
                <th>Count</th>
                <th>Avg Latency</th>
                <th>Tokens</th>
                <th>Success</th>
              </tr>
            </thead>
            <tbody>
              {modelStats.map((m, i) => (
                <tr key={i}>
                  <td>
                    <ProviderBadge provider={m.provider} model={m.model} size="xs" />
                  </td>
                  <td style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>{m.model}</td>
                  <td>{m.count}</td>
                  <td>{m.avgLatencyMs}ms</td>
                  <td>{m.totalTokens.toLocaleString()}</td>
                  <td>
                    <span className={`badge ${m.successRate >= 80 ? 'badge-success' : m.successRate >= 50 ? 'badge-warning' : 'badge-error'}`}>
                      {m.successRate}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Per-provider tracking */}
      <div className="card" style={{ marginBottom: '20px' }}>
        <h3 style={{ color: 'var(--text-primary)', marginBottom: '12px', fontSize: '16px' }}>
          Per-Provider Tracking
        </h3>
        {providerStats.length === 0 ? (
          <div className="empty-state" style={{ padding: '20px' }}>
            <div>Chua co du lieu provider</div>
          </div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Provider</th>
                <th>Count</th>
                <th>Avg Latency</th>
                <th>Total Tokens</th>
                <th>Success Rate</th>
              </tr>
            </thead>
            <tbody>
              {providerStats.map((p) => (
                <tr key={p.provider}>
                  <td>
                    <ProviderBadge provider={p.provider} size="xs" />
                  </td>
                  <td>{p.count}</td>
                  <td>{p.avgLatencyMs}ms</td>
                  <td>{p.totalTokens.toLocaleString()}</td>
                  <td>
                    <span className={`badge ${p.successRate >= 80 ? 'badge-success' : p.successRate >= 50 ? 'badge-warning' : 'badge-error'}`}>
                      {p.successRate}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Recent interactions timeline */}
      <div className="card">
        <h3 style={{ color: 'var(--text-primary)', marginBottom: '12px', fontSize: '16px' }}>
          Recent Interactions
        </h3>
        {interactions.length === 0 ? (
          <div className="empty-state" style={{ padding: '20px' }}>
            <div className="empty-icon">No data</div>
            <div>Chua co tuong tac nao duoc ghi nhan</div>
          </div>
        ) : (
          <div className="timeline">
            {interactions.slice(0, 30).map((item) => {
              const cfg = FEATURE_CONFIG[item.feature] || { icon: '', color: 'var(--color-openai)' };
              return (
                <div key={item.id} className="timeline-item">
                  <div className="timeline-content">
                    <div className="timeline-header">
                      <span className="timeline-title" style={{ color: cfg.color }}>
                        {cfg.icon} {cfg.label || item.feature}
                      </span>
                      <ProviderBadge provider={item.provider} model={item.model} size="xs" />
                      <span className="metric-chip">{item.latencyMs}ms</span>
                      <span className={`badge ${item.success ? 'badge-success' : 'badge-error'}`}>
                        {item.success ? 'OK' : 'FAIL'}
                      </span>
                      <span className="timeline-time">{formatTime(item.timestamp)}</span>
                    </div>
                    {item.inputPreview && (
                      <div style={{ fontSize: '12px', color: 'var(--text-tertiary)', marginBottom: '4px' }}>
                        Input: {item.inputPreview}
                      </div>
                    )}
                    {item.outputPreview && (
                      <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>
                        Output: {item.outputPreview}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
