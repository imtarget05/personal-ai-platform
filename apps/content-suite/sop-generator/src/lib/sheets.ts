import { google } from "googleapis";
import type { EditableSOP } from "@/types/sop";

async function getAuthClient() {
  const credentialsJson = process.env.GOOGLE_SERVICE_ACCOUNT_JSON;
  if (!credentialsJson) {
    throw new Error("GOOGLE_SERVICE_ACCOUNT_JSON not set");
  }

  const credentials = JSON.parse(credentialsJson);
  const auth = new google.auth.GoogleAuth({
    credentials,
    scopes: ["https://www.googleapis.com/auth/spreadsheets"],
  });
  return auth;
}

export async function logToSheets(
  sop: EditableSOP,
  notionUrl: string
): Promise<number> {
  const sheetId = process.env.GOOGLE_SHEET_ID;
  if (!process.env.GOOGLE_SERVICE_ACCOUNT_JSON || !sheetId) {
    console.warn("Google Sheets not configured — skipping log");
    return -1;
  }

  const auth = await getAuthClient();
  const sheets = google.sheets({ version: "v4", auth });

  // Check if header row exists, create if not
  const headerCheck = await sheets.spreadsheets.values.get({
    spreadsheetId: sheetId,
    range: "SOP Log!A1:H1",
  });

  if (!headerCheck.data.values || headerCheck.data.values.length === 0) {
    await sheets.spreadsheets.values.update({
      spreadsheetId: sheetId,
      range: "SOP Log!A1:H1",
      valueInputOption: "RAW",
      requestBody: {
        values: [
          [
            "Timestamp",
            "Người tạo",
            "Tiêu đề SOP",
            "Danh mục",
            "Version",
            "Notion URL",
            "Mô tả gốc (200 ký tự đầu)",
            "Trạng thái",
          ],
        ],
      },
    });
  }

  // Append data row
  const row = [
    new Date().toISOString(),
    sop.createdBy,
    sop.title,
    sop.category,
    sop.version,
    notionUrl,
    sop.rawInput.slice(0, 200),
    "Đã lưu",
  ];

  const appendResult = await sheets.spreadsheets.values.append({
    spreadsheetId: sheetId,
    range: "SOP Log!A:H",
    valueInputOption: "RAW",
    insertDataOption: "INSERT_ROWS",
    requestBody: { values: [row] },
  });

  const updatedRange = appendResult.data.updates?.updatedRange || "";
  const rowMatch = updatedRange.match(/(\d+)$/);
  return rowMatch ? parseInt(rowMatch[1]) : -1;
}
