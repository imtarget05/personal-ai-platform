import React, { useState, useEffect } from 'react';
import { useTracking } from '../contexts/TrackingContext';

const DEMO_SESSIONS = [
  { id: 'web', name: 'Web Chat', messages: 42, lastActive: '2025-01-15T14:30:00', provider: 'cloudflare-ai', model: '@cf/qwen/qwen2.5-7b-instruct' },
  { id: 'dev', name: 'Dev Session', messages: 18, lastActive: '2025-01-15T10:15:00', provider: 'openrouter', model: 'anthropic/claude-3.5-sonnet' },
  { id: 'research', name: 'Research Session', messages: 7, lastActive: '2025-01-14T16:45:00', provider: 'cloudflare-ai', model: '@cf/deepseek-ai/deepseek-r1-1.5b-wasm' },
];

export default function SessionsView({ apiBase }) {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedSession, setSelectedSession] = useState(null);
  const { track } = useTracking();

  useEffect(() => {
    setTimeout(() => {
      setSessions(DEMO_SESSIONS);
      setLoading(false);
    }, 300);
  }, []);

  const deleteSession = (id) => {
    if (!confirm('Delete this session? This cannot be undone.')) return;
    setSessions(prev => prev.filter(s => s.id !== id));
    track({ feature: 'sessions', provider: 'local', model: 'local', latencyMs: 0, tokens: 0, success: true, inputPreview: 'delete_session', outputPreview: id });
  };

  const clearAll = () => {
    if (!confirm('Delete ALL sessions? This cannot be undone.')) return;
    setSessions([]);
    track({ feature: 'sessions', provider: 'local', model: 'local', latencyMs: 0, tokens: 0, success: true, inputPreview: 'clear_all', outputPreview: 'all sessions deleted' });
  };

  const formatTime = (iso) => {
    const d = new Date(iso);
    const now = new Date();
    const diff = Math.floor((now - d) / 1000 / 60);
    if (diff < 60) return `${diff}m ago`;
    if (diff < 1440) return `${Math.floor(diff / 60)}h ago`;
    return d.toLocaleDateString();
  };

  if (loading) {
    return (
      <div>
        <h2 style={{ color: 'var(--color-sessions)', marginBottom: '20px' }}>🗂️ Session Manager</h2>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {[...Array(3)].map((_, i) => (
            <div key={i} className="skeleton" style={{ height: '80px', width: '100%' }} />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '20px' }}>
        <h2 style={{ color: 'var(--color-sessions)', margin: 0 }}>🗂️ Session Manager</h2>
        {sessions.length > 0 && (
          <button onClick={clearAll} className="btn btn-outline btn-sm" style={{ color: 'var(--text-error)' }}>Clear All</button>
        )}
      </div>

      <div className="card">
        <div className="flex-between" style={{ marginBottom: '12px' }}>
          <h3 style={{ margin: 0, color: 'var(--text-primary)', fontSize: '16px' }}>Active Sessions ({sessions.length})</h3>
          <span className="metric-chip">{sessions.reduce((sum, s) => sum + s.messages, 0)} total messages</span>
        </div>

        {sessions.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">🗂️</div>
            <div>No sessions yet. Start chatting to create one.</div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {sessions.map((session) => (
              <div
                key={session.id}
                className="flex-between"
                style={{
                  padding: '12px',
                  background: 'var(--bg-tertiary)',
                  borderRadius: '8px',
                  cursor: 'pointer',
                  border: selectedSession?.id === session.id ? '1px solid var(--accent)' : '1px solid transparent',
                }}
                onClick={() => setSelectedSession(session)}
              >
                <div style={{ flex: 1 }}>
                  <div className="flex-between" style={{ marginBottom: '4px' }}>
                    <span style={{ fontWeight: 600, fontSize: '14px' }}>{session.name}</span>
                    <span className="badge badge-muted" style={{ fontSize: '10px' }}>{session.id}</span>
                  </div>
                  <div className="flex-gap" style={{ gap: '8px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
                    <span>{session.messages} messages</span>
                    <span>•</span>
                    <span>{formatTime(session.lastActive)}</span>
                    <span>•</span>
                    <span>{session.provider} · {session.model.split('/').pop()}</span>
                  </div>
                </div>
                <button
                  onClick={(e) => { e.stopPropagation(); deleteSession(session.id); }}
                  className="btn btn-outline btn-sm"
                  style={{ padding: '4px 10px', fontSize: '11px', color: 'var(--text-error)' }}
                >
                  🗑️
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {selectedSession && (
        <div className="result-block" style={{ marginTop: '20px' }}>
          <div className="result-block-header">
            <span className="result-title">Session: {selectedSession.name}</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '13px' }}>
            <div><strong>ID:</strong> {selectedSession.id}</div>
            <div><strong>Provider:</strong> {selectedSession.provider}</div>
            <div><strong>Model:</strong> {selectedSession.model}</div>
            <div><strong>Messages:</strong> {selectedSession.messages}</div>
            <div><strong>Last active:</strong> {new Date(selectedSession.lastActive).toLocaleString()}</div>
            <button
              onClick={() => deleteSession(selectedSession.id)}
              className="btn btn-error btn-sm"
              style={{ alignSelf: 'flex-start', marginTop: '8px' }}
            >
              Delete Session
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
