import json
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="N8N Orchestrator UI")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/ui/dashboard", response_class=HTMLResponse)
async def dashboard():
    return """
<!DOCTYPE html>
<html lang="vi"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🚀 N8N Orchestrator Dashboard</title>
<script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-50 min-h-screen">
<nav class="bg-white shadow-sm border-b">
  <div class="max-w-7xl mx-auto px-4 py-4 flex justify-between items-center">
    <a href="/" class="text-xl font-bold text-indigo-600">🚀 N8N Orchestrator</a>
    <div class="space-x-4">
      <a href="/ui/dashboard" class="text-gray-700 hover:text-indigo-600">📊 Dashboard</a>
      <a href="/ui/workflows" class="text-gray-700 hover:text-indigo-600">⚙️ Workflows</a>
      <a href="/ui/monitoring" class="text-gray-700 hover:text-indigo-600">📈 Monitoring</a>
    </div>
  </div>
</nav>
<main class="max-w-7xl mx-auto py-6 px-4">
  <div id="stats" class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
    <div class="bg-white p-6 rounded shadow"><h3 class="font-semibold">Workflows</h3><p class="text-2xl font-bold text-indigo-600" id="w">-</p></div>
    <div class="bg-white p-6 rounded shadow"><h3 class="font-semibold">Triggers</h3><p class="text-2xl font-bold text-green-600" id="t">-</p></div>
    <div class="bg-white p-6 rounded shadow"><h3 class="font-semibold">Integrations</h3><p class="text-2xl font-bold text-blue-600" id="i">-</p></div>
  </div>
  <div class="bg-white p-6 rounded shadow">
    <h2 class="text-xl font-bold mb-4">🚀 Quick Execute</h2>
    <div class="space-x-2">
      <button onclick="exec(1)" class="bg-indigo-600 text-white px-4 py-2 rounded">1. Generate</button>
      <button onclick="exec(2)" class="bg-emerald-600 text-white px-4 py-2 rounded">2. Notify</button>
      <button onclick="exec(3)" class="bg-purple-600 text-white px-4 py-2 rounded">3. Archive</button>
    </div>
    <pre id="r" class="mt-4 p-3 bg-gray-100 rounded hidden"></pre>
  </div>
</main>
<script>
async function exec(n) {
  const r = document.getElementById('r'); r.classList.remove('hidden'); r.textContent = '⏳ Executing...';
  const data = {1:{topic:'AI test',content_type:'blog',keywords:'AI'},2:{topic:'Test',id:'UI-001'},3:{topic:'Archive',id:'UI-002'}};
  const ep = `/api/workflows/0${n}-workflow.json/execute`.replace('1-workflow','1-new-topic-trigger').replace('2-workflow','02-notify-editor').replace('3-workflow','03-archive-to-notion');
  try {
    const res = await fetch(ep,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data[n])});
    document.getElementById('r').textContent = JSON.stringify(await res.json(),null,2);
  } catch(e) { document.getElementById('r').textContent = e; }
}
fetch('/api/stats').then(r=>r.json()).then(d=>{
  document.getElementById('w').textContent = d.total;
  document.getElementById('t').textContent = d.triggers.Webhook || 0;
  document.getElementById('i').textContent = d.unique_integrations;
});
</script>
</body></html>
"""

@app.get("/ui/workflows", response_class=HTMLResponse)
async def workflows():
    return "<h1 class='p-8'>⚙️ Workflows Manager - <a href='/ui/dashboard'>Back</a></h1>"

@app.get("/ui/monitoring", response_class=HTMLResponse)
async def monitoring():
    return "<h1 class='p-8'>📈 Monitoring - <a href='/ui/dashboard'>Back</a></h1>"

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("ui_server:app", host="0.0.0.0", port=3000)