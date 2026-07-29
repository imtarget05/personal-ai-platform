import React from 'react';
import { PROVIDER_MODELS, PROVIDER_INFO, PROVIDER_LIST } from '../config/models';

export default function ModelSelector({ provider, model, onChange, compact = false }) {
  const providers = PROVIDER_LIST || ['cloudflare-ai'];
  const currentProvider = provider || 'cloudflare-ai';
  const models = PROVIDER_MODELS[currentProvider] || [];
  const info = PROVIDER_INFO[currentProvider] || PROVIDER_INFO['cloudflare-ai'];

  const handleProviderChange = (nextProvider) => {
    const nextModel = PROVIDER_DEFAULT_MODELS?.[nextProvider] || model;
    const next = { provider: nextProvider, model: nextModel };
    onChange(next);
  };

  const handleModelChange = (nextModel) => {
    onChange({ provider: currentProvider, model: nextModel });
  };

  if (compact) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
        <select value={currentProvider} onChange={(e) => handleProviderChange(e.target.value)} className="select" style={{ fontSize: '12px', padding: '6px 8px' }}>
          {providers.map((p) => (
            <option key={p} value={p}>{(PROVIDER_INFO[p]?.icon || '')} {PROVIDER_LABELS[p] || p}</option>
          ))}
        </select>
        <select value={model || ''} onChange={(e) => handleModelChange(e.target.value)} className="select" style={{ fontSize: '12px', padding: '6px 8px' }}>
          {models.map((m) => (
            <option key={m.value} value={m.value}>{m.label} ({m.size})</option>
          ))}
        </select>
      </div>
    );
  }

  return (
    <div className="card" style={{ padding: '16px', marginBottom: '16px' }}>
      <div className="flex-between" style={{ marginBottom: '12px' }}>
        <span style={{ fontSize: '13px', color: 'var(--text-tertiary)', fontWeight: 600 }}>
          Multi-Provider Model Selection
        </span>
        <span className={`badge badge-${info.colorClass}`}>
          {info.icon} {info.label}
        </span>
      </div>

      <div className="input-group" style={{ gap: '12px' }}>
        <div>
          <div className="model-selector-label">Provider</div>
          <select value={currentProvider} onChange={(e) => handleProviderChange(e.target.value)} className="select">
            {providers.map((p) => (
              <option key={p} value={p}>{(PROVIDER_INFO[p]?.icon || '')} {PROVIDER_LABELS[p] || p}</option>
            ))}
          </select>
        </div>
        <div>
          <div className="model-selector-label">Model</div>
          <select value={model || ''} onChange={(e) => handleModelChange(e.target.value)} className="select">
            {models.map((m) => (
              <option key={m.value} value={m.value}>{m.label} ({m.size})</option>
            ))}
          </select>
        </div>
      </div>

      <div style={{ marginTop: '8px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
        {info.description} · Latency: {info.latency} · Quality: {info.quality}
      </div>
    </div>
  );
}
