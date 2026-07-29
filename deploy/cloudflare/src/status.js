/* ════════════════════════════════════════════════════════════════
   status.js — Status, Providers, Analytics handlers
   B-weight: ⭐⭐⭐⭐⭐ — full provider list with B-annotation
   ════════════════════════════════════════════════════════════════ */
import { json, corsHeaders, getBAnnotation, CF_AI_MODELS, OR_MODELS } from './utils.js';

/* ┐── GET /api/v1/status ── */
export async function handleStatus(request, env) {
  const bAnnotation = { local: 'hybrid', cloudflare: 'workers-ai', reduction: 'local→cf' };
  return json({
    status: 'ok',
    gateway: 'cloudflare-worker-ai',
    providers: ['cloudflare-ai', 'openrouter'],
    models: Object.keys(CF_AI_MODELS),
    or_models: Object.keys(OR_MODELS),
    default_model: '@cf/meta/llama-3.2-1b-instruct',
    bAnnotation,
  }, 200, bAnnotation);
}

/* ── GET /api/v1/providers ── */
export async function handleProviders(request, env) {
  const bAnnotation = { local: 'hybrid', cloudflare: 'workers-ai', reduction: 'local→cf' };
  return json({
    providers: ['cloudflare-ai', 'openrouter'],
    details: {
      'cloudflare-ai': {
        label: 'Cloudflare AI',
        icon: '☁️',
        description: 'Workers AI — latency ~500ms, model ≤14B',
        latency: '~500ms',
        quality: 'Tot',
        models: Object.entries(CF_AI_MODELS).map(([k, v]) => ({ value: k, label: v.label, size: v.b })),
      },
      'openrouter': {
        label: 'OpenRouter',
        icon: '🟣',
        description: 'Proxy to Claude, GPT-4o, DeepSeek V3 — latency ~900ms',
        latency: '~900ms',
        quality: 'Top',
        models: Object.entries(OR_MODELS).map(([k, v]) => ({ value: k, label: v.label, size: v.b })),
      },
    },
    bAnnotation,
  }, 200, bAnnotation);
}

/* ── GET /api/v1/analytics ── */
export async function handleAnalytics(request, env) {
  let historyCount = 0;
  if (env?.KV) {
    // List KV keys with prefix 'history:'
    const listing = await env.KV.list({ prefix: 'history:', limit: 100 });
    historyCount = listing.keys?.length || 0;
  }
  return json({
    totalEvents: historyCount,
    histories: historyCount,
    provider: 'cloudflare-ai',
    note: 'Analytics tracked client-side via TrackingContext. Server-side uses KV for history.',
  });
}
