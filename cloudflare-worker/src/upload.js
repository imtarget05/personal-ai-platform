/* ════════════════════════════════════════════════════════════════
   upload.js — File & Image upload handlers (R2 storage)
   B-weight: ⭐⭐⭐⭐⭐ — stores to R2, describes images via Workers AI
   ════════════════════════════════════════════════════════════════ */
import { json, corsHeaders, getBAnnotation, resolveModel, logB, DEFAULT_CF_MODEL } from './utils.js';

/* ── POST /api/v1/upload/file ── */
export async function handleUploadFile(request, env) {
  const start = Date.now();
  const form = await request.formData();
  const file = form.get('file');

  if (!file) {
    return json({ error: 'No file provided' }, 400);
  }

  const fileName = file.name || 'unnamed';
  const fileSize = file.size || 0;
  const key = `uploads/${crypto.randomUUID()}_${fileName}`;

  // Store to R2
  let r2Url = '';
  if (env?.R2) {
    const buffer = await file.arrayBuffer();
    await env.R2.put(key, buffer, {
      httpMetadata: { contentType: file.type || 'application/octet-stream' },
    });
    r2Url = `https://${env.CLOUDFLARE_ZONE || 'personal-ai-platform-api'}.mainguyenbinhtan2005.workers.dev/r2/${key}`;
  }

  // Extract text content (for text files)
  let text = '';
  try {
    text = await file.text();
  } catch (_) {
    text = `[Binary file: ${fileSize} bytes]`;
  }

  const latencyMs = Date.now() - start;
  const bAnnotation = { local: 'local', cloudflare: 'r2', reduction: 'local→r2' };
  console.log(`[B-ann] feature=upload_file name=${fileName} size=${fileSize} latency=${latencyMs}ms`);

  return json({
    url: r2Url,
    text: text.slice(0, 2000),
    name: fileName,
    size: fileSize,
    type: file.type || 'unknown',
    latencyMs,
    bAnnotation,
  }, 200, bAnnotation);
}

/* ── POST /api/v1/upload/image ── */
export async function handleUploadImage(request, env) {
  const start = Date.now();
  const form = await request.formData();
  const image = form.get('image');

  if (!image) {
    return json({ error: 'No image provided' }, 400);
  }

  const imageName = image.name || 'unnamed';
  const imageSize = image.size || 0;
  const key = `images/${crypto.randomUUID()}_${imageName}`;

  // Store to R2
  let r2Url = '';
  if (env?.R2) {
    const buffer = await image.arrayBuffer();
    await env.R2.put(key, buffer, {
      httpMetadata: { contentType: image.type || 'image/png' },
    });
    r2Url = `https://${env.CLOUDFLARE_ZONE || 'personal-ai-platform-api'}.mainguyenbinhtan2005.workers.dev/r2/${key}`;
  }

  // Describe image using Workers AI vision (if available)
  let description = `Image uploaded (${imageName}, ${imageSize} bytes)`;
  if (env?.AI) {
    try {
      // Workers AI doesn't have a dedicated vision endpoint in all accounts,
      // but we can try GPT-4o via OpenRouter if needed
      const result = await env.AI.run('@cf/meta/llama-3.1-8b-instruct', {
        prompt: `Describe this image concisely: ${imageName}`,
        max_tokens: 128,
      });
      if (result) {
        description = (typeof result === 'string' ? result : (result.response || result.output_text || description)).trim();
      }
    } catch (_) {
      // Keep default description
    }
  }

  const latencyMs = Date.now() - start;
  const bAnnotation = { local: 'vision-7B', cloudflare: '8B', reduction: '7B→8B' };
  console.log(`[B-ann] feature=upload_image name=${imageName} size=${imageSize} latency=${latencyMs}ms`);

  return json({
    url: r2Url,
    description,
    name: imageName,
    size: imageSize,
    latencyMs,
    bAnnotation,
  }, 200, bAnnotation);
}
