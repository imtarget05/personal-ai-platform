import React, { useState, useEffect } from 'react';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';

const DEMO_AGENTS = [
  { id: 'research_agent', name: 'Research Agent', description: 'Web search, scraping, fact-checking', status: 'online', tasks: 127, success: 121, avgLatency: 2340, color: 'var(--color-search)' },
  { id: 'email_agent', name: 'Email Agent', description: 'Email composition, sending, templates', status: 'online', tasks: 89, success: 84, avgLatency: 1100, color: 'var(--color-execute)' },
  { id: 'summary_agent', name: 'Summary Agent', description: 'Text summarization, key extraction', status: 'online', tasks: 156, success: 148, avgLatency: 890, color: 'var(--color-summarize)' },
  { id: 'code_agent', name: 'Code Agent', description: 'Code generation, debugging, refactoring', status: 'online', tasks: 203, success: 189, avgLatency: 3400, color: 'var(--color-execute)' },
  { id: 'video_agent', name: 'Video Agent', description: 'Video creation, script writing', status: 'offline', tasks: 45, success: 38, avgLatency: 8900, color: 'var(--color-video)' },
  { id: 'rag_agent', name: 'RAG Agent', description: 'Knowledge base Q&A, retrieval', status: 'online', tasks: 312, success: 298, avgLatency: 1500, color: 'var(--color-knowledge)' },
];

export default function AgentDashboard({ apiBase, modelConfig }) {
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedAgent, setSelectedAgent] = useState(null);
  const { track } = useTracking();

  useEffect(() => {
    setTimeout(() => {
      setAgents(DEMO_AGENTS);
      setLoading(false);
    }, 500);
  }, []);

  const totalTasks = agents.reduce((sum, a) => sum + a.tasks, 0);
  const totalSuccess = agents.reduce((sum, a) => sum + a.success, 0);
  const overallSuccess = totalTasks > 0 ? Math.round((totalSuccess / totalTasks) * 100) : 0;

  if (loading) {
    return (
      <div>
        <h2 style={{ color: 'var(--color-agents)', marginBottom: '20px' }}>🧠 Agent Dashboard</h2>
        <div className="grid grid-2">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="skeleton" style={{ height: '140px', width: '100%' }} />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '20px' }}>
        <h2 style={{ color: 'var(--color-agents)', margin: 0 }}>🧠 Agent Dashboard</h2>
        <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
      </div>

      {/* Summary stats */}
      <div className="stats-grid" style={{ marginBottom: '20px' }}>
        <div className="stat-card">
          <div className="stat-value">{agents.length}</div>
          <div className="stat-label">Total Agents</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{totalTasks}</div>
          <div className="stat-label">Total Tasks</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{overallSuccess}%</div>
          <div className="stat-label">Success Rate</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{agents.filter(a => a.status === 'online').length}</div>
          <div className="stat-label">Online Now</div>
        </div>
      </div>

      {/* Agent grid */}
      <div className="grid grid-2">
        {agents.map((agent) => (
          <div key={agent.id} className="card" style={{ borderLeft: `3px solid ${agent.color}` }}>
            <div className="flex-between" style={{ marginBottom: '12px' }}>
              <div>
                <h3 style={{ margin: 0, color: 'var(--text-primary)', fontSize: '16px' }}>{agent.name}</h3>
                <div style={{ fontSize: '12px', color: 'var(--text-tertiary)', marginTop: '2px' }}>{agent.id}</div>
              </div>
              <span className={`badge ${agent.status === 'online' ? 'badge-success' : 'badge-error'}`}>
                {agent.status === 'online' ? '● online' : '● offline'}
              </span>
            </div>
            <p style={{ color: 'var(--text-tertiary)', fontSize: '13px', marginBottom: '12px' }}>{agent.description}</p>
            <div className="grid grid-2" style={{ gap: '8px' }}>
              <div style={{ textAlign: 'center', padding: '8px', background: 'var(--bg-tertiary)', borderRadius: '6px' }}>
                <div style={{ fontSize: '18px', fontWeight: 700, color: 'var(--text-primary)' }}>{agent.tasks}</div>
                <div style={{ fontSize: '11px', color: 'var(--text-tertiary)' }}>Tasks</div>
              </div>
              <div style={{ textAlign: 'center', padding: '8px', background: 'var(--bg-tertiary)', borderRadius: '6px' }}>
                <div style={{ fontSize: '18px', fontWeight: 700, color: 'var(--success)' }}>{Math.round((agent.success / agent.tasks) * 100)}%</div>
                <div style={{ fontSize: '11px', color: 'var(--text-tertiary)' }}>Success</div>
              </div>
            </div>
            <div style={{ marginTop: '8px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
              Avg latency: {agent.avgLatency}ms
            </div>
            <button
              onClick={() => setSelectedAgent(agent)}
              className="btn btn-outline btn-sm"
              style={{ marginTop: '8px', width: '100%' }}
            >
              View Details
            </button>
          </div>
        ))}
      </div>

      {selectedAgent && (
        <div className="result-block" style={{ marginTop: '20px' }}>
          <div className="result-block-header">
            <span className="result-title">{selectedAgent.name} — Details</span>
            <button onClick={() => setSelectedAgent(null)} className="btn btn-outline btn-sm">✕</button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '13px' }}>
            <div><strong>ID:</strong> {selectedAgent.id}</div>
            <div><strong>Description:</strong> {selectedAgent.description}</div>
            <div><strong>Status:</strong> {selectedAgent.status}</div>
            <div><strong>Tasks completed:</strong> {selectedAgent.success} / {selectedAgent.tasks}</div>
            <div><strong>Avg latency:</strong> {selectedAgent.avgLatency}ms</div>
          </div>
        </div>
      )}
    </div>
  );
}
