import { NextResponse } from "next/server";

export async function GET() {
  const isDemo = !process.env.ANTHROPIC_API_KEY && !process.env.OPENROUTER_API_KEY;
  const hasNotion = !!process.env.NOTION_API_KEY && !!process.env.NOTION_DATABASE_ID;
  const hasSheets = !!process.env.GOOGLE_SERVICE_ACCOUNT_JSON && !!process.env.GOOGLE_SHEET_ID;

  return NextResponse.json({
    success: true,
    isDemo,
    hasNotion,
    hasSheets,
  });
}
