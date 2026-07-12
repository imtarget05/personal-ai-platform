# Danh Sách Lỗi & Phương Án Giải Quyết (Bug List & Fixes)

Tài liệu này ghi lại các lỗi kỹ thuật và vấn đề vận hành phát sinh trong quá trình xây dựng, thử nghiệm dự án **AI SOP Generator & Internal Process Optimizer**, cùng với giải pháp đã triển khai.

---

## 1. Lỗi Đọc Environment Variables ở Phía Client (Client-Side Env Bundling)
- **Mô tả lỗi:** Ở file `src/app/page.tsx`, component sử dụng `"use client"` cố gắng truy cập biến môi trường `process.env.NEXT_PUBLIC_HAS_API_KEY` để kiểm tra trạng thái Demo. Tuy nhiên, do cơ chế đóng gói (bundling) của Next.js, biến môi trường này không được chuyển giao xuống Client trừ khi được định nghĩa cụ thể tại thời điểm Build. Điều này dẫn đến việc hệ thống luôn hiểu sai rằng đang ở chế độ Demo kể cả khi đã cài đặt API Key đầy đủ trên Server.
- **Ảnh hưởng:** Người dùng không thể sử dụng Claude API thật dù đã cấu hình `.env.local` nếu không build lại toàn bộ dự án.
- **Giải pháp:**
  - Tạo một API Route mới tại `src/app/api/status/route.ts` chạy trên môi trường Server để kiểm tra thực tế cấu hình các biến môi trường (`ANTHROPIC_API_KEY`, `NOTION_API_KEY`, `GOOGLE_SERVICE_ACCOUNT_JSON`, v.v.).
  - Cập nhật client-side component `Home` trong `page.tsx` gọi endpoint `/api/status` này qua `fetch` khi component mount (`useEffect`) để nhận biết chính xác trạng thái cấu hình.
- **Trạng thái:** **Đã sửa (Fixed)**

---

## 2. Lỗi Chặn Kết Nối Mạng Sandbox khi chạy `npm install`
- **Mô tả lỗi:** Trình thực thi (sandbox) chặn các kết nối mạng outbound (`deny(1) network-outbound /private/var/run/mDNSResponder`) khi chạy lệnh cài đặt npm trong môi trường cô lập, khiến quá trình tải các thư viện `@anthropic-ai/sdk`, `@notionhq/client`, `googleapis` liên tục thất bại.
- **Ảnh hưởng:** Không thể cài đặt các dependency và build dự án.
- **Giải pháp:**
  - Gửi yêu cầu phân quyền không cô lập (`unsandboxed`) cho lệnh `npm` thông qua hệ thống phân quyền của Agent.
  - Sau khi được phê duyệt, chạy `npm install` trực tiếp trên hệ thống của người dùng để vượt qua lớp bảo vệ chặn mạng của sandbox.
- **Trạng thái:** **Đã sửa (Fixed)**

---

## 3. Hiệu năng cài đặt cực chậm trên ổ đĩa ngoài USB (Storage Bottleneck)
- **Mô tả lỗi:** Thư mục dự án nằm trên ổ cứng ngoài kết nối qua USB (`/Volumes/ADATA SC750/`). Việc cài đặt `node_modules` (tạo ra hàng chục nghìn file nhỏ lồng nhau) trên định dạng ổ đĩa ngoài hoặc qua USB Hub gặp tình trạng thắt nút cổ chai về tốc độ đọc/ghi I/O (Input/Output).
- **Ảnh hưởng:** Tiến trình `npm install` mất từ 10-15 phút hoặc có thể bị đứng (hang) giữa chừng.
- **Giải pháp:**
  - Tối ưu hóa câu lệnh cài đặt bằng cách loại bỏ các tiến trình quét bảo mật và gây quỹ không cần thiết:
    ```bash
    npm install --no-audit --no-fund --prefer-offline
    ```
  - Khuyến cáo người dùng trong tài liệu chạy trực tiếp lệnh cài đặt trên terminal gốc của máy để tăng tốc độ nếu Agent chạy nền quá chậm.
- **Trạng thái:** **Đã khắc phục & Giám sát (Resolved & Monitored)**

---

## 4. Cảnh báo Cấu hình Next.js (Deprecated Config Key)
- **Mô tả lỗi:** File `next.config.js` sử dụng cấu hình thử nghiệm `experimental.serverComponentsExternalPackages` để xử lý các SDK chạy trên server như `@anthropic-ai/sdk` và `@notionhq/client`. Trình build Next.js cảnh báo cấu hình này đã lỗi thời hoặc cần thay thế tùy phiên bản Next.js.
- **Ảnh hưởng:** Gây ra các cảnh báo (warnings) không mong muốn khi compile dự án.
- **Giải pháp:**
  - Giữ cấu hình tương thích tốt nhất cho Next.js 14.2.5. Sẵn sàng cấu hình chuyển đổi sang `serverExternalPackages` nếu nâng cấp lên Next.js 15.
- **Trạng thái:** **Đã tối ưu hóa (Optimized)**

---

## 5. Lỗi Trích xuất Dòng Log trong API Google Sheets
- **Mô tả lỗi:** Sau khi ghi log thành công vào Google Sheets, API trả về chuỗi phạm vi cập nhật (`updatedRange` ví dụ: `SOP Log!A15:H15`). Cách đọc dòng cũ dùng regex có thể bị sai lệch hoặc trả về `-1` nếu cấu trúc chuỗi trả về thay đổi do cài đặt ngôn ngữ của tài khoản Google Drive.
- **Ảnh hưởng:** API trả về giá trị `sheetsRow: -1` làm người dùng tưởng rằng việc ghi log vào Google Sheets bị lỗi mặc dù thực tế dữ liệu vẫn được ghi nhận.
- **Giải pháp:**
  - Sử dụng regex kiểm tra chặt chẽ và trích xuất số hàng ở cuối chuỗi range một cách linh hoạt (`/(\d+)$/`).
  - Thêm xử lý lỗi try-catch riêng biệt cho Google Sheets để lỗi ở Sheets không làm gián đoạn quá trình lưu SOP vào Notion (Notion lưu thành công là điều kiện tiên quyết).
- **Trạng thái:** **Đã sửa (Fixed)**
