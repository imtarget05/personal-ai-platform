/**
 * Personal AI Platform — News Cron Worker
 *
 * Scheduled trigger: 0 */6 * * * (every 6 hours)
 * Fetches RSS feeds from configured sources, parses them,
 * and inserts new articles into the D1 database.
 */

// Default RSS feed sources — override via NEWS_SOURCES env var (comma-separated URLs)
const DEFAULT_SOURCES = [
  { url: 'https://news.ycombinator.com/rss', category: 'tech' },
  { url: 'https://feeds.feedburner.com/TechCrunch/', category: 'tech' },
  { url: 'https://www.artificialintelligence-news.com/feed/', category: 'ai' },
];

/**
 * Parse an RSS XML string into a list of articles.
 * Simple XML parser using regex — for production, consider using a proper XML parser.
 */
function parseRSS(xmlText, sourceUrl, category) {
  const articles = [];
  const itemRegex = /<item>([\s\S]*?)<\/item>/gi;
  let itemMatch;

  while ((itemMatch = itemRegex.exec(xmlText)) !== null) {
    const itemContent = itemMatch[1];

    const title = extractTag(itemContent, 'title');
    const link = extractTag(itemContent, 'link');
    const description = extractTag(itemContent, 'description') || extractTag(itemContent, 'summary');
    const pubDate = extractTag(itemContent, 'pubDate') || extractTag(itemContent, 'dc:date');

    if (title && link) {
      articles.push({
        source: sourceUrl,
        title: decodeHtmlEntities(title.trim()),
        url: link.trim(),
        summary: description ? decodeHtmlEntities(description.trim()).substring(0, 1000) : null,
        published_at: pubDate ? new Date(pubDate).toISOString() : null,
        category: category || 'general',
      });
    }
  }

  return articles;
}

function extractTag(content, tag) {
  const regex = new RegExp(`<${tag}[^>]*><!\\[CDATA\\[([\\s\\S]*?)\\]\\]><\\/${tag}>|<${tag}[^>]*>([\\s\\S]*?)<\\/${tag}>`, 'i');
  const match = regex.exec(content);
  if (match) {
    return match[1] || match[2] || null;
  }
  // Try self-closing or no-content tag
  const selfClosing = new RegExp(`<${tag}[^>]*\\/>`, 'i');
  if (selfClosing.test(content)) {
    return null;
  }
  return null;
}

function decodeHtmlEntities(text) {
  return text
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&#x27;/g, "'")
    .replace(/&#x2F;/g, '/');
}

/**
 * Fetch a single RSS feed and return parsed articles.
 */
async function fetchFeed(source, env) {
  const { url, category } = source;
  console.log(`[news-cron] Fetching RSS: ${url}`);

  try {
    const response = await fetch(url, {
      headers: {
        'User-Agent': 'PersonalAI-Platform/0.1.0 (news-cron)',
        'Accept': 'application/rss+xml, application/xml, text/xml, */*',
      },
    });

    if (!response.ok) {
      console.error(`[news-cron] Failed to fetch ${url}: ${response.status}`);
      return [];
    }

    const xmlText = await response.text();
    const articles = parseRSS(xmlText, url, category);
    console.log(`[news-cron] Parsed ${articles.length} articles from ${url}`);
    return articles;
  } catch (err) {
    console.error(`[news-cron] Error fetching ${url}: ${err.message}`);
    return [];
  }
}

/**
 * Insert articles into D1, skipping duplicates by URL.
 */
async function insertArticles(articles, env) {
  let insertedCount = 0;

  for (const article of articles) {
    try {
      const result = await env.DB.prepare(
        `INSERT OR IGNORE INTO news (source, title, url, summary, published_at, category)
         VALUES (?, ?, ?, ?, ?, ?)`
      )
        .bind(
          article.source,
          article.title,
          article.url,
          article.summary,
          article.published_at,
          article.category
        )
        .run();

      if (result.meta.changes > 0) {
        insertedCount++;
      }
    } catch (err) {
      console.error(`[news-cron] Error inserting article "${article.title}": ${err.message}`);
    }
  }

  return insertedCount;
}

/**
 * Get configured sources from environment or use defaults.
 */
function getSources(env) {
  if (env.NEWS_SOURCES) {
    try {
      return JSON.parse(env.NEWS_SOURCES);
    } catch {
      // If it's a comma-separated list of URLs
      return env.NEWS_SOURCES.split(',').map((url) => ({
        url: url.trim(),
        category: 'general',
      }));
    }
  }
  return DEFAULT_SOURCES;
}

// ─── Scheduled handler ───────────────────────────────────────────────────────

export default {
  async scheduled(event, env, ctx) {
    console.log(`[news-cron] Triggered at ${new Date().toISOString()}`);

    const sources = getSources(env);
    let totalInserted = 0;
    let totalParsed = 0;

    for (const source of sources) {
      const articles = await fetchFeed(source, env);
      totalParsed += articles.length;
      const inserted = await insertArticles(articles, env);
      totalInserted += inserted;
    }

    console.log(
      `[news-cron] Complete: ${totalParsed} parsed, ${totalInserted} new articles inserted`
    );

    return {
      parsed: totalParsed,
      inserted: totalInserted,
    };
  },

  // Allow manual trigger via HTTP fetch for testing
  async fetch(request, env, ctx) {
    const result = await this.scheduled(
      { cron: 'manual', type: 'manual', noCache: true },
      env,
      ctx
    );

    return new Response(JSON.stringify(result, null, 2), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    });
  },
};
