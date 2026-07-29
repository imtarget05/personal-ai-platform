import React, { useState } from 'react';
import axios from 'axios';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import ModelSelector from './ModelSelector';

export default function ExecuteView({ apiBase, modelConfig, setModelConfig }) {
  const [task, setTask] = useState('');
  const [language, setLanguage] = useState('python');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showModelSelector, setShowModelSelector] = useState(false);
  const { track } = useTracking();

  const execute = async () => {
    if (!task.trim() || loading) return;
    setLoading(true);
    setResult(null);
    const startTime = Date.now();

    try {
      const res = await axios.post(`${apiBase}/api/v1/execute`, {
        task, language, directory: null, parameters: {},
      });
      const latencyMs = Date.now() - startTime;
      const data = res.data;
      setResult({
        ...data,
        success: data.success,
        output: data.output || '',
        error: data.error || '',
        executionTimeMs: data.executionTimeMs || latencyMs,
        requestId: data.requestId || '',
        status: data.status || '',
      });
      track({
        feature: 'execute',
        provider: modelConfig.provider,
        model: modelConfig.model,
        latencyMs,
        tokens: 0,
        success: data.success,
        inputPreview: task.slice(0, 100),
        outputPreview: data.output?.slice(0, 100) || '',
      });
    } catch (err) {
      const latencyMs = Date.now() - startTime;
      setResult({
        success: false,
        error: err.response?.data?.message || err.message,
        output: '',
        executionTimeMs: latencyMs,
        status: 'error',
      });
      track({
        feature: 'execute',
        provider: modelConfig.provider,
        model: modelConfig.model,
        latencyMs,
        tokens: 0,
        success: false,
        inputPreview: task.slice(0, 100),
        outputPreview: err.message?.slice(0, 100) || '',
      });
    } finally {
      setLoading(false);
    }
  };

  const examples = [
    'Explain this project structure',
    'Fix the login API bug',
    'Generate CRUD for User model',
    'Write unit tests for the controller',
    'Generate Dockerfile for this project',
  ];

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '16px' }}>
        <h2 style={{ color: 'var(--color-execute)', margin: 0 }}>Execute Code</h2>
        <button onClick={() => setShowModelSelector(!showModelSelector)} className="btn btn-outline btn-sm">
          Model {showModelSelector ? '' : ''}
        </button>
      </div>

      {showModelSelector && (
        <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} />
      )}

      <div className="card feature-execute">
        <div className="flex-gap" style={{ marginBottom: '12px' }}>
          <span className="metric-chip">
            <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
          </span>
        </div>

        <label style={{ display: 'block', marginBottom: '8px', color: 'var(--text-tertiary)', fontSize: '14px' }}>
          Task Description
        </label>
        <textarea
          value={task}
          onChange={(e) => setTask(e.target.value)}
          placeholder="Describe what you want the AI to do..."
          rows={5}
          className="textarea"
        />

        <div className="flex-gap" style={{ marginTop: '12px', gap: '10px' }}>
          <select value={language} onChange={(e) => setLanguage(e.target.value)} className="select">
            <option value="python">Python</option>
            <option value="javascript">JavaScript</option>
            <option value="bash">Bash</option>
            <option value="java">Java</option>
            <option value="go">Go</option>
          </select>
          <button onClick={execute} disabled={loading || !task.trim()} className="btn btn-success">
            {loading ? 'Executing...' : 'Execute'}
          </button>
        </div>

        <div style={{ marginTop: '16px' }}>
          <div style={{ color: 'var(--text-tertiary)', fontSize: '12px', marginBottom: '8px' }}>Quick examples:</div>
          <div className="flex-wrap">
            {examples.map((ex) => (
              <button key={ex} onClick={() => setTask(ex)} className="btn btn-sm btn-outline">
                {ex}
              </button>
            ))}
          </div>
        </div>
      </div>

      {result && (
        <div className="result-block">
          <div className="result-block-header">
            <span className="result-title">
              <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
            </span>
            <div className="flex-gap" style={{ gap: '12px' }}>
              <span className={`badge ${result.success ? 'badge-success' : 'badge-error'}`}>
                {result.success ? 'SUCCESS' : 'FAILED'}
              </span>
              <span className="metric-chip">{result.executionTimeMs}ms</span>
              <span className="metric-chip">#{result.requestId}</span>
            </div>
          </div>
          {result.output && (
            <pre className="result-block pre">{result.output}</pre>
          )}
          {result.error && (
            <pre className="result-block pre error">{result.error}</pre>
          )}
        </div>
      )}
    </div>
  );
}
