/**
 * update-sheets.js
 * =================
 * Cập nhật Google Sheets pipeline tracker.
 * 
 * Cách dùng:
 *   import { SheetsClient } from './update-sheets.js';
 *   const sheets = new SheetsClient();
 *   await sheets.addContentRow({ topic: '...', keywords: '...', type: 'blog' });
 *   await sheets.updateStatus('CONTENT-001', 'Draft Ready');
 */

import 'dotenv/config';
import { google } from 'googleapis';
import chalk from 'chalk';

// ============================================================
// SCHEMA – Thứ tự cột trong Google Sheets
// ============================================================
export const COLUMNS = {
  ID: 'A',               // A: ID tự động (CONTENT-001, CONTENT-002...)
  DATE: 'B',             // B: Ngày tạo
  TOPIC: 'C',            // C: Chủ đề
  KEYWORDS: 'D',         // D: Từ khóa SEO
  CONTENT_TYPE: 'E',     // E: Loại content
  AI_MODEL: 'F',         // F: Model AI đã dùng
  STATUS: 'G',           // G: Trạng thái pipeline
  OUTLINE_URL: 'H',      // H: Link outline (Google Doc)
  DRAFT_URL: 'I',        // I: Link bản nháp
  EDITOR: 'J',           // J: Người review
  REVIEW_NOTES: 'K',     // K: Ghi chú review
  PUBLISHED_URL: 'L',    // L: URL bài đã publish
  TOKENS_USED: 'M',      // M: Số tokens đã dùng
  COST_USD: 'N',         // N: Chi phí USD
};

// Statuses hợp lệ
export const STATUSES = {
  PENDING: 'Pending',
  GENERATING: 'Generating',
  DRAFT_READY: 'Draft Ready',
  IN_REVIEW: 'In Review',
  APPROVED: 'Approved',
  REJECTED: 'Rejected',
  PUBLISHED: 'Published',
  ARCHIVED: 'Archived',
  ERROR: 'Error',
};

// ============================================================
// GOOGLE SHEETS CLIENT
// ============================================================
export class SheetsClient {
  constructor() {
    this.spreadsheetId = process.env.GOOGLE_SHEETS_ID;
    this.pipelineTab = process.env.SHEET_PIPELINE_TAB || 'Pipeline';
    this.logsTab = process.env.SHEET_LOGS_TAB || 'Logs';
    this.auth = null;
    this.sheets = null;
  }

  /**
   * Khởi tạo Google Sheets authentication
   */
  async init() {
    if (this.sheets) return; // Đã init rồi

    if (!this.spreadsheetId || this.spreadsheetId === 'your_google_sheet_id_here') {
      console.warn(chalk.yellow('⚠️  Google Sheets chưa cấu hình. Đang chạy ở chế độ dry-run.'));
      this.dryRun = true;
      return;
    }

    try {
      this.auth = new google.auth.JWT({
        email: process.env.GOOGLE_SERVICE_ACCOUNT_EMAIL,
        key: process.env.GOOGLE_PRIVATE_KEY?.replace(/\\n/g, '\n'),
        scopes: ['https://www.googleapis.com/auth/spreadsheets'],
      });

      this.sheets = google.sheets({ version: 'v4', auth: this.auth });
      console.log(chalk.green('✅ Google Sheets connected'));
    } catch (err) {
      console.error(chalk.red('❌ Google Sheets auth lỗi:', err.message));
      this.dryRun = true;
    }
  }

  /**
   * Thêm row mới vào pipeline
   */
  async addContentRow(data) {
    await this.init();

    const id = await this.generateNextId();
    const now = new Date().toLocaleDateString('vi-VN');

    const row = [
      id,                          // A: ID
      now,                         // B: Date
      data.topic || '',            // C: Topic
      data.keywords || '',         // D: Keywords
      data.contentType || data.type || '', // E: Content Type
      data.model || '',            // F: AI Model
      STATUSES.PENDING,            // G: Status
      '',                          // H: Outline URL
      '',                          // I: Draft URL
      data.editor || '',           // J: Editor
      '',                          // K: Review Notes
      '',                          // L: Published URL
      data.tokens || 0,            // M: Tokens
      data.cost || 0,              // N: Cost USD
    ];

    if (this.dryRun) {
      console.log(chalk.gray('[DRY RUN] Would add row:'), row);
      return { id, row };
    }

    await this.sheets.spreadsheets.values.append({
      spreadsheetId: this.spreadsheetId,
      range: `${this.pipelineTab}!A:N`,
      valueInputOption: 'USER_ENTERED',
      requestBody: { values: [row] },
    });

    console.log(chalk.green(`✅ Đã thêm content ${id} vào Sheets`));
    await this.addLog(id, 'CREATED', `Content mới: ${data.topic}`);

    return { id, row };
  }

  /**
   * Cập nhật status của một content row
   */
  async updateStatus(contentId, newStatus, additionalData = {}) {
    await this.init();

    if (!Object.values(STATUSES).includes(newStatus)) {
      throw new Error(`Status không hợp lệ: ${newStatus}`);
    }

    const rowIndex = await this.findRowById(contentId);
    if (!rowIndex) {
      throw new Error(`Không tìm thấy content ID: ${contentId}`);
    }

    const updates = [];

    // Update status
    updates.push({
      range: `${this.pipelineTab}!G${rowIndex}`,
      values: [[newStatus]],
    });

    // Update các field bổ sung nếu có
    if (additionalData.outlineUrl) {
      updates.push({
        range: `${this.pipelineTab}!H${rowIndex}`,
        values: [[additionalData.outlineUrl]],
      });
    }
    if (additionalData.draftUrl) {
      updates.push({
        range: `${this.pipelineTab}!I${rowIndex}`,
        values: [[additionalData.draftUrl]],
      });
    }
    if (additionalData.tokensUsed) {
      updates.push({
        range: `${this.pipelineTab}!M${rowIndex}`,
        values: [[additionalData.tokensUsed]],
      });
    }
    if (additionalData.costUSD !== undefined) {
      updates.push({
        range: `${this.pipelineTab}!N${rowIndex}`,
        values: [[additionalData.costUSD.toFixed(6)]],
      });
    }

    if (this.dryRun) {
      console.log(chalk.gray(`[DRY RUN] Would update ${contentId} status → ${newStatus}`));
      return;
    }

    await this.sheets.spreadsheets.values.batchUpdate({
      spreadsheetId: this.spreadsheetId,
      requestBody: { data: updates, valueInputOption: 'USER_ENTERED' },
    });

    console.log(chalk.green(`✅ ${contentId} → ${newStatus}`));
    await this.addLog(contentId, 'STATUS_CHANGE', `Status → ${newStatus}`);
  }

  /**
   * Lấy toàn bộ pipeline data
   */
  async getPipelineData() {
    await this.init();

    if (this.dryRun) {
      return this.getMockData();
    }

    const response = await this.sheets.spreadsheets.values.get({
      spreadsheetId: this.spreadsheetId,
      range: `${this.pipelineTab}!A2:N`,
    });

    const rows = response.data.values || [];
    return rows.map(row => ({
      id: row[0] || '',
      date: row[1] || '',
      topic: row[2] || '',
      keywords: row[3] || '',
      contentType: row[4] || '',
      aiModel: row[5] || '',
      status: row[6] || '',
      outlineUrl: row[7] || '',
      draftUrl: row[8] || '',
      editor: row[9] || '',
      reviewNotes: row[10] || '',
      publishedUrl: row[11] || '',
      tokensUsed: parseInt(row[12]) || 0,
      costUSD: parseFloat(row[13]) || 0,
    }));
  }

  /**
   * Lấy stats tổng hợp
   */
  async getStats() {
    const data = await this.getPipelineData();

    const stats = {
      total: data.length,
      byStatus: {},
      totalTokens: 0,
      totalCostUSD: 0,
      byContentType: {},
    };

    for (const row of data) {
      // Count by status
      stats.byStatus[row.status] = (stats.byStatus[row.status] || 0) + 1;
      // Count by content type
      stats.byContentType[row.contentType] = (stats.byContentType[row.contentType] || 0) + 1;
      // Sum tokens & cost
      stats.totalTokens += row.tokensUsed;
      stats.totalCostUSD += row.costUSD;
    }

    return stats;
  }

  // ── Internal helpers ──────────────────────────────────────

  async generateNextId() {
    const data = await this.getPipelineData();
    const num = data.length + 1;
    return `CONTENT-${String(num).padStart(3, '0')}`;
  }

  async findRowById(contentId) {
    if (this.dryRun) return 2; // Mock row 2

    const response = await this.sheets.spreadsheets.values.get({
      spreadsheetId: this.spreadsheetId,
      range: `${this.pipelineTab}!A:A`,
    });

    const ids = response.data.values || [];
    const index = ids.findIndex(row => row[0] === contentId);
    return index >= 0 ? index + 1 : null; // +1 vì Sheets 1-indexed
  }

  async addLog(contentId, action, message) {
    if (this.dryRun) return;

    const now = new Date().toISOString();
    await this.sheets.spreadsheets.values.append({
      spreadsheetId: this.spreadsheetId,
      range: `${this.logsTab}!A:D`,
      valueInputOption: 'USER_ENTERED',
      requestBody: {
        values: [[now, contentId, action, message]],
      },
    });
  }

  getMockData() {
    // Mock data cho demo/dry-run
    const statuses = Object.values(STATUSES);
    const types = ['Blog Post', 'LinkedIn Post', 'YouTube Script', 'Social Caption', 'Email Newsletter', 'Product Description'];
    const topics = [
      'Cách học tiếng Anh hiệu quả', 'Top 10 công cụ AI cho marketer',
      'Review điện thoại Samsung S25', 'Bí quyết tăng follower Instagram',
      'Hướng dẫn đầu tư chứng khoán cho người mới',
      'Cách tạo landing page chuyển đổi cao',
      'Xu hướng marketing 2026', '5 sai lầm khi viết CV xin việc',
      'Cách chụp ảnh đẹp bằng điện thoại',
      'Bí quyết làm việc hiệu quả khi WFH',
    ];

    return Array.from({ length: 25 }, (_, i) => ({
      id: `CONTENT-${String(i + 1).padStart(3, '0')}`,
      date: new Date(Date.now() - i * 86400000 * 2).toLocaleDateString('vi-VN'),
      topic: topics[i % topics.length],
      keywords: 'keyword1, keyword2, keyword3',
      contentType: types[i % types.length],
      aiModel: i % 3 === 0 ? 'claude-3.5-sonnet' : i % 3 === 1 ? 'gpt-4o' : 'gpt-4o-mini',
      status: statuses[Math.min(Math.floor(i / 3), statuses.length - 1)],
      outlineUrl: i > 5 ? 'https://docs.google.com/...' : '',
      draftUrl: i > 8 ? 'https://docs.google.com/...' : '',
      editor: i % 2 === 0 ? 'Nam' : 'Linh',
      reviewNotes: i > 12 ? 'Cần thêm số liệu thực tế' : '',
      publishedUrl: i > 18 ? 'https://blog.example.com/...' : '',
      tokensUsed: 1500 + Math.floor(Math.random() * 2000),
      costUSD: 0.003 + Math.random() * 0.01,
    }));
  }
}
