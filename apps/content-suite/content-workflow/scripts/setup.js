/**
 * setup.js
 * ==================
 * Script thiết lập ban đầu và hỗ trợ tạo Notion Database.
 * Chạy với: npm run setup
 */

import fs from 'fs/promises';
import path from 'path';
import { fileURLToPath } from 'url';
import chalk from 'chalk';
import readline from 'readline';
import { NotionArchiver } from './archive-to-notion.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');

async function askQuestion(query) {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
  });
  return new Promise(resolve => rl.question(query, ans => {
    rl.close();
    resolve(ans.trim());
  }));
}

async function main() {
  console.log(chalk.bold.cyan('\n⚙️  SETUP AI CONTENT WORKFLOW SYSTEM\n'));

  // 1. Check/create .env
  const envPath = path.join(ROOT, '.env');
  const envExamplePath = path.join(ROOT, '.env.example');

  try {
    await fs.access(envPath);
    console.log(chalk.green('✅ File .env đã tồn tại.'));
  } catch {
    try {
      await fs.copyFile(envExamplePath, envPath);
      console.log(chalk.green('✅ Đã tạo file .env từ .env.example. Hãy điền các API key của bạn vào đó.'));
    } catch (err) {
      console.error(chalk.red('❌ Không thể copy file .env:', err.message));
    }
  }

  // 2. Offer Notion DB setup
  console.log(chalk.cyan('\n--- Notion Database Setup ---'));
  const setupDb = await askQuestion('Bạn có muốn tự động tạo Notion database cho pipeline? (y/n): ');
  
  if (setupDb.toLowerCase() === 'y' || setupDb.toLowerCase() === 'yes') {
    const parentPageId = await askQuestion('Nhập Notion Parent Page ID (hoặc nhấn Enter để dùng trong .env): ');
    
    try {
      const archiver = new NotionArchiver();
      if (archiver.dryRun) {
        console.log(chalk.red('❌ Vui lòng cấu hình NOTION_API_KEY trong file .env trước khi tạo database!'));
      } else {
        console.log(chalk.yellow('⏳ Đang tạo database trên Notion...'));
        await archiver.createDatabase(parentPageId || undefined);
      }
    } catch (err) {
      console.error(chalk.red('❌ Lỗi khi thiết lập Notion database:', err.message));
    }
  }

  console.log(chalk.bold.green('\n🎉 Setup hoàn tất! Hãy cấu hình nốt các API key trong file .env và chạy `npm run test-pipeline` để kiểm tra.'));
}

main().catch(err => {
  console.error(chalk.red('Lỗi:', err.message));
});
