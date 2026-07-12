/**
 * test-pipeline.js
 * ==================
 * E2E test toàn bộ pipeline với sample data.
 * Chạy với: npm run test-pipeline
 */

import 'dotenv/config';
import chalk from 'chalk';
import ora from 'ora';
import { SheetsClient, STATUSES } from './update-sheets.js';
import { NotionArchiver } from './archive-to-notion.js';
import fs from 'fs/promises';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');

// ============================================================
// TEST SUITES
// ============================================================

async function runTests() {
  console.log(chalk.bold.cyan('\n╔══════════════════════════════════════════╗'));
  console.log(chalk.bold.cyan('║   AI CONTENT WORKFLOW - PIPELINE TEST    ║'));
  console.log(chalk.bold.cyan('╚══════════════════════════════════════════╝\n'));

  const results = {
    passed: 0,
    failed: 0,
    warnings: 0,
    details: [],
  };

  // ── Test 1: Environment Variables ──────────────────────────
  await runTest('🔑 Kiểm tra Environment Variables', async () => {
    const required = ['OPENROUTER_API_KEY'];
    const optional = [
      'GOOGLE_SHEETS_ID', 'GOOGLE_SERVICE_ACCOUNT_EMAIL', 'GOOGLE_PRIVATE_KEY',
      'NOTION_API_KEY', 'NOTION_DATABASE_ID',
      'N8N_WEBHOOK_URL',
    ];

    const missing = required.filter(key =>
      !process.env[key] || process.env[key].includes('your_') || process.env[key].includes('_here')
    );

    const missingOptional = optional.filter(key =>
      !process.env[key] || process.env[key].includes('your_') || process.env[key].includes('_here')
    );

    if (missing.length > 0) {
      throw new Error(`Thiếu required env vars: ${missing.join(', ')}`);
    }

    if (missingOptional.length > 0) {
      return `Required env OK; optional dry-run mode: ${missingOptional.join(', ')}`;
    }

    return 'Tất cả env vars OK';
  }, results);

  // ── Test 2: Prompt Files ───────────────────────────────────
  await runTest('📝 Kiểm tra Prompt Templates', async () => {
    const promptFiles = [
      'outline-generator.md',
      'blog-draft-writer.md',
      'linkedin-post.md',
      'youtube-script.md',
      'social-caption.md',
      'email-newsletter.md',
      'product-description.md',
      'seo-optimizer.md',
    ];

    const missing = [];
    for (const file of promptFiles) {
      try {
        await fs.access(path.join(ROOT, 'prompts', file));
      } catch {
        missing.push(file);
      }
    }

    if (missing.length > 0) {
      throw new Error(`Thiếu prompt files: ${missing.join(', ')}`);
    }

    return `${promptFiles.length}/${promptFiles.length} prompt files OK`;
  }, results);

  // ── Test 3: OpenRouter API Connection ──────────────────────
  await runTest('🤖 Kiểm tra OpenRouter API', async () => {
    const apiKey = process.env.OPENROUTER_API_KEY;

    if (!apiKey || apiKey.includes('your_')) {
      return { warning: 'API key chưa cấu hình. Bỏ qua test.' };
    }

    const { default: axios } = await import('axios');
    const response = await axios.get('https://openrouter.ai/api/v1/models', {
      headers: { 'Authorization': `Bearer ${apiKey}` },
      timeout: 10000,
    });

    const models = response.data?.data?.length || 0;
    return `Connected! ${models} models available`;
  }, results);

  // ── Test 4: Google Sheets Client ───────────────────────────
  await runTest('📊 Kiểm tra Google Sheets Client', async () => {
    const { data, stats } = await withSuppressedDryRunWarnings(async () => {
      const sheets = new SheetsClient();
      const data = await sheets.getPipelineData();
      const stats = await sheets.getStats();
      return { data, stats };
    });

    return `${data.length} rows, ${Object.keys(stats.byStatus).length} statuses`;
  }, results);

  // ── Test 5: Notion Client ──────────────────────────────────
  await runTest('📓 Kiểm tra Notion Client', async () => {
    const notion = await withSuppressedDryRunWarnings(async () => new NotionArchiver());

    if (notion.dryRun) {
      return 'Notion dry-run OK';
    }

    // Test query database
    const response = await notion.notion.databases.query({
      database_id: notion.databaseId,
      page_size: 1,
    });

    return `Notion connected! Database có ${response.results?.length || 0} pages`;
  }, results);

  // ── Test 6: Content Generator (dry run) ────────────────────
  await runTest('⚡ Test Content Generation (dry run)', async () => {
    const apiKey = process.env.OPENROUTER_API_KEY;

    if (!apiKey || apiKey.includes('your_')) {
      return { warning: 'API key chưa cấu hình. Bỏ qua.' };
    }

    // Test gọi API với prompt đơn giản
    const { default: axios } = await import('axios');
    const response = await axios.post(
      'https://openrouter.ai/api/v1/chat/completions',
      {
        model: process.env.FALLBACK_AI_MODEL || 'openai/gpt-4o-mini',
        messages: [{ role: 'user', content: 'Trả lời đúng 5 từ: "Pipeline test thành công rồi"' }],
        max_tokens: 20,
      },
      {
        headers: {
          'Authorization': `Bearer ${apiKey}`,
          'Content-Type': 'application/json',
        },
        timeout: 15000,
      }
    );

    const reply = response.data?.choices?.[0]?.message?.content || '';
    const tokens = response.data?.usage?.total_tokens || 0;

    return `API OK! Response: "${reply.trim()}" (${tokens} tokens)`;
  }, results);

  // ── Test 7: Sample Data ────────────────────────────────────
  await runTest('🗂️  Kiểm tra Sample Data', async () => {
    const samplePath = path.join(ROOT, 'tests', 'sample-data.json');
    try {
      const data = JSON.parse(await fs.readFile(samplePath, 'utf-8'));
      const count = Array.isArray(data) ? data.length : 0;

      if (count < 20) {
        return { warning: `Chỉ có ${count}/20+ sample entries` };
      }

      return `${count} sample entries OK`;
    } catch {
      return { warning: 'sample-data.json chưa tồn tại' };
    }
  }, results);

  // ── Test 8: n8n Webhook (nếu có) ──────────────────────────
  await runTest('🔗 Kiểm tra n8n Webhook', async () => {
    const webhookUrl = process.env.N8N_WEBHOOK_URL;

    if (!webhookUrl || webhookUrl.includes('localhost')) {
      return 'n8n webhook dry-run/local OK';
    }

    const { default: axios } = await import('axios');
    try {
      await axios.post(webhookUrl, { test: true, timestamp: new Date().toISOString() }, { timeout: 5000 });
      return 'n8n webhook responded OK';
    } catch (err) {
      return { warning: `n8n không response: ${err.message}` };
    }
  }, results);

  // ── Final Report ───────────────────────────────────────────
  printFinalReport(results);
}

// ============================================================
// HELPERS
// ============================================================

async function runTest(name, testFn, results) {
  const spinner = ora(name).start();

  try {
    const result = await testFn();

    if (result?.warning) {
      spinner.warn(chalk.yellow(`${name} — ⚠️  ${result.warning}`));
      results.warnings++;
      results.details.push({ name, status: 'warning', message: result.warning });
    } else {
      spinner.succeed(chalk.green(`${name} — ${result}`));
      results.passed++;
      results.details.push({ name, status: 'passed', message: result });
    }
  } catch (err) {
    spinner.fail(chalk.red(`${name} — ❌ ${err.message}`));
    results.failed++;
    results.details.push({ name, status: 'failed', message: err.message });
  }
}

async function withSuppressedDryRunWarnings(fn) {
  const originalWarn = console.warn;
  console.warn = (...args) => {
    const message = args.join(' ');
    if (message.includes('dry-run') || message.includes('chưa cấu hình')) return;
    originalWarn(...args);
  };

  try {
    return await fn();
  } finally {
    console.warn = originalWarn;
  }
}

function printFinalReport(results) {
  const total = results.passed + results.failed + results.warnings;

  console.log('\n' + chalk.bold('═══════════════════════════════════════════'));
  console.log(chalk.bold('  📋 KẾT QUẢ TEST'));
  console.log(chalk.bold('═══════════════════════════════════════════'));
  console.log(chalk.green(`  ✅ Passed:   ${results.passed}/${total}`));
  console.log(chalk.yellow(`  ⚠️  Warnings: ${results.warnings}/${total}`));
  console.log(chalk.red(`  ❌ Failed:   ${results.failed}/${total}`));
  console.log('');

  if (results.failed > 0) {
    console.log(chalk.red('  LỖI CẦN FIX:'));
    results.details
      .filter(d => d.status === 'failed')
      .forEach(d => console.log(chalk.red(`  • ${d.name}: ${d.message}`)));
    console.log('');
  }

  if (results.warnings > 0) {
    console.log(chalk.yellow('  CẢNH BÁO (không bắt buộc fix để chạy):'));
    results.details
      .filter(d => d.status === 'warning')
      .forEach(d => console.log(chalk.yellow(`  • ${d.name}: ${d.message}`)));
    console.log('');
  }

  if (results.failed === 0) {
    console.log(chalk.bold.green('  🎉 Pipeline sẵn sàng chạy!'));
  } else {
    console.log(chalk.bold.red('  🚨 Fix các lỗi trên trước khi chạy pipeline.'));
  }

  console.log(chalk.bold('═══════════════════════════════════════════\n'));
}

runTests().catch(err => {
  console.error(chalk.red('Lỗi nghiêm trọng:', err));
  process.exit(1);
});
