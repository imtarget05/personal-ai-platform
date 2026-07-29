import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import ModelSelector from './ModelSelector';

export default function VideoView({ apiBase, modelConfig, setModelConfig }) {
  const [topic, setTopic] = useState('');
  const [duration, setDuration] = useState(60);
  const [style, setStyle] = useState('explainer');
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showModelSelector, setShowModelSelector] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);
  const { track } = useTracking();

  const createVideo = async () => {
    if (!topic.trim() || loading) return;
    setLoading(true);
    setJob(null);
    setPreviewOpen(false);
    const startTime = Date.now();

    try {
      const res = await axios.post(`${apiBase}/api/v1/video/create`, {
        topic, duration, style, language: 'en', voice: 'default',
      });
      setJob(res.data);
      track({
        feature: 'video',
        provider: modelConfig.provider,
        model: modelConfig.model,
        latencyMs: Date.now() - startTime,
        tokens: 0,
        success: true,
        inputPreview: topic.slice(0, 100),
        outputPreview: `Job ${res.data.jobId} created`,
      });
    } catch (err) {
      const errorMsg = err.response?.data?.message || err.message;
      setJob({ status: 'error', error: errorMsg, jobId: '' });
      track({
        feature: 'video',
        provider: modelConfig.provider,
        model: modelConfig.model,
        latencyMs: Date.now() - startTime,
        tokens: 0,
        success: false,
        inputPreview: topic.slice(0, 100),
        outputPreview: errorMsg.slice(0, 100),
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!job?.jobId) return;
    if (job.status === 'COMPLETED' || job.status === 'FAILED' || job.status === 'error') return;
    const interval = setInterval(async () => {
      try {
        const res = await axios.get(`${apiBase}/api/v1/video/jobs/${job.jobId}`);
        setJob(res.data);
        if (res.data.status === 'COMPLETED' || res.data.status === 'FAILED') {
          clearInterval(interval);
          if (res.data.status === 'COMPLETED') track({
            feature: 'video', provider: modelConfig.provider, model: modelConfig.model, latencyMs: 0, tokens: 0, success: true,
            inputPreview: topic.slice(0, 100), outputPreview: 'Video ready',
          });
        }
      } catch (err) {
        console.error('Status check failed:', err);
        clearInterval(interval);
      }
    }, 2000);
    return () => clearInterval(interval);
  }, [job?.jobId]);

  const isProcessing = job && job.status !== 'COMPLETED' && job.status !== 'FAILED' && job.status !== 'error';
  const progress = Math.min(100, Math.max(0, job?.progress || 0));

  const stageLabel = (s) => {
    if (!s) return 'Pending';
    const map = { init:'Initializing', script:'Writing script', audio:'Generating audio', render:'Rendering', done:'Done', unknown:'Queued' };
    return map[s] || s;
  };

  const getProgressColor = (status) => {
    if (status === 'COMPLETED') return 'var(--color-ollama)';
    if (status === 'FAILED' || status === 'error') return 'var(--text-error)';
    if (status === 'processing') return 'var(--color-video)';
    return 'var(--color-openai)';
  };

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '16px' }}>
        <h2 style={{ color: 'var(--color-video)', margin: 0 }}>Create Video</h2>
        <button onClick={() => setShowModelSelector(!showModelSelector)} className="btn btn-outline btn-sm">
          Model {showModelSelector ? '▼' : '▶'}
        </button>
      </div>

      {showModelSelector && (
        <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} />
      )}

      <div className="card feature-video">
        <div className="flex-gap" style={{ marginBottom: '12px' }}>
          <span className="metric-chip">
            <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
          </span>
          <span className="badge badge-muted">Style: {style}</span>
          <span className="badge badge-muted">Duration: {duration}s</span>
        </div>

        <label style={{ display: 'block', marginBottom: '8px', color: 'var(--text-tertiary)', fontSize: '14px' }}>
          Topic
        </label>
        <input
          type="text"
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          placeholder="e.g. REST API Explained"
          className="input"
        />

        <div style={{ marginTop: '16px', marginBottom: '16px' }}>
          <label style={{ display: 'block', marginBottom: '8px', color: 'var(--text-tertiary)', fontSize: '14px' }}>
            Duration: {duration}s
          </label>
          <input
            type="range"
            min="30" max="300" step="15"
            value={duration}
            onChange={(e) => setDuration(Number(e.target.value))}
            style={{ width: '100%' }}
          />
          <div className="flex-between" style={{ marginTop: '4px' }}>
            <span style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>30s</span>
            <span style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>300s</span>
          </div>
        </div>

        <div style={{ marginBottom: '16px' }}>
          <label style={{ display: 'block', marginBottom: '8px', color: 'var(--text-tertiary)', fontSize: '14px' }}>
            Style
          </label>
          <select value={style} onChange={(e) => setStyle(e.target.value)} className="select">
            <option value="explainer">Explainer</option>
            <option value="tutorial">Tutorial</option>
            <option value="presentation">Presentation</option>
          </select>
        </div>

        <button onClick={createVideo} disabled={loading || !topic.trim()} className="btn btn-primary">
          {loading ? 'Creating...' : 'Create Video'}
        </button>
      </div>

      {job && (
        <div className="result-block feature-video">
          <div className="result-block-header">
            <span className="result-title">
              <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
            </span>
            <div className="flex-gap" style={{ gap: '8px' }}>
              <span className="badge" style={{
                backgroundColor: 'rgba(139, 92, 246, 0.15)',
                color: 'var(--color-video)',
                border: '1px solid rgba(139, 92, 246, 0.35)',
              }}>{job.status}</span>
              <span className="badge badge-muted">{stageLabel(job.stage)}</span>
            </div>
          </div>

          {job.jobId && (
            <div style={{ fontSize: '13px', color: 'var(--text-tertiary)', marginBottom: '10px' }}>
              Job ID: <span style={{ color: 'var(--color-openrouter)' }}>{job.jobId}</span>
            </div>
          )}

          {isProcessing && (
            <div style={{ marginTop: '8px' }}>
              <div className="progress-bar" style={{ height: '10px', borderRadius: '6px', background: 'rgba(148,163,184,0.15)' }}>
                <div className="progress-fill" style={{
                  width: `${progress}%`,
                  backgroundColor: getProgressColor(job.status),
                  borderRadius: '6px',
                }} />
              </div>
              <div style={{ marginTop: '8px', fontSize: '13px', color: 'var(--text-secondary)' }}>
                Processing... {progress}%
              </div>
            </div>
          )}

          {job.status === 'COMPLETED' && (
            <div className="flex-gap" style={{ marginTop: '14px', gap: '10px' }}>
              <a
                href={job.outputUrl || `${apiBase}/api/v1/video/demo.mp4`}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn-success btn-sm"
                onClick={() => setPreviewOpen(!previewOpen)}
              >
                ▶ Watch Video
              </a>
              <a
                href={job.outputUrl || `${apiBase}/api/v1/video/demo.mp4`}
                download
                className="btn btn-outline btn-sm"
              >
                ⬇ Download
              </a>
              {previewOpen && (
                <div className="card" style={{ marginTop: '14px', background: 'rgba(0,0,0,0.3)' }}>
                  <div style={{ color: 'var(--text-tertiary)', fontSize: '13px', marginBottom: '8px' }}>Demo preview</div>
                  <div style={{ color: 'var(--text-secondary)' }}>Video is ready at: <span style={{ color: 'var(--color-openrouter)' }}>{job.outputUrl || `${apiBase}/api/v1/video/demo.mp4`}</span></div>
                  <div style={{ color: 'var(--text-tertiary)', fontSize: '12px', marginTop: '8px' }}>Open the Watch/Download button to view or save the generated video.</div>
                </div>
              )}
            </div>
          )}

          {job.status === 'FAILED' && (
            <div className="error-box" style={{ marginTop: '12px' }}>
              Processing failed
            </div>
          )}
        </div>
      )}
    </div>
  );
}
