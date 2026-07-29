/**
 * Personal AI Platform — D1 Database Migration Runner
 *
 * Usage:
 *   node deploy/cloudflare/db/migrate.js
 *
 * This script reads schema.sql and executes it against the D1 database
 * using wrangler. It's intended to be run during deployment/CI.
 *
 * Alternatively, use the npm script:
 *   npm run db:migrate
 */

const { execSync } = require('child_process');
const path = require('path');
const fs = require('fs');

const SCHEMA_FILE = path.resolve(__dirname, 'schema.sql');
const DB_NAME = 'pap-db';

function run() {
  console.log(`[migrate] Reading schema from ${SCHEMA_FILE}`);

  if (!fs.existsSync(SCHEMA_FILE)) {
    console.error(`[migrate] ERROR: Schema file not found at ${SCHEMA_FILE}`);
    process.exit(1);
  }

  const schema = fs.readFileSync(SCHEMA_FILE, 'utf-8');
  const statements = schema
    .split(';')
    .map((s) => s.trim())
    .filter((s) => s.length > 0 && !s.startsWith('--'));

  console.log(`[migrate] Found ${statements.length} SQL statements to execute`);

  for (let i = 0; i < statements.length; i++) {
    const stmt = statements[i];
    console.log(`[migrate] Executing statement ${i + 1}/${statements.length}...`);

    try {
      const output = execSync(
        `npx wrangler d1 execute ${DB_NAME} --command="${stmt.replace(/"/g, '\\"')}"`,
        {
          cwd: path.resolve(__dirname, '..'),
          stdio: ['pipe', 'pipe', 'pipe'],
          encoding: 'utf-8',
        }
      );
      console.log(`[migrate] Statement ${i + 1} OK`);
      if (output.trim()) {
        console.log(output.trim());
      }
    } catch (err) {
      console.error(`[migrate] Statement ${i + 1} FAILED:`);
      console.error(err.stderr || err.message);
      console.error('[migrate] Continuing with next statement...');
    }
  }

  console.log('[migrate] Migration complete');
}

run();
