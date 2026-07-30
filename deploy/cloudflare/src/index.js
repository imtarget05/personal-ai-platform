/* ════════════════════════════════════════════════════════════════
   Personal AI Platform — Cloudflare Worker (Path B — B-weight CAO ⭐⭐⭐⭐⭐)
   Multi-Provider: Workers AI + OpenRouter proxy
   B-Annotation: X-B-Reduction headers + [B-ann] console logs
   Features: SSE streaming, R2 file upload, gen-code, multi-provider
   ════════════════════════════════════════════════════════════════ */
import { handleChat, handleChatStream, handleGenCode, handleExecute, handleResearch, handleSummarize } from './chat.js';
import { handleUploadFile, handleUploadImage } from './upload.js';
import { handleVideoCreate, handleVideoJobs } from './video.js';
import { handleStatus, handleProviders, handleAnalytics } from './status.js';
import { json, corsHeaders } from './utils.js';

const HISTORIES = new Map();

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === 'OPTIONS') {
      return new Response(null, { headers: corsHeaders() });
    }

    try {
      // ── Health & Info ──
      if (url.pathname === '/api/v1/status') return handleStatus(request, env);
      if (url.pathname === '/api/v1/providers') return handleProviders(request, env);
      if (url.pathname === '/api/v1/analytics') return handleAnalytics(request, env);

      // ── Chat (POST + SSE streaming) ──
      if (url.pathname === '/api/v1/chat' && request.method === 'POST') return handleChat(request, env);
      if (url.pathname === '/api/v1/chat/stream' && request.method === 'GET') return handleChatStream(request, env);
      if (url.pathname === '/api/v1/chat/history' && request.method === 'GET') {
        const sessionId = url.searchParams.get('sessionId') || 'web';
        const cached = await env?.KV?.get(`history:${sessionId}`);
        return json({ sessionId, history: cached ? JSON.parse(cached) : (HISTORIES.get(sessionId) || []) });
      }

      // ── Gen Code ──
      if (url.pathname === '/api/v1/gen-code' && request.method === 'POST') return handleGenCode(request, env);

      // ── Execute ──
      if (url.pathname === '/api/v1/execute' && request.method === 'POST') return handleExecute(request, env);

      // ── Research ──
      if (url.pathname === '/api/v1/research' && request.method === 'POST') return handleResearch(request, env);

      // ── Summarize ──
      if (url.pathname === '/api/v1/summarize' && request.method === 'POST') return handleSummarize(request, env);

      // ── Search ──
      if (url.pathname === '/api/v1/search' && request.method === 'GET') {
        return json({ query: url.searchParams.get('query') || '', results: [], message: 'Search requires Workers Vectorize or backend proxy.' });
      }

      // ── File Upload (R2) ──
      if (url.pathname === '/api/v1/upload/file' && request.method === 'POST') return handleUploadFile(request, env);
      if (url.pathname === '/api/v1/upload/image' && request.method === 'POST') return handleUploadImage(request, env);

      // ── Video ──
      if (url.pathname === '/api/v1/video/create' && request.method === 'POST') return handleVideoCreate(request, env);
      if (url.pathname.startsWith('/api/v1/video/jobs/')) return handleVideoJobs(request, env);
      if (url.pathname === '/api/v1/video/demo.mp4') {
        return new Response(JSON.stringify({ message: 'demo video placeholder' }), {
          headers: { 'Content-Type': 'application/json', ...corsHeaders() },
        });
      }

      // ── Static R2 assets ──
      if (url.pathname.startsWith('/r2/')) {
        const key = url.pathname.slice(4);
        const object = await env?.R2?.get(key);
        if (!object) return json({ error: 'Not found' }, 404);
        return new Response(object.body, {
          headers: {
            'Content-Type': object.httpMetadata?.contentType || 'application/octet-stream',
            'Cache-Control': 'public, max-age=31536000',
            ...corsHeaders(),
          },
        });
      }

      // ── Root / Health ──
      if (url.pathname === '/') {
        return json({
          name: 'Personal AI Platform API',
          version: '1.0.0',
          worker: 'https://personal-ai-platform-api.mainguyenbinhtan2005.workers.dev',
          status: 'running',
          endpoints: [
            '/api/v1/status',
            '/api/v1/providers',
            '/api/v1/chat',
            '/api/v1/gen-code',
            '/api/v1/execute',
            '/api/v1/research',
            '/api/v1/summarize',
            '/api/v1/upload/file',
            '/api/v1/upload/image',
            '/api/v1/video/create',
            '/api/v1/analytics',
          ],
        });
      }

      return json({ error: 'Not found', path: url.pathname }, 404);
    } catch (err) {
      console.error('[B-ann] Worker error:', err);
      return json({ error: 'Worker error', message: err.message }, 500);
    }
  },
};
