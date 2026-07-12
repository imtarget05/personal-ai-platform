const { Client } = require("@notionhq/client");
const fs = require("fs");
const path = require("path");

// Try to load env from .env.local
const envPath = path.join(__dirname, "..", ".env.local");
if (fs.existsSync(envPath)) {
  const envContent = fs.readFileSync(envPath, "utf-8");
  envContent.split("\n").forEach((line) => {
    const match = line.match(/^\s*([^#=]+)\s*=\s*(.*)$/);
    if (match) {
      const key = match[1].trim();
      let val = match[2].trim();
      if (val.startsWith('"') && val.endsWith('"')) val = val.slice(1, -1);
      process.env[key] = val;
    }
  });
}

const apiKey = process.env.NOTION_API_KEY;
if (!apiKey) {
  console.error("❌ Error: NOTION_API_KEY is not defined in .env.local or environment.");
  process.exit(1);
}

const notion = new Client({ auth: apiKey });

// We need a parent page ID to create the database under it
const parentPageId = process.argv[2];

if (!parentPageId) {
  console.log(`
🚀 Notion Database Setup Script for AI SOP Generator
-----------------------------------------------------
Cách dùng:
  node scripts/setup-notion.js <PARENT_PAGE_ID>

Trong đó <PARENT_PAGE_ID> là ID của trang Notion cha nơi bạn muốn tạo Database.
Bạn có thể tìm ID này ở cuối đường dẫn URL của trang Notion đó.
  Ví dụ: https://www.notion.so/My-Workspace-abc123xyz789 -> ID là abc123xyz789
`);
  process.exit(0);
}

async function run() {
  console.log("⏳ Đang kết nối tới Notion API...");
  try {
    const database = await notion.databases.create({
      parent: { page_id: parentPageId.replace(/-/g, "") },
      title: [
        {
          type: "text",
          text: { content: "AI SOP Database" },
        },
      ],
      icon: {
        type: "emoji",
        emoji: "📋",
      },
      properties: {
        Title: {
          title: {}, // The title property (Name of the SOP)
        },
        Category: {
          select: {
            options: [
              { name: "Vận hành", color: "blue" },
              { name: "Kinh doanh", color: "green" },
              { name: "Kỹ thuật", color: "purple" },
              { name: "HR & Nhân sự", color: "orange" },
              { name: "Tài chính", color: "yellow" },
              { name: "Marketing", color: "pink" },
              { name: "Khách hàng", color: "red" },
              { name: "Khác", color: "gray" },
            ],
          },
        },
        Tags: {
          multi_select: {},
        },
        Department: {
          rich_text: {},
        },
        Owner: {
          rich_text: {},
        },
        Version: {
          rich_text: {},
        },
        Status: {
          select: {
            options: [
              { name: "Draft", color: "yellow" },
              { name: "Active", color: "green" },
              { name: "Archived", color: "red" },
            ],
          },
        },
        "Review Date": {
          date: {},
        },
        "Created By": {
          rich_text: {},
        },
      },
    });

    console.log("\n✅ Tạo Database thành công!");
    console.log("-----------------------------------------");
    console.log(`Database ID của bạn: ${database.id}`);
    console.log(`Đường dẫn Database: ${database.url}`);
    console.log("-----------------------------------------");
    console.log("👉 Vui lòng sao chép Database ID ở trên và dán vào biến NOTION_DATABASE_ID trong file .env.local!");
  } catch (error) {
    console.error("❌ Lỗi khi tạo Database:", error.message);
    if (error.code === "object_not_found") {
      console.error("Gợi ý: Hãy chắc chắn bạn đã chia sẻ quyền truy cập trang cha (Share -> Invite) với Notion Integration của bạn.");
    }
  }
}

run();
