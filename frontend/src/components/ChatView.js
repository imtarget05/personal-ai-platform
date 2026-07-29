import React, { useState, useRef, useEffect } from 'react';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';
import { useTracking } from '../contexts/TrackingContext';
import ProviderBadge from './ProviderBadge';
import ModelSelector from './ModelSelector';

export default function ChatView({ apiBase, modelConfig, setModelConfig }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [showModelSelector, setShowModelSelector] = useState(false);
  const [uploadedFile, setUploadedFile] = useState(null);
  const [uploadedImage, setUploadedImage] = useState(null);
  const [toast, setToast] = useState(null);
  const [useStream, setUseStream] = useState(true);
  const fileInputRef = useRef(null);
  const imageInputRef = useRef(null);
  const endRef = useRef(null);
  const { track } = useTracking();

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, loading, streaming]);

  const showToast = (message, type = 'error') => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 3000);
  };

  const uploadFile = async (file) => {
    const form = new FormData();
    form.append('file', file);
    try {
      const res = await axios.post(`${apiBase}/api/v1/upload/file`, form, { headers: { 'Content-Type': 'multipart/form-data' } });
      setUploadedFile({ name: file.name, url: res.data.url || '', text: res.data.text || '' });
      showToast('File uploaded successfully', 'success');
      return res.data;
    } catch (e) {
      showToast('Upload failed: ' + (e.response?.data?.message || e.message));
      return null;
    }
  };

  const uploadImage = async (file) => {
    const form = new FormData();
    form.append('image', file);
    try {
      const res = await axios.post(`${apiBase}/api/v1/upload/image`, form, { headers: { 'Content-Type': 'multipart/form-data' } });
      setUploadedImage({ name: file.name, url: res.data.url || '', description: res.data.description || '' });
      showToast('Image uploaded successfully', 'success');
      return res.data;
    } catch (e) {
      showToast('Image upload failed: ' + (e.response?.data?.message || e.message));
      return null;
    }
  };

  const appendUserMessage = () => {
    const parts = [];
    if (input.trim()) parts.push({ type: 'text', content: input });
    if (uploadedFile) parts.push({ type: 'file', name: uploadedFile.name, text: uploadedFile.text });
    if (uploadedImage) parts.push({ type: 'image', name: uploadedImage.name, description: uploadedImage.description });
    const userMsg = { role: 'user', content: input, parts, provider: modelConfig.provider, model: modelConfig.model };
    setMessages((prev) => [...prev, userMsg]);
    setUploadedFile(null);
    setUploadedImage(null);
    return userMsg;
  };

  const send = async () => {
    if ((!input.trim() && !uploadedFile && !uploadedImage) || loading || streaming) return;
    const userText = input;
    appendUserMessage();
    setInput('');
    setLoading(true);
    const startTime = Date.now();
    try {
      const res = await axios.post(`${apiBase}/api/v1/chat`, {
        message: userText || '(uploaded file/image)',
        provider: modelConfig.provider,
        model: modelConfig.model,
        sessionId: 'web',
        context: { files: uploadedFile ? [uploadedFile.name] : [], images: uploadedImage ? [uploadedImage.name] : [] },
      });
      const aiMsg = {
        role: 'assistant', content: res.data.response,
        provider: res.data.provider || modelConfig.provider,
        model: res.data.model || modelConfig.model,
        latencyMs: res.data.latencyMs, totalTokens: res.data.totalTokens,
        requestId: res.data.requestId,
      };
      setMessages((prev) => [...prev, aiMsg]);
      track({ feature: 'chat', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - startTime, tokens: res.data.totalTokens || 0, success: true, inputPreview: userText.slice(0, 100), outputPreview: (res.data.response || '').slice(0, 100) });
    } catch (err) {
      const errorMsg = err.response?.data?.message || err.message;
      showToast(errorMsg);
      track({ feature: 'chat', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - startTime, tokens: 0, success: false, inputPreview: userText.slice(0, 100), outputPreview: errorMsg.slice(0, 100) });
    } finally {
      setLoading(false);
    }
  };

  const onStreamSelect = async () => {
    if ((!input.trim() && !uploadedFile && !uploadedImage) || loading || streaming) return;
    const userText = input;
    appendUserMessage();
    setInput('');
    setStreaming(true);
    const startTime = Date.now();
    let fullText = '';
    try {
      const params = new URLSearchParams({ request: userText || '(uploaded file/image)', sessionId: 'web' });
      if (modelConfig.provider) params.set('provider', modelConfig.provider);
      if (modelConfig.model) params.set('model', modelConfig.model);
      const res = await fetch(`${apiBase}/api/v1/chat/stream?${params.toString()}`, { headers: { Accept: 'text/event-stream' } });
      if (!res.ok) throw new Error('Stream failed: ' + res.status);
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      setMessages((prev) => [...prev, { role: 'assistant', content: '', provider: modelConfig.provider, model: modelConfig.model }]);
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value || '');
        const lines = chunk.split('\n').filter((l) => l.startsWith('data: ')).map((l) => l.slice(6));
        for (const line of lines) {
          try {
            const event = JSON.parse(line);
            const delta = event.delta || event.text || event.content || '';
            fullText += delta;
            setMessages((prev) => prev.map((m, idx) => (idx === prev.length - 1 ? { ...m, content: fullText } : m)));
          } catch (_) {}
        }
      }
      track({ feature: 'chat', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - startTime, tokens: Math.floor(fullText.split(' ').length * 1.3), success: true, inputPreview: userText.slice(0, 100), outputPreview: fullText.slice(0, 100) });
    } catch (err) {
      showToast(err.message);
      track({ feature: 'chat', provider: modelConfig.provider, model: modelConfig.model, latencyMs: Date.now() - startTime, tokens: 0, success: false, inputPreview: userText.slice(0, 100), outputPreview: err.message.slice(0, 100) });
    } finally {
      setStreaming(false);
    }
  };

  return (
    <div>
      <div className="flex-between" style={{ marginBottom: '16px' }}>
        <h2 style={{ color: 'var(--color-openai)', margin: 0 }}>Chat</h2>
        <div className="flex-gap" style={{ gap: '8px' }}>
          <button onClick={() => setShowModelSelector(!showModelSelector)} className="btn btn-outline btn-sm">Model</button>
          <button onClick={() => setUseStream((s) => !s)} className={`btn btn-outline btn-sm ${useStream ? 'badge-success' : ''}`}>{useStream ? 'Streaming ON' : 'Streaming OFF'}</button>
        </div>
      </div>

      {showModelSelector && <ModelSelector provider={modelConfig.provider} model={modelConfig.model} onChange={setModelConfig} />}

      <div className="card feature-chat">
        <div className="flex-gap" style={{ marginBottom: '12px' }}>
          <ProviderBadge provider={modelConfig.provider} model={modelConfig.model} size="xs" />
          <span className="badge badge-muted">Ask anything • Current model: {modelConfig.model}</span>
        </div>
        <div style={{ background: 'var(--bg-tertiary)', borderRadius: 'var(--radius)', padding: '16px', marginBottom: '12px', maxHeight: '420px', overflowY: 'auto' }}>
          {messages.map((msg, i) => (
            <div key={i} className={`message ${msg.role === 'user' ? 'message-user' : 'message-ai'}`}>
              <div className="message-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                <span className="sender" style={{ fontWeight: 700 }}>{msg.role === 'user' ? 'You' : 'AI'}</span>
                <div className="flex-gap" style={{ gap: '6px' }}>
                  {msg.role === 'assistant' && <ProviderBadge provider={msg.provider} model={msg.model} size="xs" />}
                  {msg.role === 'assistant' && msg.latencyMs !== undefined && <span className="metric-chip" style={{ fontSize: '11px' }}>{msg.latencyMs}ms</span>}
                </div>
              </div>
              {msg.parts && msg.parts.map((part, j) => (
                <div key={j} style={{ marginBottom: '6px' }}>
                  {part.type === 'text' && <ReactMarkdown>{part.content}</ReactMarkdown>}
                  {part.type === 'file' && <div className="badge badge-info">📄 {part.name}</div>}
                  {part.type === 'image' && <div className="badge badge-info">🖼️ {part.name}</div>}
                </div>
              ))}
              {!msg.parts && <div className="message-content"><ReactMarkdown>{msg.content}</ReactMarkdown></div>}
            </div>
          ))}
          {loading && (
            <div className="message message-ai">
              <div className="message-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                <span className="sender" style={{ fontWeight: 700 }}>AI</span>
                <span className="metric-chip"><span className="loading-spinner"></span> Thinking...</span>
              </div>
              <div style={{ color: 'var(--text-tertiary)' }}>Analyzing...</div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="result-block" style={{ marginBottom: '12px', padding: '10px' }}>
          <div className="flex-gap" style={{ gap: '8px', flexWrap: 'wrap' }}>
            <input type="file" ref={fileInputRef} style={{ display: 'none' }} onChange={(e) => e.target.files[0] && uploadFile(e.target.files[0])} />
            <input type="file" accept="image/*" ref={imageInputRef} style={{ display: 'none' }} onChange={(e) => e.target.files[0] && uploadImage(e.target.files[0])} />
            <button onClick={() => fileInputRef.current?.click()} className="btn btn-outline btn-sm">📄 Upload File</button>
            <button onClick={() => imageInputRef.current?.click()} className="btn btn-outline btn-sm">🖼️ Upload Image</button>
            {uploadedFile && <span className="badge badge-success">File: {uploadedFile.name}</span>}
            {uploadedImage && <span className="badge badge-success">Image: {uploadedImage.name}</span>}
          </div>
        </div>

        <div className="input-group">
          <textarea value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); useStream ? onStreamSelect() : send(); } }} placeholder="Type message... (Enter=send, Shift+Enter=newline)" className="textarea" rows={2} />
          <div className="flex-gap" style={{ gap: '10px' }}>
            <button onClick={send} disabled={loading || streaming} className="btn btn-primary">{loading ? 'Thinking...' : 'Send'}</button>
            <button onClick={onStreamSelect} disabled={loading || streaming} className="btn btn-success">{streaming ? 'Streaming...' : 'Stream'}</button>
          </div>
        </div>
      </div>

      {toast && (
        <div className={`toast toast-${toast.type}`} style={{ position: 'fixed', right: '16px', bottom: '16px', background: toast.type === 'success' ? 'var(--success)' : 'var(--error)', color: 'white', padding: '10px 14px', borderRadius: '10px', zIndex: 9999 }}>{toast.message}</div>
      )}
    </div>
  );
}
