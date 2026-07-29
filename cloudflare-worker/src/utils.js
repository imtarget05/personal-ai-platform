/* ════════════════════════════════════════════════════════════════
   utils.js — Shared helpers: CORS, JSON, B-Annotation, Model info
   B-weight: ⭐⭐⭐⭐⭐ — every response includes B-annotation headers
   ════════════════════════════════════════════════════════════════ */

export const CORS_HEADERS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, Authorization, X-B-Reduction, X-B-Local, X-B-Cloudflare',
  'Access-Control-Expose-Headers': 'X-B-Reduction, X-B-Local, X-B-Cloudflare, X-Provider, X-Model, X-Latency-Ms',
};

export function corsHeaders() {
  return { ...CORS_HEADERS };
}

export function json(obj, status = 200, bAnnotation = null) {
  const headers = { 'Content-Type': 'application/json', ...corsHeaders() };
  if (bAnnotation) {
    headers['X-B-Reduction'] = bAnnotation.reduction;
    headers['X-B-Local'] = bAnnotation.local;
    headers['X-B-Cloudflare'] = bAnnotation.cloudflare;
  }
  return new Response(JSON.stringify(obj), { status, headers });
}

/* ── Model Registry with B-annotation ── */

// Workers AI models (≤14B — native on Cloudflare)
export const CF_AI_MODELS = {
  '@cf/meta/llama-3.2-1b-instruct':       { b: '1B',  localEquivalent: '1B',   label: 'Llama 3.2 1B',  speed: 'Fast' },
  '@cf/meta/llama-3.1-8b-instruct':       { b: '8B',  localEquivalent: '70B',  label: 'Llama 3.1 8B',  speed: 'Balance' },
  '@cf/meta/llama-3.2-3b-instruct':       { b: '3B',  localEquivalent: '3B',   label: 'Llama 3.2 3B',  speed: 'Fast' },
  '@cf/qwen/qwen2.5-7b-instruct':         { b: '7B',  localEquivalent: '32B',  label: 'Qwen 2.5 7B',   speed: 'Balance' },
  '@cf/qwen/qwen2.5-14b-instruct':        { b: '14B', localEquivalent: '72B',  label: 'Qwen 2.5 14B',  speed: 'Quality' },
  '@cf/google/gemma-2-9b-it':             { b: '9B',  localEquivalent: '9B',   label: 'Gemma 2 9B',    speed: 'Quality' },
  '@cf/google/gemma-2-2b-it':             { b: '2B',  localEquivalent: '2B',   label: 'Gemma 2 2B',    speed: 'Fast' },
  '@cf/microsoft/phi-3.5-mini-instruct':  { b: '3.8B', localEquivalent: '3.8B', label: 'Phi 3.5 Mini',  speed: 'Fast' },
  '@cf/deepseek-ai/deepseek-r1-1.5b-wasm':{ b: '1.5B', localEquivalent: '70B', label: 'DeepSeek R1 1.5B', speed: 'Fast' },
  '@cf/defog/sqlcoder-7b-2':              { b: '7B',  localEquivalent: '33B',  label: 'SQLCoder 7B',   speed: 'Fast' },
};

// OpenRouter models (for >14B — Claude, GPT-4o, DeepSeek V3)
export const OR_MODELS = {
  'anthropic/claude-3.5-sonnet': { b: 'Top',    label: 'Claude 3.5 Sonnet',  localEquivalent: 'Claude' },
  'anthropic/claude-3-opus':     { b: 'Top',    label: 'Claude 3 Opus',      localEquivalent: 'Claude' },
  'anthropic/claude-3-haiku':    { b: 'Fast',   label: 'Claude 3 Haiku',     localEquivalent: 'Claude' },
  'deepseek/deepseek-chat':      { b: 'Top',    label: 'DeepSeek V3',         localEquivalent: '70B' },
  'openai/gpt-4o':               { b: '1T+',    label: 'GPT-4o',              localEquivalent: '1T+' },
  'openai/gpt-4o-mini':          { b: 'Fast',   label: 'GPT-4o Mini',         localEquivalent: 'Fast' },
  'google/gemini-2.0-flash':     { b: 'Top',    label: 'Gemini 2.0 Flash',    localEquivalent: 'Top' },
};

export const OPENROUTER_API_KEY =
  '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';

export const DEFAULT_CF_MODEL = '@cf/meta/llama-3.2-1b-instruct';
export const DEFAULT_OR_MODEL = 'anthropic/claude-3.5-sonnet';

/* ── B-Annotation: maps any model → local/cloudflare B + reduction ── */
export function getBAnnotation(model, provider) {
  const localB = parseB(model, provider);
  const cfB = provider === 'cloudflare-ai' ? (CF_AI_MODELS[model]?.b || '1B') : 'proxy';
  const reduction = provider === 'cloudflare-ai'
    ? (localB !== cfB ? `${localB}→${cfB}` : 'no-cut')
    : `${localB}→proxy`;
  return { local: localB, cloudflare: cfB, reduction };
}

function parseB(model, provider) {
  if (provider === 'openrouter') {
    return OR_MODELS[model]?.b || 'Top';
  }
  if (provider === 'cloudflare-ai') {
    return CF_AI_MODELS[model]?.localEquivalent || '70B';
  }
  return 'unknown';
}

export function getModelInfo(model, provider) {
  if (provider === 'cloudflare-ai') {
    const info = CF_AI_MODELS[model];
    return info ? { label: info.label, b: info.b, localEquivalent: info.localEquivalent, speed: info.speed } : null;
  }
  if (provider === 'openrouter') {
    const info = OR_MODELS[model];
    return info ? { label: info.label, b: info.b, localEquivalent: info.localEquivalent } : null;
  }
  return null;
}

/* ── Resolve model from request ── */
export function resolveModel(provider, model) {
  if (provider === 'openrouter') {
    return OR_MODELS[model] ? model : DEFAULT_OR_MODEL;
  }
  if (provider === 'cloudflare-ai') {
    return CF_AI_MODELS[model] ? model : DEFAULT_CF_MODEL;
  }
  // Default: use Cloudflare AI
  return DEFAULT_CF_MODEL;
}

/* ── Log B-annotation ── */
export function logB(feature, model, provider, bAnnotation, latencyMs) {
  console.log(
    `[B-ann] feature=${feature} model=${model} provider=${provider} ` +
    `reduction=${bAnnotation.reduction} local=${bAnnotation.local} ` +
    `cloudflare=${bAnnotation.cloudflare} latency=${latencyMs}ms`
  );
}
