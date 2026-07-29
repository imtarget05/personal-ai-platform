/* ════════════════════════════════════════════════════════════════
   video.js — Video creation handlers (simulated)
   B-weight: ⭐⭐⭐ — video generation is simulated, B: local→proxy
   ════════════════════════════════════════════════════════════════ */
import { json, corsHeaders, getBAnnotation } from './utils.js';

const getVideoStore = () => {
  if (!globalThis.videoStore) globalThis.videoStore = new Map();
  return globalThis.videoStore;
};

/* ── POST /api/v1/video/create ── */
export async function handleVideoCreate(request, env) {
  const b = await request.json();
  const start = Date.now();
  const jobId = crypto.randomUUID().slice(0, 12);
  const store = getVideoStore();

  store.set(jobId, {
    jobId, status: 'queued', progress: 0,
    topic: b.topic || 'Untitled',
    outputUrl: '',
    stage: 'init',
    updatedAt: Date.now(),
  });

  /* B: video generation is simulated (no actual AI video model on CF) */
  const bAnnotation = { local: 'local', cloudflare: 'simulated', reduction: 'simulated' };
  console.log(`[B-ann] feature=video_create topic=${b.topic} jobId=${jobId}`);

  // Simulate processing stages
  setTimeout(() => { const j = store.get(jobId); if (j) { j.status = 'processing'; j.stage = 'script'; } }, 1500);
  setTimeout(() => { const j = store.get(jobId); if (j) { j.status = 'processing'; j.progress = 35; j.stage = 'audio'; } }, 4000);
  setTimeout(() => { const j = store.get(jobId); if (j) { j.status = 'processing'; j.progress = 70; j.stage = 'render'; } }, 7000);
  setTimeout(() => {
    const j = store.get(jobId);
    if (j) {
      j.status = 'COMPLETED';
      j.progress = 100;
      j.stage = 'done';
      j.outputUrl = `https://personal-ai-platform-api.mainguyenbinhtan2005.workers.dev/api/v1/video/demo.mp4`;
    }
  }, 10000);

  return json(store.get(jobId), 200, bAnnotation);
}

/* ── GET /api/v1/video/jobs/:id ── */
export async function handleVideoJobs(request, env) {
  const jobId = request.url.split('/').pop();
  const store = getVideoStore();
  const job = store.get(jobId);

  if (!job) {
    return json({ jobId, status: 'queued', outputUrl: '', progress: 0, stage: 'unknown' });
  }

  return json(job);
}
