/**
 * generate-content.js
 * =====================
 * Script chính để sinh content tự động qua OpenRouter API.
 * 
 * Hỗ trợ 6 loại content:
 *   - blog        : Blog post 1000-2000 từ
 *   - linkedin    : LinkedIn post 300-500 từ
 *   - youtube     : YouTube script có hook + body + CTA
 *   - caption     : Facebook/Instagram caption
 *   - email       : Email newsletter
 *   - product     : Product description e-commerce
 * 
 * Cách dùng:
 *   node scripts/generate-content.js --topic "..." --keywords "..." --type blog
 *   node scripts/generate-content.js --input tests/sample-data.json
 */

import 'dotenv/config';
import axios from 'axios';
import fs from 'fs/promises';
import path from 'path';
import { fileURLToPath } from 'url';
import chalk from 'chalk';
import ora from 'ora';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');

// ============================================================
// CONFIG
// ============================================================
const CONFIG = {
  apiKey: process.env.OPENROUTER_API_KEY,
  baseUrl: process.env.OPENROUTER_BASE_URL || 'https://openrouter.ai/api/v1',
  defaultModel: process.env.DEFAULT_AI_MODEL || 'anthropic/claude-3.5-sonnet',
  fallbackModel: process.env.FALLBACK_AI_MODEL || 'openai/gpt-4o-mini',
  maxTokensOutline: parseInt(process.env.MAX_TOKENS_OUTLINE) || 1000,
  maxTokensDraft: parseInt(process.env.MAX_TOKENS_DRAFT) || 3000,
  maxTokensSEO: parseInt(process.env.MAX_TOKENS_SEO) || 500,
  rateLimitDelay: parseInt(process.env.API_RATE_LIMIT_DELAY) || 1000,
};

// ============================================================
// CONTENT TYPE CONFIGS
// ============================================================
const CONTENT_TYPES = {
  blog: {
    name: 'Blog Post',
    wordCount: '1000-2000 từ',
    outline_prompt_file: 'outline-generator.md',
    draft_prompt_file: 'blog-draft-writer.md',
    maxTokensDraft: 3500,
  },
  linkedin: {
    name: 'LinkedIn Post',
    wordCount: '300-500 từ',
    outline_prompt_file: 'outline-generator.md',
    draft_prompt_file: 'linkedin-post.md',
    maxTokensDraft: 800,
  },
  youtube: {
    name: 'YouTube Script',
    wordCount: '1500-2500 từ',
    outline_prompt_file: 'outline-generator.md',
    draft_prompt_file: 'youtube-script.md',
    maxTokensDraft: 4000,
  },
  caption: {
    name: 'Social Media Caption',
    wordCount: '100-200 từ',
    outline_prompt_file: null,
    draft_prompt_file: 'social-caption.md',
    maxTokensDraft: 400,
  },
  email: {
    name: 'Email Newsletter',
    wordCount: '400-800 từ',
    outline_prompt_file: 'outline-generator.md',
    draft_prompt_file: 'email-newsletter.md',
    maxTokensDraft: 1200,
  },
  product: {
    name: 'Product Description',
    wordCount: '200-400 từ',
    outline_prompt_file: null,
    draft_prompt_file: 'product-description.md',
    maxTokensDraft: 600,
  },
};

// ============================================================
// OPENROUTER API CLIENT
// ============================================================
class OpenRouterClient {
  constructor() {
    if (!CONFIG.apiKey || CONFIG.apiKey === 'your_openrouter_api_key_here') {
      throw new Error(
        chalk.red('❌ OPENROUTER_API_KEY chưa được cấu hình!\n') +
        chalk.yellow('   Hãy tạo file .env từ .env.example và điền API key vào.')
      );
    }

    this.client = axios.create({
      baseURL: CONFIG.baseUrl,
      headers: {
        'Authorization': `Bearer ${CONFIG.apiKey}`,
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://ai-content-workflow.local',
        'X-Title': 'AI Content Workflow System',
      },
      timeout: 60000,
    });

    this.totalTokensUsed = 0;
    this.totalCost = 0;
  }

  /**
   * Gọi API với retry logic
   */
  async chat(messages, options = {}) {
    const {
      model = CONFIG.defaultModel,
      maxTokens = 2000,
      temperature = 0.7,
      retries = 3,
    } = options;

    for (let attempt = 1; attempt <= retries; attempt++) {
      try {
        const response = await this.client.post('/chat/completions', {
          model,
          messages,
          max_tokens: maxTokens,
          temperature,
        });

        const { choices, usage } = response.data;
        const content = choices[0]?.message?.content || '';
        const tokens = usage?.total_tokens || 0;

        // Track usage
        this.totalTokensUsed += tokens;
        this.totalCost += this.estimateCost(model, usage);

        return {
          content,
          tokens,
          model,
          usage,
        };
      } catch (error) {
        const isLastAttempt = attempt === retries;
        const status = error.response?.status;

        if (status === 429 || status === 503) {
          // Rate limit hoặc service unavailable
          const delay = attempt * 2000;
          if (!isLastAttempt) {
            console.log(chalk.yellow(`  ⏳ Rate limit, thử lại sau ${delay/1000}s... (lần ${attempt}/${retries})`));
            await sleep(delay);
            continue;
          }
        }

        if (!isLastAttempt && model !== CONFIG.fallbackModel) {
          console.log(chalk.yellow(`  ⚠️  ${model} lỗi, chuyển sang fallback model...`));
          return this.chat(messages, { ...options, model: CONFIG.fallbackModel, retries: 1 });
        }

        throw new Error(`OpenRouter API lỗi: ${error.response?.data?.error?.message || error.message}`);
      }
    }
  }

  estimateCost(model, usage) {
    // Chi phí ước tính (USD per 1M tokens) - cập nhật theo openrouter.ai/models
    const pricing = {
      'anthropic/claude-3.5-sonnet': { input: 3, output: 15 },
      'openai/gpt-4o': { input: 5, output: 15 },
      'openai/gpt-4o-mini': { input: 0.15, output: 0.6 },
      'google/gemini-pro-1.5': { input: 1.25, output: 5 },
    };

    const p = pricing[model] || { input: 5, output: 15 };
    const inputCost = (usage?.prompt_tokens || 0) * p.input / 1_000_000;
    const outputCost = (usage?.completion_tokens || 0) * p.output / 1_000_000;
    return inputCost + outputCost;
  }
}

// ============================================================
// PROMPT LOADER
// ============================================================
async function loadPrompt(filename) {
  const promptPath = path.join(ROOT, 'prompts', filename);
  try {
    return await fs.readFile(promptPath, 'utf-8');
  } catch {
    throw new Error(`Không tìm thấy prompt file: ${filename}`);
  }
}

function buildPromptFromTemplate(template, variables) {
  return template.replace(/\{\{(\w+)\}\}/g, (_, key) => variables[key] || `[${key}]`);
}

// ============================================================
// CONTENT GENERATOR
// ============================================================
class ContentGenerator {
  constructor() {
    this.ai = new OpenRouterClient();
  }

  /**
   * Generate toàn bộ content qua multi-step pipeline
   */
  async generate(options) {
    const {
      topic,
      keywords,
      type = 'blog',
      model,
      extraInstructions = '',
    } = options;

    const contentType = CONTENT_TYPES[type];
    if (!contentType) {
      throw new Error(`Loại content không hợp lệ: ${type}. Chọn: ${Object.keys(CONTENT_TYPES).join(', ')}`);
    }

    console.log(chalk.bold('\n🚀 Bắt đầu generate content...'));
    console.log(chalk.gray(`   📝 Topic: ${topic}`));
    console.log(chalk.gray(`   🏷️  Keywords: ${keywords}`));
    console.log(chalk.gray(`   📌 Type: ${contentType.name}`));
    console.log(chalk.gray(`   🤖 Model: ${model || CONFIG.defaultModel}`));
    console.log('');

    const result = {
      topic,
      keywords,
      type,
      contentType: contentType.name,
      model: model || CONFIG.defaultModel,
      timestamp: new Date().toISOString(),
      stages: {},
    };

    // Stage 1: Generate Outline (nếu loại content cần outline)
    if (contentType.outline_prompt_file) {
      result.stages.outline = await this.generateOutline({
        topic, keywords, type, model, extraInstructions, contentType,
      });
    }

    // Stage 2: Generate Draft
    result.stages.draft = await this.generateDraft({
      topic, keywords, type, model, extraInstructions, contentType,
      outline: result.stages.outline?.content || null,
    });

    // Stage 3: SEO Optimization
    result.stages.seo = await this.optimizeSEO({
      topic, keywords, draft: result.stages.draft.content, model,
    });

    // Tổng kết
    result.totalTokens = this.ai.totalTokensUsed;
    result.totalCostUSD = this.ai.totalCost;

    return result;
  }

  async generateOutline({ topic, keywords, type, model, extraInstructions, contentType }) {
    const spinner = ora('Đang sinh outline...').start();

    try {
      const template = await loadPrompt('outline-generator.md');
      const prompt = buildPromptFromTemplate(template, {
        topic,
        keywords,
        content_type: contentType.name,
        word_count: contentType.wordCount,
        extra_instructions: extraInstructions,
      });

      const response = await this.ai.chat(
        [{ role: 'user', content: prompt }],
        { model, maxTokens: CONFIG.maxTokensOutline }
      );

      spinner.succeed(chalk.green(`✅ Outline sinh xong (${response.tokens} tokens)`));
      await sleep(CONFIG.rateLimitDelay);

      return {
        content: response.content,
        tokens: response.tokens,
        model: response.model,
      };
    } catch (err) {
      spinner.fail(chalk.red('❌ Lỗi sinh outline'));
      throw err;
    }
  }

  async generateDraft({ topic, keywords, type, model, extraInstructions, contentType, outline }) {
    const spinner = ora('Đang viết bản nháp...').start();

    try {
      const template = await loadPrompt(contentType.draft_prompt_file);
      const prompt = buildPromptFromTemplate(template, {
        topic,
        keywords,
        outline: outline || 'Tự tạo cấu trúc phù hợp',
        word_count: contentType.wordCount,
        extra_instructions: extraInstructions,
      });

      const response = await this.ai.chat(
        [{ role: 'user', content: prompt }],
        { model, maxTokens: contentType.maxTokensDraft }
      );

      spinner.succeed(chalk.green(`✅ Bản nháp xong (${response.tokens} tokens)`));
      await sleep(CONFIG.rateLimitDelay);

      return {
        content: response.content,
        tokens: response.tokens,
        model: response.model,
      };
    } catch (err) {
      spinner.fail(chalk.red('❌ Lỗi viết bản nháp'));
      throw err;
    }
  }

  async optimizeSEO({ topic, keywords, draft, model }) {
    const spinner = ora('Đang tối ưu SEO...').start();

    try {
      const template = await loadPrompt('seo-optimizer.md');
      const prompt = buildPromptFromTemplate(template, {
        topic,
        keywords,
        draft: draft.substring(0, 2000), // Chỉ gửi phần đầu để tối ưu
      });

      const response = await this.ai.chat(
        [{ role: 'user', content: prompt }],
        { model, maxTokens: CONFIG.maxTokensSEO }
      );

      spinner.succeed(chalk.green(`✅ SEO optimization xong (${response.tokens} tokens)`));

      return {
        content: response.content,
        tokens: response.tokens,
        model: response.model,
      };
    } catch (err) {
      spinner.fail(chalk.red('❌ Lỗi SEO optimization'));
      throw err;
    }
  }
}

// ============================================================
// OUTPUT HELPERS
// ============================================================
async function saveOutput(result, outputDir) {
  const timestamp = new Date().toISOString().replace(/[:.]/g, '-').substring(0, 19);
  const slug = result.topic.toLowerCase()
    .replace(/[àáạảãâầấậẩẫăằắặẳẵ]/g, 'a')
    .replace(/[èéẹẻẽêềếệểễ]/g, 'e')
    .replace(/[ìíịỉĩ]/g, 'i')
    .replace(/[òóọỏõôồốộổỗơờớợởỡ]/g, 'o')
    .replace(/[ùúụủũưừứựửữ]/g, 'u')
    .replace(/[ỳýỵỷỹ]/g, 'y')
    .replace(/đ/g, 'd')
    .replace(/\s+/g, '-')
    .replace(/[^a-z0-9-]/g, '')
    .substring(0, 50);

  const filename = `${timestamp}-${slug}.json`;
  const outputPath = path.join(outputDir || path.join(ROOT, 'tests', 'outputs'), filename);

  await fs.mkdir(path.dirname(outputPath), { recursive: true });
  await fs.writeFile(outputPath, JSON.stringify(result, null, 2), 'utf-8');

  return outputPath;
}

function printSummary(result) {
  console.log('\n' + chalk.bold.cyan('═══════════════════════════════════════'));
  console.log(chalk.bold.cyan('  📊 KẾT QUẢ GENERATE CONTENT'));
  console.log(chalk.bold.cyan('═══════════════════════════════════════'));
  console.log(chalk.white(`  📝 Topic: ${result.topic}`));
  console.log(chalk.white(`  🏷️  Type: ${result.contentType}`));
  console.log(chalk.white(`  🤖 Model: ${result.model}`));
  console.log(chalk.white(`  ⏰ Thời gian: ${result.timestamp}`));
  console.log('');
  
  const stages = result.stages;
  if (stages.outline) {
    console.log(chalk.green(`  ✅ Outline: ${stages.outline.tokens} tokens`));
  }
  if (stages.draft) {
    const wordCount = stages.draft.content.split(/\s+/).length;
    console.log(chalk.green(`  ✅ Draft: ${stages.draft.tokens} tokens (~${wordCount} từ)`));
  }
  if (stages.seo) {
    console.log(chalk.green(`  ✅ SEO Meta: ${stages.seo.tokens} tokens`));
  }

  console.log('');
  console.log(chalk.yellow(`  💰 Tổng tokens: ${result.totalTokens}`));
  console.log(chalk.yellow(`  💵 Chi phí: $${result.totalCostUSD.toFixed(6)} USD`));
  console.log(chalk.bold.cyan('═══════════════════════════════════════\n'));
}

// ============================================================
// CLI PARSER
// ============================================================
function parseArgs(args) {
  const result = {};
  for (let i = 0; i < args.length; i++) {
    if (args[i].startsWith('--')) {
      const key = args[i].substring(2);
      result[key] = args[i + 1] || true;
      i++;
    }
  }
  return result;
}

// ============================================================
// UTILITIES
// ============================================================
function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

// ============================================================
// MAIN
// ============================================================
async function main() {
  const args = parseArgs(process.argv.slice(2));

  // Nếu có --input file JSON, đọc từ file
  if (args.input) {
    const inputData = JSON.parse(await fs.readFile(args.input, 'utf-8'));
    const items = Array.isArray(inputData) ? inputData : [inputData];

    console.log(chalk.bold(`\n📦 Batch mode: ${items.length} items`));

    const generator = new ContentGenerator();
    const results = [];

    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      console.log(chalk.bold.blue(`\n[${i + 1}/${items.length}] ${item.topic}`));

      try {
        const result = await generator.generate(item);
        printSummary(result);
        const savedPath = await saveOutput(result);
        console.log(chalk.gray(`  💾 Đã lưu: ${savedPath}`));
        results.push({ ...result, status: 'success', outputFile: savedPath });
      } catch (err) {
        console.error(chalk.red(`  ❌ Lỗi: ${err.message}`));
        results.push({ topic: item.topic, status: 'error', error: err.message });
      }

      // Delay giữa các items để tránh rate limit
      if (i < items.length - 1) await sleep(2000);
    }

    // Lưu batch report
    const reportPath = path.join(ROOT, 'tests', `batch-report-${Date.now()}.json`);
    await fs.mkdir(path.dirname(reportPath), { recursive: true });
    await fs.writeFile(reportPath, JSON.stringify(results, null, 2));
    console.log(chalk.green(`\n✅ Batch hoàn tất! Report: ${reportPath}`));

    return;
  }

  // Single content generation
  if (!args.topic) {
    console.error(chalk.red('❌ Cần có --topic'));
    console.log(chalk.yellow('\nCách dùng:'));
    console.log('  node scripts/generate-content.js --topic "Chủ đề" --keywords "từ khóa 1, từ khóa 2" --type blog');
    console.log('\nLoại content hỗ trợ: blog, linkedin, youtube, caption, email, product');
    process.exit(1);
  }

  const generator = new ContentGenerator();

  try {
    const result = await generator.generate({
      topic: args.topic,
      keywords: args.keywords || '',
      type: args.type || 'blog',
      model: args.model,
      extraInstructions: args.instructions || '',
    });

    printSummary(result);

    // In preview bản nháp
    if (!args.quiet) {
      console.log(chalk.bold('\n📄 PREVIEW BẢN NHÁP (500 ký tự đầu):'));
      console.log(chalk.gray('─'.repeat(50)));
      console.log(result.stages.draft?.content?.substring(0, 500) + '...');
      console.log(chalk.gray('─'.repeat(50)));

      if (result.stages.seo) {
        console.log(chalk.bold('\n🔍 SEO OPTIMIZATION:'));
        console.log(result.stages.seo.content);
      }
    }

    const savedPath = await saveOutput(result);
    console.log(chalk.green(`\n✅ Đã lưu output tại: ${savedPath}`));

  } catch (err) {
    console.error(chalk.red(`\n❌ Lỗi: ${err.message}`));
    process.exit(1);
  }
}

main();
