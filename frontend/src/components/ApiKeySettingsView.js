import React, { useState, useEffect } from 'react';
import { useTracking } from '../contexts/TrackingContext';

export default function ApiKeySettingsView({ apiBase }) {
  const [items, setItems] = useState({ openai: '', openrouter: '' });
  const [saved, setSaved] = useState(false);
  const { track } = useTracking();

  useEffect(() => {
    try {
      const raw = localStorage.getItem('pap_api_keys');
      if (raw) setItems(JSON.parse(raw));
    } catch (e) {}
  }, []);

  const save = () => {
    localStorage.setItem('pap_api_keys', JSON.stringify(items));
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
    track({ feature: 'api-settings', provider: 'local', model: 'local', latencyMs: 0, tokens: 0, success: true, inputPreview: '', outputPreview: 'keys saved' });
  };

  const update = (k, v) => setItems(prev => ({ ...prev, [k]: v }));

  return (
    <div>
      <div style={{ marginBottom: '20px' }}>
        <h2 style={{ color: 'var(--color-openai)', margin: 0 }}>🔑 API Key Management</h2>
        <div style={{ color: 'var(--text-tertiary)', fontSize: '14px', marginTop: '6px' }}>
          Keys lưu tại trình duyệt, không gửi lên server ngoài trừ khi bạn gọi provider trực tiếp.
        </div>
      </div>

      <div className="card">
        <div style={{ marginBottom: '16px' }}>
          <label style={{ display: 'block', marginBottom: '8px', color: 'var(--text-tertiary)', fontSize: '14px' }}>
            🔵 OpenAI API Key
          </label>
          <input
            type="password"
            value={items.openai}
            onChange={(e) => update('openai', e.target.value)}
            placeholder="sk-..."
            className="input"
            style={{ width: '100%' }}
          />
          <div style={{ marginTop: '8px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
            Dùng cho GPT-4o, o3-mini. Key chỉ lưu local.
          </div>
        </div>

        <div style={{ marginBottom: '16px' }}>
          <label style={{ display: 'block', marginBottom: '8px', color: 'var(--text-tertiary)', fontSize: '14px' }}>
            🟣 OpenRouter API Key
          </label>
          <input
            type="password"
            value={items.openrouter}
            onChange={(e) => update('openrouter', e.target.value)}
            placeholder="sk-or-..."
            className="input"
            style={{ width: '100%' }}
          />
          <div style={{ marginTop: '8px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
            Dùng cho Claude, DeepSeek, v.v.
          </div>
        </div>

        <div className="flex-gap" style={{ gap: '10px' }}>
          <button onClick={save} className="btn btn-primary">
            {saved ? '✅ Saved' : 'Save Keys'}
          </button>
          <span className="badge badge-muted">Local only</span>
        </div>
      </div>
    </div>
  );
}
