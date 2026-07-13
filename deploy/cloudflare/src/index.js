/**
 * PAP Edge Gateway — Cloudflare Worker
 *
 * Mục tiêu:
 * 1. Auth proxy đơn giản bằng API key header.
 * 2. Rate-limit theo IP by KV.
 * 3. Proxy đến backend gateway (AI Gateway) khi có header x-api-key hợp lệ.
 * 4. Phục vụ health cho canary deploy.
 *
 * ENV cần set:
 * - GATEWAY_ORIGIN: http://aiops-gateway:8000 (qua Tunnel) hoặc domain public backend
 * - API_KEYS: comma-separated allowed keys
 * - RATE_LIMIT_WINDOW: seconds
 * - RATE_LIMIT_MAX: requests per window
 */

function corsHeaders() {
  return {
    'access-control-allow-origin': '*',
    'access-control-allow-headers': 'content-type, authorization, x-api-key, x-requested-with',
    'access-control-allow-methods': 'GET, POST, PUT, PATCH, DELETE, OPTIONS',
    'access-control-max-age': '86400',
  };
}

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'content-type': 'application/json', ...corsHeaders() },
  });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: corsHeaders() });
    }

    if (url.pathname === '/health' || url.pathname === '/api/v1/health') {
      return jsonResponse({ status: 'ok', edge: 'pap-edge-gateway', ts: Date.now() });
    }

    if (url.pathname === '/api/v1/edge/config') {
      return jsonResponse({
        name: 'pap-edge-gateway',
        gateway_origin: env.GATEWAY_ORIGIN || '',
        rate_limit_window: env.RATE_LIMIT_WINDOW || 60,
        rate_limit_max: env.RATE_LIMIT_MAX || 60,
      });
    }

    // Rate limit (best-effort). Note: KV does not provide atomic increment,
    // so concurrent requests on the same IP may slightly exceed the limit.
    const rateLimitKey = `rl:${url.hostname}:${request.headers.get('cf-connecting-ip')}`;
    let used = 0;
    try {
      const current = await env.CACHE.get(rateLimitKey, 'json');
      if (current) used = Number(current.count || 0);
    } catch (e) {
      // ignore KV read errors
    }
    const limit = Number(env.RATE_LIMIT_MAX || 60);
    if (used >= limit) {
      return jsonResponse({ error: 'rate_limited', retry_after_sec: env.RATE_LIMIT_WINDOW || 60 }, 429);
    }

    // Auth cho API paths (trừ health). Cho phép nếu có api key hợp lệ.
    const apiKey = request.headers.get('x-api-key');
    const allowedKeys = (env.API_KEYS || '').split(',').map(s => s.trim()).filter(Boolean);
    const isOpen = url.pathname === '/api/v1/edge/config' || url.pathname.startsWith('/health');
    if (!isOpen && allowedKeys.length > 0) {
      if (!apiKey || !allowedKeys.includes(apiKey)) {
        return jsonResponse({ error: 'unauthorized', detail: 'missing or invalid x-api-key' }, 401);
      }
    }

    // Proxy đến backend gateway
    const backend = env.GATEWAY_ORIGIN;
    if (!backend) {
      return jsonResponse({ error: 'misconfigured', detail: 'GATEWAY_ORIGIN missing' }, 500);
    }

    const backendUrl = new URL(backend);
    backendUrl.pathname = url.pathname;
    backendUrl.search = url.search;

    // Bỏ qua CF caching cho chat
    ctx.waitUntil(
      env.CACHE.put(rateLimitKey, JSON.stringify({ count: used + 1 }), {
        expirationTtl: Number(env.RATE_LIMIT_WINDOW || 60),
      }).catch(() => {})
    );

    const proxyHeaders = new Headers(request.headers);
    proxyHeaders.set('host', backendUrl.host);
    // Pass CF client IP to backend without exposing internal CF headers.
    const cfIp = request.headers.get('cf-connecting-ip');
    if (cfIp) {
      proxyHeaders.set('x-forwarded-for', cfIp);
      proxyHeaders.set('x-real-ip', cfIp);
    }
    proxyHeaders.delete('cf-connecting-ip');

    const init = {
      method: request.method,
      headers: proxyHeaders,
      body: request.body,
      redirect: 'manual',
    };

    try {
      const resp = await fetch(backendUrl.toString(), init);
      const respHeaders = new Headers(resp.headers);
      respHeaders.set('access-control-allow-origin', '*');
      return new Response(resp.body, {
        status: resp.status,
        statusText: resp.statusText,
        headers: respHeaders,
      });
    } catch (e) {
      return jsonResponse({ error: 'bad_gateway', detail: String(e) }, 502);
    }
  },
};
