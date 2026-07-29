import React, { useState, useEffect } from 'react';
import { useTracking } from '../contexts/TrackingContext';

export default function ChatHistoryView() {
  const { interactions, clear } = useTracking();
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');

  const chatInteractions = interactions.filter(i => i.feature === 'chat');
  const filtered = chatInteractions.filter(i => {
    if (filter === 'success') return i.success;
    if (filter === 'failed') return !i.success;
    return true;
  }).filter(i => (i.inputPreview || '').toLowerCase().includes(search.toLowerCase()));

  const clearChatHistory = () => {
    if (!confirm('Xóa toàn bộ lịch sử chat?')) return;
    const newInteractions = interactions.filter(i => i.feature !== 'chat');
    localStorage.setItem('pap_tracking_data', JSON.stringify(newInteractions));
    window.location.reload();
  };

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '20px' }}>
        <h2 style={{ margin: 0 }}>💬 Chat History</h2>
        <div className="flex-gap" style={{ gap: '8px' }}>
          <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search..." className="input" style={{ width: '200px', padding: '6px 12px' }} />
          <select value={filter} onChange={e => setFilter(e.target.value)} className="select" style={{ width: '120px', padding: '6px 12px' }}>
            <option value="all">All</option>
            <option value="success">Success</option>
            <option value="failed">Failed</option>
          </select>
          <button onClick={clearChatHistory} className="btn btn-outline btn-sm" style={{ color: 'var(--error)' }}>Clear</button>
        </div>
      </div>

      <div className="card">
        {filtered.length === 0 ? (
          <div className="empty-state"><div>No chat history</div></div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {filtered.map((item, i) => (
              <div key={item.id || i} className="result-block" style={{ marginBottom: '12px' }}>
                <div className="result-block-header">
                  <span className="result-title">🕒 {new Date(item.timestamp).toLocaleString()}</span>
                  <div className="flex-gap" style={{ gap: '8px' }}>
                    <span className={`badge ${item.success ? 'badge-success' : 'badge-error'}`}>{item.success ? 'OK' : 'FAIL'}</span>
                    <span className="metric-chip">{item.latencyMs}ms</span>
                    {item.tokens > 0 && <span className="metric-chip">{item.tokens} tok</span>}
                  </div>
                </div>
                <div style={{ marginBottom: '6px' }}>
                  <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>You:</span> {item.inputPreview}
                </div>
                {item.outputPreview && (
                  <div>
                    <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>AI:</span> {item.outputPreview}
                  </div>
                )}
                <div style={{ marginTop: '8px', fontSize: '11px', color: 'var(--text-tertiary)' }}>
                  Model: {item.provider} · {item.model}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
