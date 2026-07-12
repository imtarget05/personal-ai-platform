/**
 * archive-to-notion.js
 * =====================
 * Lưu content final vào Notion database.
 * 
 * Cách dùng:
 *   import { NotionArchiver } from './archive-to-notion.js';
 *   const notion = new NotionArchiver();
 *   await notion.archiveContent({ contentId, topic, draft, seo, ... });
 */

import 'dotenv/config';
import { Client } from '@notionhq/client';
import chalk from 'chalk';

export class NotionArchiver {
  constructor() {
    this.databaseId = process.env.NOTION_DATABASE_ID;
    this.apiKey = process.env.NOTION_API_KEY;

    if (!this.apiKey || this.apiKey === 'secret_your_notion_api_key_here') {
      console.warn(chalk.yellow('⚠️  Notion API chưa cấu hình. Chạy ở chế độ dry-run.'));
      this.dryRun = true;
      return;
    }

    this.notion = new Client({ auth: this.apiKey });
    this.dryRun = false;
  }

  /**
   * Lưu một content vào Notion database
   */
  async archiveContent(data) {
    const {
      contentId,
      topic,
      keywords,
      contentType,
      aiModel,
      outline,
      draft,
      seoMeta,
      tokensUsed,
      costUSD,
      sheetsUrl,
      publishedUrl,
    } = data;

    if (this.dryRun) {
      console.log(chalk.gray(`[DRY RUN] Would archive to Notion: ${topic}`));
      return { url: 'https://notion.so/dry-run-page-id' };
    }

    try {
      // Tạo page trong Notion database
      const page = await this.notion.pages.create({
        parent: { database_id: this.databaseId },
        
        // Properties của database
        properties: {
          'Tên Content': {
            title: [{ text: { content: topic } }],
          },
          'ID': {
            rich_text: [{ text: { content: contentId || '' } }],
          },
          'Loại Content': {
            select: { name: contentType || 'Blog Post' },
          },
          'Từ Khóa': {
            rich_text: [{ text: { content: keywords || '' } }],
          },
          'AI Model': {
            select: { name: aiModel || 'claude-3.5-sonnet' },
          },
          'Status': {
            select: { name: 'Archived' },
          },
          'Tokens Dùng': {
            number: tokensUsed || 0,
          },
          'Chi Phí (USD)': {
            number: costUSD || 0,
          },
          'Ngày Tạo': {
            date: { start: new Date().toISOString().split('T')[0] },
          },
          'Google Sheets': {
            url: sheetsUrl || null,
          },
          'URL Publish': {
            url: publishedUrl || null,
          },
        },

        // Nội dung page (blocks)
        children: [
          // SEO Meta Section
          ...(seoMeta ? this.buildSEOSection(seoMeta) : []),
          
          // Outline Section
          ...(outline ? this.buildOutlineSection(outline) : []),
          
          // Draft Section
          ...(draft ? this.buildDraftSection(draft) : []),
        ],
      });

      console.log(chalk.green(`✅ Đã lưu vào Notion: ${page.url}`));
      return { url: page.url, pageId: page.id };

    } catch (err) {
      console.error(chalk.red('❌ Notion lỗi:', err.message));
      throw err;
    }
  }

  buildSEOSection(seoMeta) {
    return [
      {
        object: 'block',
        type: 'heading_2',
        heading_2: {
          rich_text: [{ type: 'text', text: { content: '🔍 SEO Metadata' } }],
        },
      },
      {
        object: 'block',
        type: 'code',
        code: {
          language: 'plain text',
          rich_text: [{ type: 'text', text: { content: seoMeta } }],
        },
      },
      { object: 'block', type: 'divider', divider: {} },
    ];
  }

  buildOutlineSection(outline) {
    return [
      {
        object: 'block',
        type: 'heading_2',
        heading_2: {
          rich_text: [{ type: 'text', text: { content: '📋 Outline' } }],
        },
      },
      ...this.splitIntoParagraphs(outline),
      { object: 'block', type: 'divider', divider: {} },
    ];
  }

  buildDraftSection(draft) {
    return [
      {
        object: 'block',
        type: 'heading_2',
        heading_2: {
          rich_text: [{ type: 'text', text: { content: '📝 Bản Nháp' } }],
        },
      },
      ...this.splitIntoParagraphs(draft),
    ];
  }

  /**
   * Chia text dài thành blocks paragraph (Notion giới hạn 2000 ký tự/block)
   */
  splitIntoParagraphs(text) {
    const chunks = [];
    const paragraphs = text.split('\n\n');

    for (const para of paragraphs) {
      if (!para.trim()) continue;

      // Chia thành chunks tối đa 2000 ký tự
      const chunkSize = 1900;
      for (let i = 0; i < para.length; i += chunkSize) {
        chunks.push({
          object: 'block',
          type: 'paragraph',
          paragraph: {
            rich_text: [{
              type: 'text',
              text: { content: para.substring(i, i + chunkSize) },
            }],
          },
        });
      }
    }

    return chunks.slice(0, 100); // Notion giới hạn 100 blocks/request
  }

  /**
   * Tạo template database trong Notion (chạy 1 lần khi setup)
   */
  async createDatabase(parentPageId) {
    if (this.dryRun) {
      console.log(chalk.gray('[DRY RUN] Would create Notion database'));
      return;
    }

    const db = await this.notion.databases.create({
      parent: { page_id: parentPageId || process.env.NOTION_PARENT_PAGE_ID },
      title: [{ type: 'text', text: { content: 'AI Content Pipeline' } }],
      properties: {
        'Tên Content': { title: {} },
        'ID': { rich_text: {} },
        'Loại Content': {
          select: {
            options: [
              { name: 'Blog Post', color: 'blue' },
              { name: 'LinkedIn Post', color: 'green' },
              { name: 'YouTube Script', color: 'red' },
              { name: 'Social Caption', color: 'pink' },
              { name: 'Email Newsletter', color: 'orange' },
              { name: 'Product Description', color: 'purple' },
            ],
          },
        },
        'Status': {
          select: {
            options: [
              { name: 'Pending', color: 'gray' },
              { name: 'Generating', color: 'yellow' },
              { name: 'Draft Ready', color: 'blue' },
              { name: 'In Review', color: 'orange' },
              { name: 'Approved', color: 'green' },
              { name: 'Published', color: 'green' },
              { name: 'Archived', color: 'purple' },
            ],
          },
        },
        'Từ Khóa': { rich_text: {} },
        'AI Model': {
          select: {
            options: [
              { name: 'claude-3.5-sonnet', color: 'purple' },
              { name: 'gpt-4o', color: 'green' },
              { name: 'gpt-4o-mini', color: 'blue' },
              { name: 'gemini-pro-1.5', color: 'red' },
            ],
          },
        },
        'Tokens Dùng': { number: { format: 'number' } },
        'Chi Phí (USD)': { number: { format: 'dollar' } },
        'Ngày Tạo': { date: {} },
        'Google Sheets': { url: {} },
        'URL Publish': { url: {} },
      },
    });

    console.log(chalk.green(`✅ Đã tạo Notion database: ${db.url}`));
    console.log(chalk.yellow(`   Database ID: ${db.id}`));
    console.log(chalk.yellow(`   Copy ID này vào .env: NOTION_DATABASE_ID=${db.id}`));

    return db;
  }
}
