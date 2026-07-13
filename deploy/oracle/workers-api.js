export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const OLLAMA_1 = 'http://localhost:11434';

    if (url.pathname === '/api/generate' || url.pathname === '/api/chat') {
      const body = await request.json();
      const resp = await fetch(`${OLLAMA_1}${url.pathname}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      return resp;
    }

    if (url.pathname.startsWith('/api/models')) {
      const resp = await fetch(`${OLLAMA_1}/api/tags`);
      return resp;
    }

    return new Response('Not Found', { status: 404 });
  }
}
