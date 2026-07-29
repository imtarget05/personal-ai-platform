import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import ModelSelector from './ModelSelector';

const DEMO_GOALS = [
  { id: 1, text: 'Research intern devops positions on topcv.vn', status: 'completed', agent: 'research_agent', duration: '2.3s' },
  { id: 2, text: 'Summarize findings into email format', status: 'completed', agent: 'email_agent', duration: '1.1s' },
  { id: 3, text: 'Send email to user@email.com', status: 'running', agent: 'email_agent', duration: '0.5s' },
];

const DEMO_AGENTS = [
  { id: 'research_agent', name: 'Research Agent', status: 'idle', tasks: 12, success: 11 },
  { id: 'email_agent', name: 'Email Agent', status: 'running', tasks: 8, success: 7 },
  { id: 'summary_agent', name: 'Summary Agent', status: 'idle', tasks: 15, success: 14 },
  { id: 'code_agent', name: 'Code Agent', status: 'idle', tasks: 5, success: 5 },
];

export default function AutonomousView({ apiBase, modelConfig, setModelConfig }) {
  const [engineOn, setEngineOn] = useState(false);
  const [goals, setGoals] = useState([]);
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(false);
  const [showModelSelector, setShowModelSelector] = useState(false);
  const [toast, setToast] = useState(null);
  const { track } = useTracking();

  const showToast = (msg, type = 'info') => {
    setToast({ message: msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  const toggleEngine = async () => {
    if (engineOn) {
      setEngineOn(false);
      showToast('Autonomous engine stopped', 'info');
    } else {
      setEngineOn(true);
      setGoals(DEMO_GOALS);
      setAgents(DEMO_AGENTS);
      showToast('Autonomous engine started — monitoring for goals', 'success');
      track({ feature: 'autonomous', provider: modelConfig.provider, model: modelConfig.model, latencyMs: 0, tokens: 0, success: true, inputPreview: 'engine_start', outputPreview: 'started' });
    }
  };

  const stopAgent = (agentId) => {
    setAgents(prev => prev.map(a => a.id === agentId ? { ...a, status: 'stopped' } : a));
    showToast(`Agent ${agentId} stopped`, 'info');
  };

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '20px' }}>
        <h2 style={{ color: 'var(--color-autonomous)', margin: 0 }}>🤖 Autonomous Engine</h2>
        <div className="flex-gap" style={{ gap: '8px' }}>
          <button onClick={() => setShowModelSelector(!showModelSelector)} className="btn btn-outline btn-sm">Model</button>
          <button
            onClick={toggleEngine}
            className={`btn ${engineOn ? 'btn-error' : 'btn-success'}`}
            style={{ minWidth: '120px' }}
          >
            {engineOn ? '⏹️ Stop' : '▶️ Start'}
          </button>
        </div>
      </div>

      {showModelSelector && <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} />}

      {!engineOn ? (
        <div className="card" style={{ textAlign: 'center', padding: '40px' }}>
          <div style={{ fontSize: '48px', marginBottom: '16px' }}>💤</div>
          <h3 style={{ color: 'var(--text-secondary)', marginBottom: '8px' }}>Engine is offline</h3>
          <p style={{ color: 'var(--text-tertiary)', fontSize: '13px', marginBottom: '16px' }}>
            Start the autonomous engine to automatically generate goals, schedule agents, and execute tasks.
          </p>
          <button onClick={toggleEngine} className="btn btn-success">Start Engine</button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          {/* Running Agents */}
          <div className="card feature-autonomous">
            <div className="flex-between" style={{ marginBottom: '12px' }}>
              <h3 style={{ margin: 0, color: 'var(--text-primary)', fontSize: '16px' }}>Active Agents ({agents.filter(a => a.status === 'running').length})</h3>
              <span className={`badge ${engineOn ? 'badge-success' : 'badge-muted'}`}>{engineOn ? 'Running' : 'Stopped'}</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {agents.map((agent) => (
                <div key={agent.id} className="flex-between" style={{ padding: '8px 12px', background: 'var(--bg-tertiary)', borderRadius: '8px' }}>
                  <div>
                    <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{agent.name}</span>
                    <span style={{ fontSize: '12px', color: 'var(--text-tertiary)', marginLeft: '8px' }}>({agent.id})</span>
                  </div>
                  <div className="flex-gap" style={{ gap: '8px' }}>
                    <span className={`badge ${agent.success === agent.tasks ? 'badge-success' : 'badge-warning'}`}>
                      {agent.success}/{agent.tasks} tasks
                    </span>
                    <span className={`badge ${agent.status === 'running' ? 'badge-info' : agent.status === 'idle' ? 'badge-muted' : 'badge-error'}`}>
                      {agent.status}
                    </span>
                    {agent.status !== 'stopped' && (
                      <button onClick={() => stopAgent(agent.id)} className="btn btn-outline btn-sm" style={{ padding: '2px 8px', fontSize: '11px' }}>Stop</button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Current Goals */}
          <div className="card">
            <div className="flex-between" style={{ marginBottom: '12px' }}>
              <h3 style={{ margin: 0, color: 'var(--text-primary)', fontSize: '16px' }}>Current Goals</h3>
              <span className="badge badge-muted">{goals.filter(g => g.status === 'running').length} running</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {goals.map((goal) => (
                <div key={goal.id} style={{ padding: '12px', background: 'var(--bg-tertiary)', borderRadius: '8px' }}>
                  <div className="flex-between" style={{ marginBottom: '6px' }}>
                    <span style={{ fontWeight: 600, fontSize: '13px' }}>{goal.text}</span>
                    <span className={`badge ${goal.status === 'completed' ? 'badge-success' : goal.status === 'running' ? 'badge-info' : 'badge-muted'}`}>
                      {goal.status === 'running' ? '⏳' : goal.status === 'completed' ? '✅' : '⏸️'} {goal.status}
                    </span>
                  </div>
                  <div className="flex-gap" style={{ gap: '12px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
                    <span>Agent: {goal.agent}</span>
                    <span>Duration: {goal.duration}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Engine Stats */}
          <div className="grid grid-3">
            <div className="stat-card">
              <div className="stat-value">7</div>
              <div className="stat-label">Active Agents</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">23</div>
              <div className="stat-label">Goals Completed</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">94%</div>
              <div className="stat-label">Success Rate</div>
            </div>
          </div>
        </div>
      )}

      {toast && (
        <div className={`toast toast-${toast.type}`}>{toast.message}</div>
      )}
    </div>
  );
}
