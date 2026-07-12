import { Client } from "@notionhq/client";
import type { EditableSOP } from "@/types/sop";

const notion = new Client({
  auth: process.env.NOTION_API_KEY,
});

const DATABASE_ID = process.env.NOTION_DATABASE_ID || "";

export async function saveSOP(sop: EditableSOP): Promise<string> {
  // Check if we're in demo mode
  if (!process.env.NOTION_API_KEY || !process.env.NOTION_DATABASE_ID) {
    console.warn("Notion API not configured — running in demo mode");
    return "https://notion.so/demo-page";
  }

  const stepsText = sop.steps
    .map(
      (s) =>
        `Bước ${s.id}: ${s.title}\n` +
        `  Mô tả: ${s.description}\n` +
        `  Người phụ trách: ${s.responsible}\n` +
        `  Thời gian: ${s.timeEstimate}\n` +
        `  Checklist:\n${s.checklist.map((c) => `    - ${c}`).join("\n")}` +
        (s.notes ? `\n  Lưu ý: ${s.notes}` : "")
    )
    .join("\n\n");

  const response = await notion.pages.create({
    parent: { database_id: DATABASE_ID },
    properties: {
      // Title
      Title: {
        title: [{ text: { content: sop.title } }],
      },
      // Category
      Category: {
        select: { name: sop.category },
      },
      // Tags
      Tags: {
        multi_select: sop.tags.map((tag) => ({ name: tag })),
      },
      // Department
      Department: {
        rich_text: [{ text: { content: sop.department } }],
      },
      // Owner
      Owner: {
        rich_text: [{ text: { content: sop.owner } }],
      },
      // Version
      Version: {
        rich_text: [{ text: { content: sop.version } }],
      },
      // Status
      Status: {
        select: { name: sop.status },
      },
      // Review Date
      "Review Date": {
        date: { start: sop.reviewDate },
      },
      // Created By
      "Created By": {
        rich_text: [{ text: { content: sop.createdBy } }],
      },
    },
    // Page body content
    children: [
      // Purpose block
      {
        object: "block" as const,
        type: "heading_2" as const,
        heading_2: {
          rich_text: [{ type: "text" as const, text: { content: "🎯 Mục đích" } }],
        },
      },
      {
        object: "block" as const,
        type: "paragraph" as const,
        paragraph: {
          rich_text: [{ type: "text" as const, text: { content: sop.purpose } }],
        },
      },
      // Scope block
      {
        object: "block" as const,
        type: "heading_2" as const,
        heading_2: {
          rich_text: [{ type: "text" as const, text: { content: "📋 Phạm vi áp dụng" } }],
        },
      },
      {
        object: "block" as const,
        type: "paragraph" as const,
        paragraph: {
          rich_text: [{ type: "text" as const, text: { content: sop.scope } }],
        },
      },
      // Steps block
      {
        object: "block" as const,
        type: "heading_2" as const,
        heading_2: {
          rich_text: [{ type: "text" as const, text: { content: "📝 Các bước thực hiện" } }],
        },
      },
      {
        object: "block" as const,
        type: "code" as const,
        code: {
          language: "plain text" as const,
          rich_text: [{ type: "text" as const, text: { content: stepsText } }],
        },
      },
      // Risks block
      {
        object: "block" as const,
        type: "heading_2" as const,
        heading_2: {
          rich_text: [{ type: "text" as const, text: { content: "⚠️ Rủi ro & Lưu ý" } }],
        },
      },
      ...sop.risks.map((risk) => ({
        object: "block" as const,
        type: "bulleted_list_item" as const,
        bulleted_list_item: {
          rich_text: [{ type: "text" as const, text: { content: risk } }],
        },
      })),
      // References
      {
        object: "block" as const,
        type: "heading_2" as const,
        heading_2: {
          rich_text: [{ type: "text" as const, text: { content: "📚 Tài liệu tham khảo" } }],
        },
      },
      ...sop.references.map((ref) => ({
        object: "block" as const,
        type: "bulleted_list_item" as const,
        bulleted_list_item: {
          rich_text: [{ type: "text" as const, text: { content: ref } }],
        },
      })),
      // Raw input
      {
        object: "block" as const,
        type: "heading_2" as const,
        heading_2: {
          rich_text: [{ type: "text" as const, text: { content: "📄 Mô tả gốc" } }],
        },
      },
      {
        object: "block" as const,
        type: "quote" as const,
        quote: {
          rich_text: [
            {
              type: "text" as const,
              text: { content: sop.rawInput.slice(0, 2000) },
            },
          ],
        },
      },
    ],
  });

  const pageId = response.id;
  return `https://www.notion.so/${pageId.replace(/-/g, "")}`;
}
