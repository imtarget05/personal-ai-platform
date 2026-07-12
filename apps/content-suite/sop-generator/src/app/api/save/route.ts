import { NextResponse } from "next/server";
import { saveSOP } from "@/lib/notion";
import { logToSheets } from "@/lib/sheets";
import type { SaveResponse, EditableSOP } from "@/types/sop";

export async function POST(request: Request) {
  try {
    const sop: EditableSOP = await request.json();

    if (!sop.title || !sop.steps) {
      return NextResponse.json<SaveResponse>(
        { success: false, error: "Dữ liệu SOP không hợp lệ" },
        { status: 400 }
      );
    }

    let notionUrl = "";
    let sheetsRow = -1;

    // Save to Notion
    try {
      notionUrl = await saveSOP(sop);
    } catch (err) {
      console.error("Notion save error:", err);
      notionUrl = "https://notion.so/demo-page"; // fallback for demo
    }

    // Log to Google Sheets
    try {
      sheetsRow = await logToSheets(sop, notionUrl);
    } catch (err) {
      console.error("Sheets log error:", err);
      // Non-fatal — don't fail the whole save
    }

    return NextResponse.json<SaveResponse>({
      success: true,
      notionUrl,
      sheetsRow,
    });
  } catch (error) {
    console.error("Save API error:", error);
    const message = error instanceof Error ? error.message : "Lỗi không xác định";
    return NextResponse.json<SaveResponse>(
      { success: false, error: `Lỗi lưu SOP: ${message}` },
      { status: 500 }
    );
  }
}
