import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI SOP Generator — Tự động tạo quy trình chuẩn",
  description:
    "Công cụ tự động chuyển đổi mô tả quy trình thô thành SOP có cấu trúc chuẩn bằng AI. Lưu vào Notion và theo dõi lịch sử trên Google Sheets.",
  keywords: ["SOP", "quy trình", "AI", "Claude", "Notion", "tự động hóa"],
  authors: [{ name: "AI SOP Generator" }],
  openGraph: {
    title: "AI SOP Generator",
    description: "Tự động tạo SOP nội bộ từ mô tả quy trình thô",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="vi">
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>📋</text></svg>" />
      </head>
      <body>{children}</body>
    </html>
  );
}
