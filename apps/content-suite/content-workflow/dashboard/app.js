/**
 * AI Content Workflow Dashboard – app.js
 * Fetches data from Google Sheets (or uses mock data) and renders the dashboard.
 */

// ============================================================
// CONFIG
// ============================================================
const CONFIG = {
  // Thay bằng Google Sheets ID thực của bạn
  // Sheets phải được publish: File → Share → Publish to web → CSV
  sheetsId: 'YOUR_GOOGLE_SHEETS_ID',
  sheetTab: 'Pipeline',
  refreshInterval: 30000, // 30 giây auto-refresh

  // Dùng mock data nếu Sheets chưa config
  useMockData: true,
};

// ============================================================
// STATE
// ============================================================
let allData = [];
let filteredData = [];
let currentTab = 'kanban';
let isLoading = false;

// ============================================================
// STATUS CONFIG
// ============================================================
const STATUS_CONFIG = {
  'Pending':    { color: '#94a3b8', icon: '⏳', label: 'Pending' },
  'Generating': { color: '#facc15', icon: '⚡', label: 'Generating' },
  'Draft Ready':{ color: '#60a5fa', icon: '📝', label: 'Draft Ready' },
  'In Review':  { color: '#fb923c', icon: '👁️', label: 'In Review' },
  'Approved':   { color: '#4ade80', icon: '✅', label: 'Approved' },
  'Rejected':   { color: '#f87171', icon: '❌', label: 'Rejected' },
  'Published':  { color: '#22d3ee', icon: '🚀', label: 'Published' },
  'Archived':   { color: '#a78bfa', icon: '📦', label: 'Archived' },
  'Error':      { color: '#f87171', icon: '🔥', label: 'Error' },
};

const TYPE_CONFIG = {
  'Blog Post':           { short: 'Blog', class: 'type-blog', icon: '📄' },
  'LinkedIn Post':       { short: 'LinkedIn', class: 'type-linkedin', icon: '💼' },
  'YouTube Script':      { short: 'YouTube', class: 'type-youtube', icon: '▶️' },
  'Social Caption':      { short: 'Caption', class: 'type-caption', icon: '📱' },
  'Email Newsletter':    { short: 'Email', class: 'type-email', icon: '📧' },
  'Product Description': { short: 'Product', class: 'type-product', icon: '🛍️' },
};

const TYPE_COLORS = ['#818cf8', '#60a5fa', '#f87171', '#f472b6', '#fb923c', '#a78bfa'];

// ============================================================
// DATA LOADING
// ============================================================
async function loadData() {
  if (isLoading) return;
  isLoading = true;

  showLoadingState();

  try {
    if (CONFIG.useMockData || CONFIG.sheetsId === 'YOUR_GOOGLE_SHEETS_ID') {
      // Simulate network delay
      await delay(800);
      allData = generateMockData(30);
    } else {
      allData = await fetchFromSheets();
    }

    applyFilters();
    updateConnectionStatus(true);
    addActivity('DATA_LOADED', `Đã tải ${allData.length} content items`);

  } catch (err) {
    console.error('Lỗi load data:', err);
    updateConnectionStatus(false);
    allData = generateMockData(25);
    applyFilters();
  } finally {
    isLoading = false;
  }
}

async function fetchFromSheets() {
  // Fetch từ Google Sheets đã publish dưới dạng CSV
  const url = `https://docs.google.com/spreadsheets/d/${CONFIG.sheetsId}/gviz/tq?tqx=out:json&sheet=${CONFIG.sheetTab}`;
  const res = await fetch(url);
  const text = await res.text();

  // Parse Google's JSON response (có prefix "/*O_o*/\ngoogle.visualization.Query.setResponse(")
  const json = JSON.parse(text.match(/google\.visualization\.Query\.setResponse\(([\s\S]*?)\);/)[1]);
  const rows = json.table.rows;

  return rows.map((row, i) => ({
    id: row.c[0]?.v || `CONTENT-${String(i+1).padStart(3,'0')}`,
    date: row.c[1]?.f || row.c[1]?.v || '',
    topic: row.c[2]?.v || '',
    keywords: row.c[3]?.v || '',
    contentType: row.c[4]?.v || '',
    aiModel: row.c[5]?.v || '',
    status: row.c[6]?.v || 'Pending',
    outlineUrl: row.c[7]?.v || '',
    draftUrl: row.c[8]?.v || '',
    editor: row.c[9]?.v || '',
    reviewNotes: row.c[10]?.v || '',
    publishedUrl: row.c[11]?.v || '',
    tokensUsed: parseInt(row.c[12]?.v) || 0,
    costUSD: parseFloat(row.c[13]?.v) || 0,
  }));
}

// ============================================================
// MOCK DATA GENERATOR
// ============================================================
function generateMockData(count) {
  const statuses = Object.keys(STATUS_CONFIG);
  const types = Object.keys(TYPE_CONFIG);
  const models = ['claude-3.5-sonnet', 'gpt-4o', 'gpt-4o-mini', 'gemini-pro-1.5'];
  const editors = ['Minh Anh', 'Thu Hằng', 'Quang Huy', 'Bảo Châu'];
  const topics = [
    'Cách học tiếng Anh hiệu quả tại nhà', 'Top 10 công cụ AI dành cho marketer 2026',
    'Review Samsung Galaxy S26 Ultra chi tiết', 'Bí quyết tăng followers Instagram nhanh chóng',
    'Hướng dẫn đầu tư chứng khoán cho người mới', 'Cách tạo landing page có tỷ lệ chuyển đổi cao',
    'Xu hướng marketing kỹ thuật số năm 2026', '5 sai lầm phổ biến khi viết CV xin việc',
    'Cách chụp ảnh đẹp bằng điện thoại Android', 'Bí quyết làm việc hiệu quả khi Work From Home',
    'Hướng dẫn SEO on-page cơ bản cho người mới', 'Cách viết email marketing có open rate cao',
    'Review AirPods Pro 3: Có đáng mua không?', 'Chiến lược content marketing B2B hiệu quả',
    'Cách xây dựng personal brand trên LinkedIn', 'Hướng dẫn setup home studio cho YouTuber',
    'Top 5 khóa học lập trình tốt nhất năm 2026', 'Cách tối ưu Google My Business cho shop nhỏ',
    'Bí quyết viết caption Instagram thu hút', 'Hướng dẫn chạy Facebook Ads hiệu quả',
    'Cách sử dụng ChatGPT cho công việc hàng ngày', 'Review Macbook Pro M4: Worth it không?',
    'Cách tạo kênh YouTube từ 0 đến 1000 subscribers', 'Hướng dẫn email automation với Mailchimp',
    'Top tool graphic design miễn phí tốt nhất', 'Chiến lược giá cho sản phẩm SaaS',
    'Cách build audience trên TikTok 2026', 'Hướng dẫn A/B testing cho landing page',
    'Review Notion AI: Công cụ tuyệt vời hay overhyped?', 'Cách viết blog post chuẩn SEO từng bước',
  ];

  return Array.from({ length: count }, (_, i) => {
    const statusIndex = Math.floor((i / count) * statuses.length);
    const tokensUsed = 800 + Math.floor(Math.random() * 3000);
    const costUSD = tokensUsed * 0.0000025;

    return {
      id: `CONTENT-${String(i + 1).padStart(3, '0')}`,
      date: new Date(Date.now() - i * 48 * 3600000).toLocaleDateString('vi-VN'),
      topic: topics[i % topics.length],
      keywords: `${topics[i % topics.length].split(' ').slice(0, 2).join(' ')}, content marketing, SEO`,
      contentType: types[i % types.length],
      aiModel: models[i % models.length],
      status: statuses[Math.min(statusIndex, statuses.length - 1)],
      outlineUrl: i > 3 ? 'https://docs.google.com/document/d/sample' : '',
      draftUrl: i > 6 ? 'https://docs.google.com/document/d/sample' : '',
      editor: editors[i % editors.length],
      reviewNotes: i > 15 ? 'Cần bổ sung thêm số liệu thực tế và ví dụ minh họa' : '',
      publishedUrl: i > 22 ? 'https://blog.example.com/article' : '',
      tokensUsed,
      costUSD,
    };
  });
}

// ============================================================
// FILTERS
// ============================================================
function applyFilters() {
  const typeFilter = document.getElementById('filter-type').value;
  const statusFilter = document.getElementById('filter-status').value;
  const searchFilter = document.getElementById('filter-search').value.toLowerCase();

  filteredData = allData.filter(item => {
    if (typeFilter && item.contentType !== typeFilter) return false;
    if (statusFilter && item.status !== statusFilter) return false;
    if (searchFilter && !item.topic.toLowerCase().includes(searchFilter)) return false;
    return true;
  });

  renderAll();
}

// ============================================================
// RENDER – STATS
// ============================================================
function renderStats() {
  const stats = {
    total: allData.length,
    draftReady: allData.filter(d => d.status === 'Draft Ready').length,
    published: allData.filter(d => d.status === 'Published').length,
    totalCost: allData.reduce((sum, d) => sum + d.costUSD, 0),
  };

  animateCounter('val-total', stats.total);
  animateCounter('val-draft', stats.draftReady);
  animateCounter('val-published', stats.published);
  document.getElementById('val-cost').textContent = `$${stats.totalCost.toFixed(4)}`;
}

function animateCounter(id, target) {
  const el = document.getElementById(id);
  const duration = 800;
  const start = performance.now();
  const startVal = parseInt(el.textContent) || 0;

  function update(time) {
    const elapsed = time - start;
    const progress = Math.min(elapsed / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 3);
    el.textContent = Math.round(startVal + (target - startVal) * eased);
    if (progress < 1) requestAnimationFrame(update);
  }

  requestAnimationFrame(update);
}

// ============================================================
// RENDER – KANBAN
// ============================================================
function renderKanban() {
  const board = document.getElementById('kanban-board');

  const statusOrder = ['Pending', 'Generating', 'Draft Ready', 'In Review', 'Approved', 'Published', 'Archived'];

  board.innerHTML = statusOrder.map(status => {
    const items = filteredData.filter(d => d.status === status);
    const cfg = STATUS_CONFIG[status];

    return `
      <div class="kanban-column">
        <div class="column-header">
          <div class="column-title" style="color: ${cfg.color}">
            ${cfg.icon} ${status}
          </div>
          <span class="column-count" style="color: ${cfg.color}; background: ${cfg.color}20">
            ${items.length}
          </span>
        </div>
        <div class="column-cards">
          ${items.length === 0
            ? `<div class="empty-state" style="padding:24px">
                <p>Chưa có content</p>
               </div>`
            : items.map(renderKanbanCard).join('')
          }
        </div>
      </div>
    `;
  }).join('');
}

function renderKanbanCard(item) {
  const typeCfg = TYPE_CONFIG[item.contentType] || { short: item.contentType, class: 'type-blog', icon: '📄' };
  const statusCfg = STATUS_CONFIG[item.status] || {};

  return `
    <div class="content-card" 
         onclick="openCardDetail('${item.id}')"
         title="${item.topic}"
         id="card-${item.id}">
      <div class="card-type-badge ${typeCfg.class}">
        ${typeCfg.icon} ${typeCfg.short}
      </div>
      <div class="card-topic">${escapeHtml(item.topic)}</div>
      <div class="card-meta">
        <span>${item.date}</span>
        <span class="card-model-tag">${item.aiModel?.split('/')[1] || item.aiModel}</span>
      </div>
      ${item.editor ? `<div class="card-meta" style="margin-top:6px">
        <span style="color:#94a3b8">👤 ${item.editor}</span>
        ${item.tokensUsed ? `<span style="color:#475569">${item.tokensUsed.toLocaleString()} tok</span>` : ''}
      </div>` : ''}
    </div>
  `;
}

// ============================================================
// RENDER – TABLE
// ============================================================
function renderTable() {
  const tbody = document.getElementById('table-body');

  if (filteredData.length === 0) {
    tbody.innerHTML = `
      <tr><td colspan="9" style="text-align:center; padding:48px; color:#475569">
        Không có data nào phù hợp với filter
      </td></tr>
    `;
    return;
  }

  tbody.innerHTML = filteredData.map(item => {
    const statusClass = `status-${item.status.replace(/\s+/g, '-')}`;
    const statusCfg = STATUS_CONFIG[item.status] || {};
    const typeCfg = TYPE_CONFIG[item.contentType] || { short: item.contentType, class: 'type-blog', icon: '📄' };

    return `
      <tr>
        <td><span class="table-id">${item.id}</span></td>
        <td style="color:#94a3b8; font-size:12px">${item.date}</td>
        <td class="table-topic" title="${escapeHtml(item.topic)}">${escapeHtml(item.topic)}</td>
        <td>
          <span class="status-badge ${typeCfg.class}" style="font-size:10px">
            ${typeCfg.icon} ${typeCfg.short}
          </span>
        </td>
        <td style="font-family:monospace; font-size:11px; color:#a78bfa">
          ${item.aiModel?.split('/')[1] || item.aiModel || '—'}
        </td>
        <td>
          <span class="status-badge ${statusClass}">
            ${statusCfg.icon || ''} ${item.status}
          </span>
        </td>
        <td style="font-size:12px; color:#94a3b8">
          ${item.tokensUsed ? item.tokensUsed.toLocaleString() : '—'}
        </td>
        <td style="font-size:12px; color:#4ade80">
          ${item.costUSD ? '$' + item.costUSD.toFixed(5) : '—'}
        </td>
        <td>
          <div style="display:flex; gap:4px">
            ${item.draftUrl ? `<a href="${item.draftUrl}" target="_blank" style="color:#60a5fa; font-size:11px; text-decoration:none">📄 Draft</a>` : ''}
            ${item.publishedUrl ? `<a href="${item.publishedUrl}" target="_blank" style="color:#22d3ee; font-size:11px; text-decoration:none">🚀 Live</a>` : ''}
          </div>
        </td>
      </tr>
    `;
  }).join('');
}

// ============================================================
// RENDER – ANALYTICS
// ============================================================
function renderAnalytics() {
  renderStatusChart();
  renderDonutChart();
  renderProductivity();
  renderCostLineChart();
}

function renderStatusChart() {
  const statusCounts = {};
  allData.forEach(d => { statusCounts[d.status] = (statusCounts[d.status] || 0) + 1; });

  const max = Math.max(...Object.values(statusCounts), 1);
  const container = document.getElementById('chart-status');

  container.innerHTML = Object.entries(statusCounts)
    .sort((a, b) => b[1] - a[1])
    .map(([status, count]) => {
      const cfg = STATUS_CONFIG[status] || { color: '#94a3b8' };
      const pct = (count / max) * 100;

      return `
        <div class="bar-row">
          <div class="bar-label">${status}</div>
          <div class="bar-track">
            <div class="bar-fill" style="background: ${cfg.color}; width: ${pct}%"></div>
          </div>
          <div class="bar-count">${count}</div>
        </div>
      `;
    }).join('');
}

function renderDonutChart() {
  const canvas = document.getElementById('chart-types');
  const ctx = canvas.getContext('2d');
  const legend = document.getElementById('donut-legend');

  const typeCounts = {};
  allData.forEach(d => { typeCounts[d.contentType] = (typeCounts[d.contentType] || 0) + 1; });

  const entries = Object.entries(typeCounts);
  const total = entries.reduce((s, [, v]) => s + v, 0);

  ctx.clearRect(0, 0, 200, 200);

  let startAngle = -Math.PI / 2;
  const cx = 100, cy = 100, r = 80, innerR = 50;

  entries.forEach(([type, count], i) => {
    const angle = (count / total) * 2 * Math.PI;
    const color = TYPE_COLORS[i % TYPE_COLORS.length];

    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, r, startAngle, startAngle + angle);
    ctx.fillStyle = color;
    ctx.fill();

    startAngle += angle;
  });

  // Inner circle (donut hole)
  ctx.beginPath();
  ctx.arc(cx, cy, innerR, 0, 2 * Math.PI);
  ctx.fillStyle = '#0f0f1e';
  ctx.fill();

  // Center text
  ctx.fillStyle = '#f1f5f9';
  ctx.font = 'bold 18px Inter';
  ctx.textAlign = 'center';
  ctx.fillText(total, cx, cy - 4);
  ctx.font = '10px Inter';
  ctx.fillStyle = '#475569';
  ctx.fillText('total', cx, cy + 12);

  // Legend
  legend.innerHTML = entries.map(([type, count], i) => `
    <div class="legend-item">
      <div class="legend-dot" style="background: ${TYPE_COLORS[i % TYPE_COLORS.length]}"></div>
      <span>${type}: <strong>${count}</strong></span>
    </div>
  `).join('');
}

function renderProductivity() {
  const published = allData.filter(d => d.status === 'Published').length;
  const total = allData.length;
  const totalTokens = allData.reduce((s, d) => s + d.tokensUsed, 0);
  const totalCost = allData.reduce((s, d) => s + d.costUSD, 0);
  const avgCostPerContent = total > 0 ? totalCost / total : 0;
  const approvalRate = total > 0
    ? Math.round((allData.filter(d => ['Approved', 'Published', 'Archived'].includes(d.status)).length / total) * 100)
    : 0;

  document.getElementById('productivity-stats').innerHTML = `
    <div class="prod-item">
      <span class="prod-label">📊 Tổng content trong pipeline</span>
      <span class="prod-value">${total}</span>
    </div>
    <div class="prod-item">
      <span class="prod-label">🚀 Đã published</span>
      <span class="prod-value">${published}</span>
    </div>
    <div class="prod-item">
      <span class="prod-label">✅ Approval rate</span>
      <span class="prod-value">${approvalRate}%</span>
    </div>
    <div class="prod-item">
      <span class="prod-label">🔤 Tổng tokens đã dùng</span>
      <span class="prod-value">${totalTokens.toLocaleString()}</span>
    </div>
    <div class="prod-item">
      <span class="prod-label">💰 Chi phí trung bình/bài</span>
      <span class="prod-value">$${avgCostPerContent.toFixed(4)}</span>
    </div>
    <div class="prod-item">
      <span class="prod-label">💵 Tổng chi phí API</span>
      <span class="prod-value">$${totalCost.toFixed(4)}</span>
    </div>
  `;
}

function renderCostLineChart() {
  const canvas = document.getElementById('chart-cost');
  const ctx = canvas.getContext('2d');

  // Group cost by date
  const costByDate = {};
  allData.forEach(d => {
    const date = d.date || 'Unknown';
    costByDate[date] = (costByDate[date] || 0) + d.costUSD;
  });

  const entries = Object.entries(costByDate).slice(-14);
  const values = entries.map(([, v]) => v);
  const maxVal = Math.max(...values, 0.001);

  const w = canvas.width, h = canvas.height;
  const padding = { top: 15, right: 20, bottom: 30, left: 40 };
  const chartW = w - padding.left - padding.right;
  const chartH = h - padding.top - padding.bottom;

  ctx.clearRect(0, 0, w, h);

  if (entries.length < 2) {
    ctx.fillStyle = '#475569';
    ctx.font = '13px Inter';
    ctx.textAlign = 'center';
    ctx.fillText('Chưa đủ dữ liệu để vẽ biểu đồ', w/2, h/2);
    return;
  }

  // Grid lines
  ctx.strokeStyle = 'rgba(255,255,255,0.05)';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = padding.top + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padding.left, y);
    ctx.lineTo(w - padding.right, y);
    ctx.stroke();

    ctx.fillStyle = '#475569';
    ctx.font = '10px JetBrains Mono';
    ctx.textAlign = 'right';
    ctx.fillText('$' + (maxVal - (maxVal / 4) * i).toFixed(4), padding.left - 4, y + 3);
  }

  // Line + gradient fill
  const gradient = ctx.createLinearGradient(0, padding.top, 0, padding.top + chartH);
  gradient.addColorStop(0, 'rgba(139, 92, 246, 0.4)');
  gradient.addColorStop(1, 'rgba(139, 92, 246, 0)');

  ctx.beginPath();
  entries.forEach(([, val], i) => {
    const x = padding.left + (i / (entries.length - 1)) * chartW;
    const y = padding.top + chartH - (val / maxVal) * chartH;
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });

  // Fill
  const lastX = padding.left + chartW;
  const firstX = padding.left;
  ctx.lineTo(lastX, padding.top + chartH);
  ctx.lineTo(firstX, padding.top + chartH);
  ctx.closePath();
  ctx.fillStyle = gradient;
  ctx.fill();

  // Line stroke
  ctx.beginPath();
  entries.forEach(([, val], i) => {
    const x = padding.left + (i / (entries.length - 1)) * chartW;
    const y = padding.top + chartH - (val / maxVal) * chartH;
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });
  ctx.strokeStyle = '#8b5cf6';
  ctx.lineWidth = 2;
  ctx.stroke();

  // Dots
  entries.forEach(([date, val], i) => {
    const x = padding.left + (i / (entries.length - 1)) * chartW;
    const y = padding.top + chartH - (val / maxVal) * chartH;
    ctx.beginPath();
    ctx.arc(x, y, 3, 0, 2 * Math.PI);
    ctx.fillStyle = '#a78bfa';
    ctx.fill();

    if (i % 3 === 0) {
      ctx.fillStyle = '#475569';
      ctx.font = '9px Inter';
      ctx.textAlign = 'center';
      ctx.fillText(date.split('/').slice(0, 2).join('/'), x, h - 5);
    }
  });
}

// ============================================================
// ACTIVITY FEED
// ============================================================
const activities = [];

function addActivity(action, message) {
  const now = new Date();
  activities.unshift({
    action,
    message,
    time: now.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }),
  });

  if (activities.length > 20) activities.pop();
  renderActivityFeed();
}

function renderActivityFeed() {
  const feed = document.getElementById('activity-feed');

  if (activities.length === 0) {
    feed.innerHTML = `<div class="empty-state"><p>Chưa có hoạt động nào</p></div>`;
    return;
  }

  feed.innerHTML = activities.map(a => `
    <div class="activity-item">
      <div class="activity-action">${a.action}</div>
      <div class="activity-id">${a.message}</div>
      <div class="activity-time">${a.time}</div>
    </div>
  `).join('');
}

// ============================================================
// UI HELPERS
// ============================================================
function switchTab(tab) {
  currentTab = tab;

  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

  document.getElementById(`tab-${tab}`).classList.add('active');
  document.getElementById(`view-${tab}`).classList.add('active');

  renderCurrentTab();
}

function renderCurrentTab() {
  if (currentTab === 'kanban') renderKanban();
  else if (currentTab === 'table') renderTable();
  else if (currentTab === 'analytics') renderAnalytics();
}

function renderAll() {
  renderStats();
  renderCurrentTab();
}

function showLoadingState() {
  const board = document.getElementById('kanban-board');
  board.innerHTML = Array(6).fill(`
    <div class="kanban-column">
      <div class="column-header">
        <div class="loading-skeleton" style="width:80px;height:16px"></div>
        <div class="loading-skeleton" style="width:24px;height:20px;border-radius:20px"></div>
      </div>
      <div class="column-cards">
        ${Array(2).fill(`
          <div class="content-card">
            <div class="loading-skeleton" style="width:60px;height:16px;margin-bottom:10px"></div>
            <div class="loading-skeleton" style="width:100%;height:14px;margin-bottom:6px"></div>
            <div class="loading-skeleton" style="width:70%;height:14px"></div>
          </div>
        `).join('')}
      </div>
    </div>
  `).join('');
}

function updateConnectionStatus(connected) {
  const el = document.getElementById('connection-status');
  const dot = el.querySelector('.status-dot');

  if (connected) {
    el.style.color = 'var(--green-400)';
    el.style.borderColor = 'rgba(74, 222, 128, 0.2)';
    el.style.background = 'rgba(74, 222, 128, 0.08)';
    dot.style.background = 'var(--green-400)';
    el.querySelector('span').textContent = 'Đã kết nối';
  } else {
    el.style.color = 'var(--orange-400)';
    el.style.borderColor = 'rgba(251, 146, 60, 0.2)';
    el.style.background = 'rgba(251, 146, 60, 0.08)';
    dot.style.background = 'var(--orange-400)';
    el.querySelector('span').textContent = 'Offline (mock data)';
  }
}

function openCardDetail(id) {
  const item = allData.find(d => d.id === id);
  if (!item) return;

  const links = [
    item.outlineUrl ? `<a href="${item.outlineUrl}" target="_blank">📋 Xem Outline</a>` : null,
    item.draftUrl ? `<a href="${item.draftUrl}" target="_blank">📝 Xem Draft</a>` : null,
    item.publishedUrl ? `<a href="${item.publishedUrl}" target="_blank">🚀 Bài Published</a>` : null,
  ].filter(Boolean).join(' · ');

  alert([
    `ID: ${item.id}`,
    `Topic: ${item.topic}`,
    `Loại: ${item.contentType}`,
    `Status: ${item.status}`,
    `Model: ${item.aiModel}`,
    `Editor: ${item.editor || 'Chưa assign'}`,
    `Tokens: ${item.tokensUsed?.toLocaleString() || 0}`,
    `Chi phí: $${item.costUSD?.toFixed(6) || 0}`,
    item.reviewNotes ? `\nGhi chú: ${item.reviewNotes}` : '',
  ].filter(Boolean).join('\n'));
}

function openModal() {
  document.getElementById('modal-add').style.display = 'flex';
}

function closeModal() {
  document.getElementById('modal-add').style.display = 'none';
}

function toggleSidebar() {
  document.getElementById('activity-sidebar').classList.toggle('open');
}

function escapeHtml(str) {
  return str?.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;') || '';
}

function delay(ms) { return new Promise(r => setTimeout(r, ms)); }

// ============================================================
// EVENT LISTENERS
// ============================================================
document.getElementById('btn-refresh').addEventListener('click', async () => {
  const btn = document.getElementById('btn-refresh');
  btn.style.animation = 'spin 0.5s linear';
  setTimeout(() => btn.style.animation = '', 500);
  await loadData();
  addActivity('MANUAL_REFRESH', 'Người dùng refresh data thủ công');
});

document.getElementById('btn-add').addEventListener('click', openModal);

document.getElementById('filter-type').addEventListener('change', applyFilters);
document.getElementById('filter-status').addEventListener('change', applyFilters);
document.getElementById('filter-search').addEventListener('input', applyFilters);

document.getElementById('add-content-form').addEventListener('submit', (e) => {
  e.preventDefault();

  const topic = document.getElementById('input-topic').value;
  const keywords = document.getElementById('input-keywords').value;
  const type = document.getElementById('input-type').value;
  const model = document.getElementById('input-model').value;
  const editor = document.getElementById('input-editor').value;

  // Add to mock data (trong thực tế sẽ call API)
  const typeNames = {
    blog: 'Blog Post', linkedin: 'LinkedIn Post', youtube: 'YouTube Script',
    caption: 'Social Caption', email: 'Email Newsletter', product: 'Product Description',
  };

  const newItem = {
    id: `CONTENT-${String(allData.length + 1).padStart(3, '0')}`,
    date: new Date().toLocaleDateString('vi-VN'),
    topic,
    keywords,
    contentType: typeNames[type],
    aiModel: model.split('/')[1] || model,
    status: 'Pending',
    editor,
    tokensUsed: 0,
    costUSD: 0,
  };

  allData.unshift(newItem);
  applyFilters();
  closeModal();
  addActivity('CONTENT_ADDED', `Mới: ${topic.substring(0, 40)}...`);

  // Simulate status change
  setTimeout(() => {
    newItem.status = 'Generating';
    applyFilters();
    addActivity('STATUS_CHANGE', `${newItem.id} → Generating`);
  }, 2000);

  setTimeout(() => {
    newItem.status = 'Draft Ready';
    newItem.tokensUsed = 1800;
    newItem.costUSD = 0.0045;
    applyFilters();
    addActivity('DRAFT_READY', `${newItem.id} draft xong!`);
  }, 4000);
});

// Click outside modal to close
document.getElementById('modal-add').addEventListener('click', (e) => {
  if (e.target === document.getElementById('modal-add')) closeModal();
});

// Spin animation for refresh button
const style = document.createElement('style');
style.textContent = '@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }';
document.head.appendChild(style);

// ============================================================
// INIT
// ============================================================
(async () => {
  await loadData();

  // Auto-refresh
  setInterval(async () => {
    await loadData();
    addActivity('AUTO_REFRESH', `Auto-refresh lúc ${new Date().toLocaleTimeString('vi-VN')}`);
  }, CONFIG.refreshInterval);
})();
