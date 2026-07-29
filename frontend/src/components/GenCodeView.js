import React, { useState } from 'react';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import ModelSelector from './ModelSelector';

export default function GenCodeView({ apiBase, modelConfig, setModelConfig }) {
  const [prompt, setPrompt] = useState('');
  const [language, setLanguage] = useState('javascript');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showModelSelector, setShowModelSelector] = useState(false);
  const [copied, setCopied] = useState(false);
  const { track } = useTracking();

  const examples = [
    'Generate a React login form with validation',
    'Write a REST API endpoint for user auth in Node.js',
    'Create a Python FastAPI CRUD for Task model',
    'Generate a responsive navbar with Tailwind CSS',
    'Write unit tests for a shopping cart function',
  ];

  const generate = async () => {
    if (!prompt.trim() || loading) return;
    setLoading(true);
    setResult(null);
    const startTime = Date.now();
    try {
      const res = await axios.post(`${apiBase}/api/v1/gen-code`, {
        prompt,
        language,
        provider: modelConfig.provider,
        model: modelConfig.model,
      });
      setResult(res.data);
      track({ feature: 'gen-code', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - startTime, tokens: res.data.usage?.total_tokens || 0, success: true, inputPreview: prompt.slice(0, 100), outputPreview: (res.data.code || res.data.content || '').slice(0, 100) });
    } catch (err) {
      const latencyMs = Date.now() - startTime;
      setResult({ error: err.response?.data?.message || err.message, code: '', content: '' });
      track({ feature: 'gen-code', provider: modelConfig.provider, model: modelConfig.model, latencyMs, tokens: 0, success: false, inputPreview: prompt.slice(0, 100), outputPreview: err.message?.slice(0, 100) || '' });
    } finally { setLoading(false); }
  };

  const copy = async () => {
    const text = result?.code || result?.content || '';
    if (!text) return;
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const codeText = result?.code || result?.content || '';

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '16px' }}>
        <h2 style={{ color: 'var(--color-execute)', margin: 0 }}>Gen Code</h2>
        <div className="flex-gap" style={{ gap: '8px' }}>
          <button onClick={() => setShowModelSelector(!showModelSelector)} className="btn btn-outline btn-sm">
            Model {showModelSelector ? '▼' : '▶'}
          </button>
        </div>
      </div>

      {showModelSelector && (
        <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} />
      )}

      <div className="card feature-execute">
        <div className="flex-gap" style={{ marginBottom: '12px' }}>
          <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
          <span className="badge badge-muted">Mode: Gen Code</span>
        </div>

        <label style={{ display: 'block', marginBottom: '8px', color: 'var(--text-tertiary)', fontSize: '14px' }}>
          Describe what you want to build
        </label>
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="e.g. Generate a React login form..."
          rows={5}
          className="textarea"
        />

        <div className="flex-gap" style={{ marginTop: '12px', gap: '10px' }}>
          <select value={language} onChange={(e) => setLanguage(e.target.value)} className="select">
            <option value="javascript">JavaScript</option>
            <option value="typescript">TypeScript</option>
            <option value="python">Python</option>
            <option value="java">Java</option>
            <option value="go">Go</option>
            <option value="rust">Rust</option>
          </select>
          <button onClick={generate} disabled={loading || !prompt.trim()} className="btn btn-primary">
            {loading ? 'Generating...' : 'Generate Code'}
          </button>
        </div>

        <div style={{ marginTop: '16px' }}>
          <div style={{ color: 'var(--text-tertiary)', fontSize: '12px', marginBottom: '8px' }}>Quick examples:</div>
          <div className="flex-wrap">
            {examples.map((ex) => (
              <button key={ex} onClick={() => setPrompt(ex)} className="btn btn-sm btn-outline">{ex}</button>
            ))}
          </div>
        </div>
      </div>

      {result && (
        <div className="result-block feature-execute">
          <div className="result-block-header">
            <span className="result-title">Result</span>
            <div className="flex-gap" style={{ gap: '10px' }}>
              {result.latencyMs !== undefined && <span className="metric-chip">{result.latencyMs}ms</span>}
              {result.usage && <span className="metric-chip">tokens: {result.usage.total_tokens || result.usage.prompt_tokens + result.usage.completion_tokens}</span>}
              {codeText && (
                <button onClick={copy} className="btn btn-outline btn-sm">
                  {copied ? 'Copied' : 'Copy'}
                </button>
              )}
            </div>
          </div>

          {result.error && <div className="error-box">Error: {result.error}</div>}

          {codeText && (
            <div className="result-block pre">
              <ReactMarkdown>{'```' + language + '\n' + codeText + '\n```'}</ReactMarkdown>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
