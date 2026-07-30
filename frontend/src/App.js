import React, { useState, useCallback, useEffect } from 'react';
import ChatView from './components/ChatView';
import ExecuteView from './components/ExecuteView';
import VideoView from './components/VideoView';
import SearchView from './components/SearchView';
import SummarizeView from './components/SummarizeView';
import ProvidersView from './components/ProvidersView';
import StatusView from './components/StatusView';
import AnalyticsView from './components/AnalyticsView';
import ChatHistoryView from './components/ChatHistoryView';
import ModelSelector from './components/ModelSelector';
import ApiKeySettingsView from './components/ApiKeySettingsView';
import GenCodeView from './components/GenCodeView';
import WorkflowView from './components/WorkflowView';
import LoginView from './components/LoginView';
import AutonomousView from './components/AutonomousView';
import AgentDashboard from './components/AgentDashboard';
import KnowledgeView from './components/KnowledgeView';
import SessionsView from './components/SessionsView';
import { TrackingProvider } from './contexts/TrackingContext';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { FEATURE_CONFIG, PROVIDER_INFO } from './config/models';
import './styles.css';

const API_BASE = process.env.REACT_APP_API_URL || 'https://personal-ai-platform-api.mainguyenbinhtan2005.workers.dev';

const navSections = [
  { title: 'AI Features', items: [
    { id: 'chat', label: 'Chat', icon: '💬' },
    { id: 'gen-code', label: 'Gen Code', icon: '🛠️' },
    { id: 'workflows', label: 'Workflows', icon: '🔧' },
    { id: 'execute', label: 'Execute Code', icon: '⚡' },
    { id: 'video', label: 'Create Video', icon: '🎬' },
    { id: 'search', label: 'Search', icon: '🔍' },
    { id: 'summarize', label: 'Summarize', icon: '📝' },
    { id: 'autonomous', label: 'Autonomous Engine', icon: '🤖' },
    { id: 'agents', label: 'Agent Dashboard', icon: '🧠' },
  ]},
  { title: 'Tools', items: [
    { id: 'history', label: 'Chat History', icon: '📜' },
    { id: 'knowledge', label: 'Knowledge Base', icon: '📚' },
    { id: 'sessions', label: 'Sessions', icon: '🗂️' },
    { id: 'api-settings', label: 'API Keys', icon: '🔑' },
    { id: 'providers', label: 'Providers', icon: '🔌' },
    { id: 'status', label: 'System Status', icon: '📊' },
  ]},
  { title: 'Analytics', items: [
    { id: 'analytics', label: 'Analytics', icon: '📈' },
  ]},
];

function AppInner() {
  const { user, logout } = useAuth();
  const [activeView, setActiveView] = useState('chat');
  const [modelConfig, setModelConfigRaw] = useState(() => {
    try {
      const saved = localStorage.getItem('pap_model_config');
      if (saved) return JSON.parse(saved);
    } catch (e) {}
    return { provider: 'cloudflare-ai', model: '@cf/meta/llama-3.2-1b-instruct' };
  });
  const setModelConfig = useCallback((next) => {
    setModelConfigRaw(prev => {
      const merged = { ...prev, ...(typeof next === 'function' ? next(prev) : next) };
      localStorage.setItem('pap_model_config', JSON.stringify(merged));
      return merged;
    });
  }, []);
  const activeFeature = FEATURE_CONFIG[activeView] || FEATURE_CONFIG.chat;
  const providerInfo = PROVIDER_INFO[modelConfig.provider] || PROVIDER_INFO['cloudflare-ai'];

    const renderView = () => {
    const props = { apiBase: API_BASE, modelConfig, setModelConfig };
    switch (activeView) {
      case 'chat': return <ChatView {...props} />;
      case 'gen-code': return <GenCodeView {...props} />;
      case 'workflows': return <WorkflowView {...props} />;
      case 'execute': return <ExecuteView {...props} />;
      case 'video': return <VideoView {...props} />;
      case 'search': return <SearchView {...props} />;
      case 'summarize': return <SummarizeView {...props} />;
      case 'autonomous': return <AutonomousView {...props} />;
      case 'agents': return <AgentDashboard {...props} />;
      case 'history': return <ChatHistoryView />;
      case 'knowledge': return <KnowledgeView {...props} />;
      case 'sessions': return <SessionsView {...props} />;
      case 'api-settings': return <ApiKeySettingsView {...props} />;
      case 'providers': return <ProvidersView {...props} />;
      case 'status': return <StatusView {...props} />;
      case 'analytics': return <AnalyticsView />;
      default: return <ChatView {...props} />;
    }
  };

  if (!user) {
    return (
      <div className="auth-page">
        <LoginView />
      </div>
    );
  }

  return (
    <div className="app-container">
      <div className="sidebar">
        <div className="logo flex-gap" style={{ gap: '8px' }}>
          <span>🌐</span>
          <span>Personal AI Cloud</span>
        </div>
        <div className="nav-section">
          <div className="nav-section-title">Account</div>
          <div className="nav-item" onClick={logout} style={{ color: 'var(--error)' }}>
            <span className="nav-icon">🚪</span>
            <span>Logout</span>
          </div>
          <div style={{ padding: '6px 12px', fontSize: '12px', color: 'var(--text-tertiary)' }}>
            👤 {user.username}
          </div>
        </div>
        <div className="divider" style={{ margin: '16px 0' }} />
        {navSections.map((section) => (
          <div key={section.title} className="nav-section">
            <div className="nav-section-title">{section.title}</div>
            {section.items.map((item) => (
              <div key={item.id} className={`nav-item ${activeView === item.id ? 'active' : ''}`}
                onClick={() => setActiveView(item.id)}>
                <span className="nav-icon">{item.icon}</span>
                <span>{item.label}</span>
              </div>
            ))}
          </div>
        ))}
        <div className="divider" style={{ margin: '16px 0' }} />
        <div style={{ padding: '0 20px' }}>
          <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} compact={true} />
        </div>
        <div className="divider" style={{ margin: '16px 0' }} />
        <div style={{ padding: '0 20px', fontSize: '11px', color: 'var(--text-tertiary)', textAlign: 'center' }}>
          ☁️ 100% Cloudflare · Workers AI v2
        </div>
      </div>
      <div className="main-content">
        <div className="page-header">
          <span className="page-icon">{activeFeature.icon}</span>
          <div>
            <h1 style={{ color: activeFeature.color || 'var(--accent)' }}>{activeFeature.label}</h1>
            <div className="page-subtitle">{activeFeature.description}</div>
          </div>
        </div>
        {renderView()}
      </div>
    </div>
  );
}

export default function App() {
  return (
    <TrackingProvider>
      <AuthProvider>
        <AppInner />
      </AuthProvider>
    </TrackingProvider>
  );
}
