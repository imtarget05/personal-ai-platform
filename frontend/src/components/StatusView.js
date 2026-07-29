import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { PROVIDER_INFO } from '../config/models';

export default function StatusView({ apiBase }) {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);

  const fetchStatus = async () => {
    setLoading(true);
    try {
      const res = await axios.get(`${apiBase}/api/v1/status`);
      setStatus(res.data);
    } catch (err) {
      setStatus({ error: err.message, checks: {}, status: 'error' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 10000);
    return () => clearInterval(interval);
  }, []);

  const healthColor = (ok) => ok ? 'var(--color-ollama)' : 'var(--text-error)';

  if (loading) return <div style={{ color: 'var(--text-tertiary)' }}>Loading status...</div>;

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '20px' }}>
        <h2 style={{ color: 'var(--color-status)', margin: 0 }}>System Status</h2>
        <button onClick={fetchStatus} className="btn btn-outline btn-sm">
          Refresh
        </button>
      </div>

      {status?.error && (
        <div className="error-box">Error: {status.error}</div>
      )}

      {status && !status.error && (
        <>
          {/* Overall status */}
          <div className="card" style={{ marginBottom: '20px' }}>
            <div className="flex-between">
              <div>
                <div style={{ fontSize: '14px', color: 'var(--text-tertiary)' }}>Overall Status</div>
                <div style={{ fontSize: '20px', fontWeight: 'bold', color: status.status === 'ok' ? 'var(--color-ollama)' : 'var(--text-error)' }}>
                  {status.status === 'ok' ? 'All Systems Operational' : 'Degraded'}
                </div>
              </div>
              {status.timestamp && (
                <div style={{ fontSize: '12px', color: 'var(--text-tertiary)' }}>
                  Last checked: {new Date(status.timestamp * 1000).toLocaleTimeString()}
                </div>
              )}
            </div>
          </div>

          {/* Service checks grid */}
          <div className="grid grid-3" style={{ marginBottom: '20px' }}>
            {status.checks && Object.entries(status.checks).map(([name, check]) => (
              <div key={name} className="stat-card">
                <div style={{ fontSize: '12px', color: 'var(--text-tertiary)', textTransform: 'uppercase' }}>
                  {name}
                </div>
                <div style={{
                  fontSize: '16px',
                  fontWeight: 'bold',
                  color: healthColor(check.ok),
                  marginTop: '6px',
                }}>
                  {check.ok ? 'Online' : 'Offline'}
                </div>
                {check.ok && check.latency_ms !== undefined && (
                  <div style={{ fontSize: '13px', color: 'var(--text-tertiary)', marginTop: '4px' }}>
                    {check.latency_ms}ms
                  </div>
                )}
                {!check.ok && check.error && (
                  <div style={{ fontSize: '11px', color: 'var(--text-error)', marginTop: '4px' }}>
                    {check.error}
                  </div>
                )}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
