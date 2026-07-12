/**
 * Google Apps Script cho Google Sheets Pipeline Tracker
 * =========================================================
 * 
 * Cách cài đặt:
 * 1. Mở Google Sheet của bạn
 * 2. Vào Extensions → Apps Script
 * 3. Copy toàn bộ code này vào editor
 * 4. Điền N8N_WEBHOOK_URL bên dưới
 * 5. Chạy setupTriggers() một lần
 * 6. Authorize permissions khi được hỏi
 */

// ============================================================
// CONFIG – Điền vào các giá trị thực
// ============================================================
const N8N_WEBHOOK_URL = 'http://localhost:5678/webhook/content-trigger';
const SHEET_NAME = 'Pipeline';
const LOG_SHEET_NAME = 'Logs';

// ============================================================
// HEADER ROW (Cột A→N)
// ============================================================
const HEADERS = [
  'ID', 'Date', 'Topic', 'Keywords', 'Content Type',
  'AI Model', 'Status', 'Outline URL', 'Draft URL',
  'Editor', 'Review Notes', 'Published URL', 'Tokens Used', 'Cost (USD)'
];

// ============================================================
// STATUS COLORS
// ============================================================
const STATUS_COLORS = {
  'Pending':    { bg: '#f1f5f9', fg: '#64748b' },
  'Generating': { bg: '#fef9c3', fg: '#854d0e' },
  'Draft Ready':{ bg: '#dbeafe', fg: '#1e40af' },
  'In Review':  { bg: '#ffedd5', fg: '#9a3412' },
  'Approved':   { bg: '#dcfce7', fg: '#166534' },
  'Rejected':   { bg: '#fee2e2', fg: '#991b1b' },
  'Published':  { bg: '#cffafe', fg: '#155e75' },
  'Archived':   { bg: '#ede9fe', fg: '#5b21b6' },
  'Error':      { bg: '#fee2e2', fg: '#991b1b' },
};

// ============================================================
// SETUP: Tạo trigger và khởi tạo sheet
// ============================================================
function setupTriggers() {
  // Xóa triggers cũ
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  
  // Trigger khi có sự thay đổi trong sheet
  ScriptApp.newTrigger('onSheetEdit')
    .forSpreadsheet(SpreadsheetApp.getActive())
    .onEdit()
    .create();
  
  // Trigger mỗi giờ để kiểm tra pipeline
  ScriptApp.newTrigger('hourlyCheck')
    .timeBased()
    .everyHours(1)
    .create();
  
  // Khởi tạo sheet nếu chưa có header
  initSheet();
  
  Logger.log('✅ Triggers đã được setup!');
  SpreadsheetApp.getUi().alert('✅ Setup thành công!\n\nTriggers đã được cài đặt. Giờ bạn có thể thêm topic vào sheet và workflow sẽ tự chạy.');
}

function initSheet() {
  const ss = SpreadsheetApp.getActive();
  let sheet = ss.getSheetByName(SHEET_NAME);
  
  if (!sheet) {
    sheet = ss.insertSheet(SHEET_NAME);
  }
  
  // Set headers nếu row 1 trống
  if (!sheet.getRange('A1').getValue()) {
    sheet.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS]);
    
    // Format header row
    const headerRange = sheet.getRange(1, 1, 1, HEADERS.length);
    headerRange.setBackground('#1e1b4b');
    headerRange.setFontColor('#e0e7ff');
    headerRange.setFontWeight('bold');
    headerRange.setFontSize(11);
    
    // Freeze header row
    sheet.setFrozenRows(1);
    
    // Auto-resize columns
    sheet.autoResizeColumns(1, HEADERS.length);
  }
  
  // Setup Logs sheet
  let logSheet = ss.getSheetByName(LOG_SHEET_NAME);
  if (!logSheet) {
    logSheet = ss.insertSheet(LOG_SHEET_NAME);
    logSheet.getRange('A1:D1').setValues([['Timestamp', 'Content ID', 'Action', 'Message']]);
    logSheet.getRange(1, 1, 1, 4).setBackground('#1e1b4b').setFontColor('#e0e7ff').setFontWeight('bold');
    logSheet.setFrozenRows(1);
  }
}

// ============================================================
// TRIGGER: Khi có edit trong sheet
// ============================================================
function onSheetEdit(e) {
  const sheet = e.source.getActiveSheet();
  
  if (sheet.getName() !== SHEET_NAME) return;
  
  const row = e.range.getRow();
  const col = e.range.getColumn();
  const value = e.value;
  
  // Bỏ qua header row
  if (row <= 1) return;
  
  // Cột G = Status (index 7)
  if (col === 7) {
    onStatusChange(sheet, row, value);
  }
  
  // Nếu nhập topic mới vào cột C và chưa có ID
  if (col === 3 && value) {
    const id = sheet.getRange(row, 1).getValue();
    if (!id) {
      autoFillRow(sheet, row);
    }
  }
}

function onStatusChange(sheet, row, newStatus) {
  // Color-code row theo status
  colorCodeRow(sheet, row, newStatus);
  
  // Trigger n8n webhook
  const rowData = getRowData(sheet, row);
  triggerN8nWebhook({ ...rowData, status: newStatus, event: 'STATUS_CHANGE' });
  
  // Log
  logAction(rowData.id, 'STATUS_CHANGE', `Status → ${newStatus}`);
}

// ============================================================
// AUTO-FILL khi thêm topic mới
// ============================================================
function autoFillRow(sheet, row) {
  const lastId = getLastId(sheet);
  const newId = `CONTENT-${String(lastId + 1).padStart(3, '0')}`;
  
  // Set ID
  sheet.getRange(row, 1).setValue(newId);
  
  // Set Date
  sheet.getRange(row, 2).setValue(new Date().toLocaleDateString('vi-VN'));
  
  // Set Status = Pending
  sheet.getRange(row, 7).setValue('Pending');
  
  // Color-code
  colorCodeRow(sheet, row, 'Pending');
  
  // Log
  logAction(newId, 'CREATED', `Topic: ${sheet.getRange(row, 3).getValue()}`);
  
  // Trigger webhook
  const rowData = getRowData(sheet, row);
  triggerN8nWebhook({ ...rowData, event: 'NEW_CONTENT' });
  
  Logger.log(`✅ Auto-filled row ${row}: ${newId}`);
}

// ============================================================
// COLOR CODE ROW
// ============================================================
function colorCodeRow(sheet, row, status) {
  const colors = STATUS_COLORS[status] || { bg: '#ffffff', fg: '#000000' };
  const numCols = HEADERS.length;
  
  sheet.getRange(row, 1, 1, numCols)
    .setBackground(colors.bg)
    .setFontColor(colors.fg);
  
  // Status cell đậm hơn
  sheet.getRange(row, 7)
    .setFontWeight('bold');
}

// ============================================================
// N8N WEBHOOK TRIGGER
// ============================================================
function triggerN8nWebhook(data) {
  if (!N8N_WEBHOOK_URL || N8N_WEBHOOK_URL === 'http://localhost:5678/webhook/content-trigger') {
    Logger.log('[WEBHOOK SKIPPED] N8N_WEBHOOK_URL chưa được cấu hình');
    return;
  }
  
  try {
    const response = UrlFetchApp.fetch(N8N_WEBHOOK_URL, {
      method: 'post',
      contentType: 'application/json',
      payload: JSON.stringify({
        ...data,
        timestamp: new Date().toISOString(),
        source: 'google-apps-script',
      }),
      muteHttpExceptions: true,
    });
    
    Logger.log(`Webhook response: ${response.getResponseCode()} - ${response.getContentText().substring(0, 100)}`);
  } catch (err) {
    Logger.log(`Webhook error: ${err}`);
  }
}

// ============================================================
// HOURLY CHECK
// ============================================================
function hourlyCheck() {
  const sheet = SpreadsheetApp.getActive().getSheetByName(SHEET_NAME);
  if (!sheet) return;
  
  const data = sheet.getDataRange().getValues();
  let pendingCount = 0;
  let draftReadyCount = 0;
  
  for (let i = 1; i < data.length; i++) {
    const status = data[i][6]; // Cột G
    if (status === 'Pending') pendingCount++;
    if (status === 'Draft Ready') draftReadyCount++;
  }
  
  Logger.log(`Hourly check: ${pendingCount} Pending, ${draftReadyCount} Draft Ready`);
  logAction('SYSTEM', 'HOURLY_CHECK', `Pending: ${pendingCount}, Draft Ready: ${draftReadyCount}`);
}

// ============================================================
// MENU TRONG SHEET
// ============================================================
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('🤖 AI Workflow')
    .addItem('Setup Triggers', 'setupTriggers')
    .addItem('Re-color All Rows', 'recolorAllRows')
    .addItem('Export Stats', 'exportStats')
    .addSeparator()
    .addItem('Add Sample Data', 'addSampleData')
    .addItem('Clear All Data', 'clearAllData')
    .addToUi();
}

function recolorAllRows() {
  const sheet = SpreadsheetApp.getActive().getSheetByName(SHEET_NAME);
  const lastRow = sheet.getLastRow();
  
  for (let row = 2; row <= lastRow; row++) {
    const status = sheet.getRange(row, 7).getValue();
    if (status) colorCodeRow(sheet, row, status);
  }
  
  SpreadsheetApp.getUi().alert('✅ Đã color-code lại tất cả rows!');
}

function exportStats() {
  const sheet = SpreadsheetApp.getActive().getSheetByName(SHEET_NAME);
  const data = sheet.getDataRange().getValues();
  
  const stats = {};
  let totalTokens = 0;
  let totalCost = 0;
  
  for (let i = 1; i < data.length; i++) {
    const status = data[i][6];
    stats[status] = (stats[status] || 0) + 1;
    totalTokens += parseInt(data[i][12]) || 0;
    totalCost += parseFloat(data[i][13]) || 0;
  }
  
  let message = '📊 THỐNG KÊ PIPELINE\n\n';
  message += `Tổng content: ${data.length - 1}\n\n`;
  message += 'Theo status:\n';
  Object.entries(stats).forEach(([s, c]) => { message += `  ${s}: ${c}\n`; });
  message += `\nTổng tokens: ${totalTokens.toLocaleString()}`;
  message += `\nTổng chi phí: $${totalCost.toFixed(4)} USD`;
  
  SpreadsheetApp.getUi().alert(message);
}

// ============================================================
// HELPERS
// ============================================================
function getRowData(sheet, row) {
  const values = sheet.getRange(row, 1, 1, HEADERS.length).getValues()[0];
  return {
    id: values[0], date: values[1], topic: values[2],
    keywords: values[3], contentType: values[4], aiModel: values[5],
    status: values[6], outlineUrl: values[7], draftUrl: values[8],
    editor: values[9], reviewNotes: values[10], publishedUrl: values[11],
    tokensUsed: values[12], costUSD: values[13],
  };
}

function getLastId(sheet) {
  const lastRow = sheet.getLastRow();
  if (lastRow <= 1) return 0;
  
  for (let row = lastRow; row >= 2; row--) {
    const id = sheet.getRange(row, 1).getValue();
    if (id && id.startsWith('CONTENT-')) {
      return parseInt(id.split('-')[1]) || 0;
    }
  }
  return 0;
}

function logAction(contentId, action, message) {
  const logSheet = SpreadsheetApp.getActive().getSheetByName(LOG_SHEET_NAME);
  if (!logSheet) return;
  
  logSheet.appendRow([
    new Date().toISOString(),
    contentId,
    action,
    message,
  ]);
}

function addSampleData() {
  const sheet = SpreadsheetApp.getActive().getSheetByName(SHEET_NAME);
  const samples = [
    ['CONTENT-001', '01/01/2026', 'Cách học tiếng Anh hiệu quả', 'học tiếng Anh, phương pháp', 'Blog Post', 'claude-3.5-sonnet', 'Published', '', '', 'Minh Anh', '', 'https://blog.example.com/hoc-tieng-anh', 2450, 0.00735],
    ['CONTENT-002', '03/01/2026', 'Top 10 công cụ AI cho marketer 2026', 'AI marketing, công cụ AI', 'LinkedIn Post', 'gpt-4o', 'Archived', '', '', 'Thu Hằng', '', '', 980, 0.00196],
    ['CONTENT-003', '05/01/2026', 'Bí quyết tăng followers Instagram', 'tăng follower, Instagram', 'Social Caption', 'gpt-4o-mini', 'Published', '', '', 'Quang Huy', '', 'https://blog.example.com/tang-follower', 420, 0.000063],
  ];
  
  samples.forEach((row, i) => {
    sheet.appendRow(row);
    colorCodeRow(sheet, sheet.getLastRow(), row[6]);
  });
  
  SpreadsheetApp.getUi().alert(`✅ Đã thêm ${samples.length} sample rows!`);
}

function clearAllData() {
  const ui = SpreadsheetApp.getUi();
  const response = ui.alert('⚠️ Xóa tất cả data?', 'Hành động này không thể hoàn tác!', ui.ButtonSet.YES_NO);
  
  if (response === ui.Button.YES) {
    const sheet = SpreadsheetApp.getActive().getSheetByName(SHEET_NAME);
    const lastRow = sheet.getLastRow();
    if (lastRow > 1) {
      sheet.deleteRows(2, lastRow - 1);
    }
    ui.alert('✅ Đã xóa tất cả data (giữ lại header)');
  }
}
