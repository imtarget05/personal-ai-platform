import React, { useState } from 'react';
import axios from 'axios';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import ModelSelector from './ModelSelector';

export default function SummarizeView({ apiBase, modelConfig, setModelConfig }) {
  const [text, setText] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showModelSelector, setShowModelSelector] = useState(false);
  const { track } = useTracking();

  const summarize = async () => {
    if (!text.trim() || loading) return;
    setLoading(true);
    setResult(null);
    const startTime = Date.now();

    try {
      // FIX: Send `content` (not `text`) to match backend
      const res = await axios.post(`${apiBase}/api/v1/summarize`, { content: text });
      const latencyMs = Date.now() - startTime;
      setResult(res.data);
      track({
        feature: 'summarize',
        provider: modelConfig.provider,
        model: modelConfig.model,
        latencyMs,
        tokens: 0,
        success: true,
        inputPreview: text.slice(0, 100),
        outputPreview: res.data.summary?.slice(0, 100) || '',
      });
    } catch (err) {
      const latencyMs = Date.now() - startTime;
      setResult({ summary: null, error: err.response?.data?.message || err.message });
      track({
        feature: 'summarize',
        provider: modelConfig.provider,
        model: modelConfig.model,
        latencyMs,
        tokens: 0,
        success: false,
        inputPreview: text.slice(0, 100),
        outputPreview: err.message?.slice(0, 100) || '',
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '16px' }}>
        <h2 style={{ color: 'var(--color-summarize)', margin: 0 }}>Summarize</h2>
        <button onClick={() => setShowModelSelector(!showModelSelector)} className="btn btn-outline btn-sm">
          Model {showModelSelector ? '' : ''}
        </button>
      </div>

      {showModelSelector && (
        <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} />
      )}

      <div className="card feature-summarize">
        <div className="flex-gap" style={{ marginBottom: '12px' }}>
          <span className="metric-chip">
            <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
          </span>
        </div>

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste text to summarize..."
          rows={10}
          className="textarea"
        />

        <button onClick={summarize} disabled={loading || !text.trim()} className="btn btn-primary" style={{ marginTop: '12px' }}>
          {loading ? 'Summarizing...' : 'Summarize'}
        </button>
      </div>

      {result && (
        <div className="result-block feature-summarize">
          <div className="result-block-header">
            <span className="result-title">Summary</span>
            <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
          </div>
          {result.error && <div className="error-box">Error: {result.error}</div>}
          {!result.error && (
            <div className="result-block-content">
              {result.summary || JSON.stringify(result)}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
