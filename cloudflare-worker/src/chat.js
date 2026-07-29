/* ════════════════════════════════════════════════════════════════
   chat.js — Chat, Streaming SSE, Gen-Code handlers
   B-weight: ⭐⭐⭐⭐⭐ — multi-provider + B-annotation on every response
   ════════════════════════════════════════════════════════════════ */
import { json, corsHeaders, getBAnnotation, getModelInfo, resolveModel, logB, DEFAULT_CF_MODEL, OPENROUTER_API_KEY, OR_MODELS } from './utils.js';

const HISTORIES = new Map();

/* ── Call LLM (Workers AI or OpenRouter) ── */
export async function callLLM(env, provider, model, prompt, options = {}) {
  const start = Date.now();
  const resolvedModel = resolveModel(provider, model);
  const bAnnotation = getBAnnotation(resolvedModel, provider);

  let response = '';
  let actualProvider = provider;

  if (provider === 'cloudflare-ai' && env.AI) {
    const result = await env.AI.run(resolvedModel, {
      prompt,
      max_tokens: options.max_tokens || 1024,
      temperature: options.temperature || 0.7,
    });
    response = typeof result === 'string' ? result : (result.response || result.output_text || '');
  } else if (provider === 'openrouter') {
    const orModel = OR_MODELS[resolvedModel]?.route || resolvedModel;
    const resp = await fetch('https://openrouter.ai/api/v1/chat/completions', {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${OPENROUTER_API_KEY}`,
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://personal-ai-platform.pages.dev',
        'X-Title': 'Personal AI Platform',
      },
      body: JSON.stringify({
        model: orModel,
        messages: [{ role: 'user', content: prompt }],
        max_tokens: options.max_tokens || 1024,
        temperature: options.temperature || 0.7,
      }),
    });
    const data = await resp.json();
    response = data.choices?.[0]?.message?.content || '';
    actualProvider = 'openrouter';
  } else if (provider === 'ollama') {
    actualProvider = 'cloudflare-ai';
    const result = await env.AI.run(DEFAULT_CF_MODEL, {
      prompt,
      max_tokens: options.max_tokens || 1024,
      temperature: options.temperature || 0.7,
    });
    response = typeof result === 'string' ? result : (result.response || result.output_text || '');
    bAnnotation.reduction = 'ollama->cf-ai';
  } else {
    actualProvider = 'cloudflare-ai';
    const result = await env.AI.run(DEFAULT_CF_MODEL, {
      prompt,
      max_tokens: options.max_tokens || 1024,
      temperature: options.temperature || 0.7,
    });
    response = typeof result === 'string' ? result : (result.response || result.output_text || '');
  }

  const latencyMs = Date.now() - start;
  logB('chat', resolvedModel, actualProvider, bAnnotation, latencyMs);

  return {
    response,
    provider: actualProvider,
    model: resolvedModel,
    latencyMs,
    bAnnotation,
    totalTokens: Math.ceil((response || '').split(' ').length * 1.3),
    requestId: crypto.randomUUID().slice(0, 8),
  };
}

/* ── POST /api/v1/chat ── */
export async function handleChat(request, env) {
  const body = await request.json();
  const start = Date.now();
  const prompt = body.message || 'Hello';
  const provider = body.provider || 'cloudflare-ai';
  const model = body.model || (provider === 'openrouter' ? 'anthropic/claude-3.5-sonnet' : DEFAULT_CF_MODEL);
  const sessionId = body.sessionId || 'web';

  const result = await callLLM(env, provider, model,
    `You are a helpful assistant. Reply in the same language as user.\nUser: ${prompt}\nAssistant:`,
    { max_tokens: 512, temperature: 0.7 }
  );

  if (!HISTORIES.has(sessionId)) HISTORIES.set(sessionId, []);
  const hist = HISTORIES.get(sessionId);
  hist.push({ role: 'user', content: prompt, ts: Date.now() });
  hist.push({ role: 'assistant', content: result.response, ts: Date.now() });
  if (hist.length > 50) hist.shift();
  try { await env?.KV?.put(`history:${sessionId}`, JSON.stringify(hist)); } catch (_) {}

  return json({
    response: result.response,
    provider: result.provider,
    model: result.model,
    latencyMs: Date.now() - start,
    totalTokens: result.totalTokens,
    requestId: result.requestId,
    sessionId,
    bAnnotation: result.bAnnotation,
  }, 200, result.bAnnotation);
}

/* ── GET /api/v1/chat/stream (SSE) ── */
export async function handleChatStream(request, env) {
  const url = new URL(request.url);
  const prompt = url.searchParams.get('request') || '';
  const provider = url.searchParams.get('provider') || 'cloudflare-ai';
  const model = url.searchParams.get('model') || (provider === 'openrouter' ? 'anthropic/claude-3.5-sonnet' : DEFAULT_CF_MODEL);
  const sessionId = url.searchParams.get('sessionId') || 'web';

  const { readable, writable } = new TransformStream();
  const writer = writable.getWriter();
  const encoder = new TextEncoder();

  const resolvedModel = resolveModel(provider, model);
  const bAnnotation = getBAnnotation(resolvedModel, provider);
  console.log(`[B-ann] feature=chat_stream model=${resolvedModel} provider=${provider} reduction=${bAnnotation.reduction}`);

  (async () => {
    let fullText = '';
    let hist = HISTORIES.get(sessionId) || [];
    if (!HISTORIES.has(sessionId)) HISTORIES.set(sessionId, hist);

    try {
      const context = hist.map(h => `${h.role}: ${h.content}`).join('\n') || '';
      const fullPrompt = context
        ? `You are a helpful assistant. Reply in the same language as user.\n${context}\nUser: ${prompt}\nAssistant:`
        : `You are a helpful assistant. Reply in the same language as user.\nUser: ${prompt}\nAssistant:`;

      if (provider === 'cloudflare-ai' && env.AI) {
        const stream = await env.AI.run(resolvedModel, {
          prompt: fullPrompt,
          max_tokens: 512,
          temperature: 0.7,
          stream: true,
        });
        for await (const chunk of stream) {
          const delta = chunk.response || chunk.delta || '';
          if (delta) {
            fullText += delta;
            await writer.write(encoder.encode(
              `data: ${JSON.stringify({ delta, type: 'token' })}\n\n`
            ));
          }
        }
      } else if (provider === 'openrouter') {
        const orModel = OR_MODELS[resolvedModel]?.route || resolvedModel;
        const resp = await fetch('https://openrouter.ai/api/v1/chat/completions', {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${OPENROUTER_API_KEY}`,
            'Content-Type': 'application/json',
            'HTTP-Referer': 'https://personal-ai-platform.pages.dev',
            'X-Title': 'Personal AI Platform',
          },
          body: JSON.stringify({
            model: orModel,
            messages: [{ role: 'user', content: fullPrompt }],
            max_tokens: 512,
            temperature: 0.7,
            stream: true,
          }),
        });

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          const chunk = decoder.decode(value || '');
          for (const line of chunk.split('\n')) {
            if (line.startsWith('data: ')) {
              try {
                const data = JSON.parse(line.slice(6));
                const delta = data.choices?.[0]?.delta?.content || '';
                if (delta) {
                  fullText += delta;
                  await writer.write(encoder.encode(
                    `data: ${JSON.stringify({ delta, type: 'token' })}\n\n`
                  ));
                }
              } catch (_) {}
            }
          }
        }
      } else {
        throw new Error(`Provider "${provider}" does not support streaming`);
      }

      hist.push({ role: 'user', content: prompt, ts: Date.now() });
      hist.push({ role: 'assistant', content: fullText, ts: Date.now() });
      try { await env?.KV?.put(`history:${sessionId}`, JSON.stringify(hist)); } catch (_) {}

      await writer.write(encoder.encode(
        `data: ${JSON.stringify({ type: 'done', response: fullText, bAnnotation })}\n\n`
      ));
      await writer.close();
    } catch (e) {
      console.error('[B-ann] Stream error:', e);
      await writer.write(encoder.encode(
        `data: ${JSON.stringify({ type: 'error', error: e.message })}\n\n`
      ));
      await writer.close();
    }
  })();

  return new Response(readable, {
    headers: {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache',
      'Connection': 'keep-alive',
      ...corsHeaders(),
      'X-B-Reduction': bAnnotation.reduction,
      'X-B-Local': bAnnotation.local,
      'X-B-Cloudflare': bAnnotation.cloudflare,
    },
  });
}

/* ── POST /api/v1/gen-code ── */
export async function handleGenCode(request, env) {
  const body = await request.json();
  const start = Date.now();
  const prompt = body.prompt || '';
  const provider = body.provider || 'cloudflare-ai';
  const model = body.model || DEFAULT_CF_MODEL;
  const language = body.language || 'javascript';

  const result = await callLLM(env, provider, model,
    `You are an expert developer. Write clean, well-commented ${language} code for:\n${prompt}\n\nReturn ONLY the code, no explanations.`,
    { max_tokens: 2048, temperature: 0.7 }
  );

  return json({
    code: result.response,
    language,
    provider: result.provider,
    model: result.model,
    latencyMs: Date.now() - start,
    totalTokens: result.totalTokens,
    requestId: result.requestId,
    bAnnotation: result.bAnnotation,
  }, 200, result.bAnnotation);
}

/* ── POST /api/v1/execute ── */
export async function handleExecute(request, env) {
  const body = await request.json();
  const start = Date.now();
  const task = body.task || '';
  const language = body.language || 'python';
  const provider = body.provider || 'cloudflare-ai';
  const model = body.model || DEFAULT_CF_MODEL;

  const result = await callLLM(env, provider, model,
    `Write ${language} code to: ${task}\nReturn ONLY code.`,
    { max_tokens: 512, temperature: 0.7 }
  );

  return json({
    requestId: crypto.randomUUID().slice(0, 8),
    success: true,
    output: result.response,
    model: result.model,
    provider: result.provider,
    error: '',
    executionTimeMs: Date.now() - start,
    status: 'completed',
    bAnnotation: result.bAnnotation,
  }, 200, result.bAnnotation);
}

/* ── POST /api/v1/research ── */
export async function handleResearch(request, env) {
  const body = await request.json();
  const start = Date.now();
  const query = body.query || '';
  const provider = body.provider || 'cloudflare-ai';
  const model = body.model || DEFAULT_CF_MODEL;

  const result = await callLLM(env, provider, model,
    `You are a research assistant. Analyze: "${query}". Return structured summary with key insights.`,
    { max_tokens: 1024, temperature: 0.5 }
  );

  return json({
    query,
    summary: result.response,
    model: result.model,
    provider: result.provider,
    sources: [{ title: 'Cloudflare AI Research', url: '' }],
    latencyMs: Date.now() - start,
    bAnnotation: result.bAnnotation,
  }, 200, result.bAnnotation);
}

/* ── POST /api/v1/summarize ── */
export async function handleSummarize(request, env) {
  const body = await request.json();
  const start = Date.now();
  const content = body.content || '';
  const provider = body.provider || 'cloudflare-ai';
  const model = body.model || DEFAULT_CF_MODEL;

  const result = await callLLM(env, provider, model,
    `Summarize this content in 3-5 concise sentences:\n${content}`,
    { max_tokens: 512, temperature: 0.5 }
  );

  return json({
    summary: result.response.trim(),
    model: result.model,
    provider: result.provider,
    latencyMs: Date.now() - start,
    bAnnotation: result.bAnnotation,
  }, 200, result.bAnnotation);
}
