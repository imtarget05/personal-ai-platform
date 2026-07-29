import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import ModelSelector from './ModelSelector';

export default function WorkflowView({ apiBase, modelConfig, setModelConfig }) {
  const [executions, setExecutions] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [liveNodes, setLiveNodes] = useState({});
  const [loading, setLoading] = useState(false);
  const [showModelSelector, setShowModelSelector] = useState(false);
  const [toast, setToast] = useState(null);
  const eventSourceRef = useRef(null);
  const { track } = useTracking();

  useEffect(() => () => eventSourceRef.current?.close(), []);

  const showToast = (msg, type = 'info') => {
    setToast({ message: msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  const fetchExecutions = async () => {
    try {
      const res = await axios.get(`${apiBase}/api/v1/workflows/n8n/executions`);
      setExecutions(res.data.executions || []);
    } catch (e) {
      showToast('Failed to load executions');
    }
  };

  useEffect(() => { fetchExecutions(); }, []);

  const runWorkflow = async (templateId) => {
    setLoading(true);
    const startTime = Date.now();
    try {
      const res = await axios.post(`${apiBase}/api/v1/workflows/n8n/run`, {
        plan: {
          intent: 'RESEARCH_EMAIL',
          original_request: 'Tìm intern devops đang tuyển và gửi email',
          sub_tasks: [
            { agent_name: 'research_agent', prompt: 'Tìm kiếm vị trí intern devops trên topcv.vn, itviec.com' },
            { agent_name: 'email_agent', prompt: 'Tóm tắt và gửi email cho user@email.com' },
          ],
        },
        template_id: templateId,
      });
      const execId = res.data.execution_id;
      setSelectedId(execId);
      setLiveNodes({});
      startStream(execId);
      track({ feature: 'workflow', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - startTime, tokens: 0, success: true, inputPreview: templateId, outputPreview: `Execution ${execId} started` });
    } catch (e) {
      showToast('Workflow failed: ' + (e.response?.data?.detail || e.message));
      track({ feature: 'workflow', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - startTime, tokens: 0, success: false, inputPreview: templateId, outputPreview: e.message });
    } finally {
      setLoading(false);
    }
  };

  const startStream = (execId) => {
    if (eventSourceRef.current) eventSourceRef.current.close();
    const es = new EventSource(`${apiBase}/api/v1/workflows/n8n/stream/${execId}`);
    eventSourceRef.current = es;
    es.onmessage = (e) => {
      try {
        const event = JSON.parse(e.data);
        if (event.type === 'node_update') {
          setLiveNodes((prev) => ({ ...prev, [event.node_id]: { status: event.status, duration: event.duration } }));
        }
        if (event.type === 'final') {
          showToast('Workflow completed!', 'success');
        }
        if (event.type === 'error') {
          showToast(event.error || 'Workflow error');
        }
      } catch (_) {}
    };
  };

  const getNodeStatus = (nodeName, status) => {
    const s = liveNodes[nodeName]?.status || status;
    const icon = s === 'success' ? '✅' : s === 'error' ? '❌' : s === 'running' ? '⏳' : '⏸️';
    return `${icon} ${nodeName}`;
  };

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '16px' }}>
        <h2 style={{ color: 'var(--color-video)', margin: 0 }}>Workflows</h2>
        <div className="flex-gap" style={{ gap: '8px' }}>
          <button onClick={() => setShowModelSelector(!showModelSelector)} className="btn btn-outline btn-sm">Model</button>
          <button onClick={fetchExecutions} className="btn btn-outline btn-sm">Refresh</button>
        </div>
      </div>

      {showModelSelector && <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} />}

      <div className="grid grid-2" style={{ marginBottom: '20px' }}>
        <div className="card feature-video" style={{ cursor: 'pointer' }} onClick={() => runWorkflow('research_email')}>
          <div className="flex-gap" style={{ gap: '8px', marginBottom: '8px' }}><ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" /><span className="badge badge-muted">🔗 n8n</span></div>
          <h3 style={{ color: 'var(--color-video)', margin: '0 0 4px' }}>Research & Email</h3>
          <p style={{ color: 'var(--text-tertiary)', fontSize: '13px', margin: 0 }}>Tìm kiếm → tóm tắt → gửi email</p>
        </div>
        <div className="card feature-video" style={{ cursor: 'pointer' }} onClick={() => runWorkflow('research_slack')}>
          <div className="flex-gap" style={{ gap: '8px', marginBottom: '8px' }}><ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" /><span className="badge badge-muted">🔗 n8n</span></div>
          <h3 style={{ color: 'var(--color-video)', margin: '0 0 4px' }}>Research & Slack</h3>
          <p style={{ color: 'var(--text-tertiary)', fontSize: '13px', margin: 0 }}>Tìm kiếm → tóm tắt → gửi Slack</p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="flex-between" style={{ marginBottom: '12px' }}>
          <h3 style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '14px' }}>Executions ({executions.length})</h3>
          {loading && <span className="metric-chip">Running...</span>}
        </div>
        {executions.length === 0 ? (
          <div className="empty-state"><div className="empty-icon">📋</div><div>No executions yet. Run a workflow above.</div></div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {executions.map((ex) => (
              <div key={ex.execution_id} className="flex-between" style={{ padding: '8px 12px', background: 'var(--bg-tertiary)', borderRadius: '8px', cursor: 'pointer' }} onClick={() => { setSelectedId(ex.execution_id); startStream(ex.execution_id); }}>
                <div>
                  <span style={{ fontSize: '13px', fontWeight: 600 }}>{ex.execution_id}</span>
                  <span className={`badge badge-${ex.status === 'success' ? 'success' : ex.status === 'error' ? 'error' : 'muted'}`} style={{ marginLeft: '8px', fontSize: '11px' }}>{ex.status}</span>
                </div>
                <span style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>{ex.template_id}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {selectedId && (
        <div className="result-block feature-video">
          <div className="result-block-header">
            <span className="result-title">Execution: {selectedId}</span>
            <a href="http://localhost:5678" target="_blank" rel="noopener noreferrer" style={{ color: 'var(--color-video)', fontSize: '13px' }}>n8n Dashboard ↗</a>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '13px' }}>
            <div>🔍 <strong>Research:</strong> {getNodeStatus('web_search', 'pending')}</div>
            <div>🤖 <strong>AI Summarize:</strong> {getNodeStatus('ai_callback', 'pending')}</div>
            <div>📧 <strong>Send Email:</strong> {getNodeStatus('send_email', 'pending')}</div>
          </div>
        </div>
      )}

      {toast && (
        <div className="toast" style={{ position: 'fixed', right: '16px', bottom: '16px', background: toast.type === 'success' ? 'var(--success)' : 'var(--error)', color: 'white', padding: '10px 14px', borderRadius: '10px', zIndex: 9999 }}>{toast.message}</div>
      )}
    </div>
  );
}
