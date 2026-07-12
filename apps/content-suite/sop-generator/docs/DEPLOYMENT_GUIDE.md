# 🚀 Hướng dẫn Triển khai Lên Production (Vercel Deployment Guide)

Tài liệu này hướng dẫn chi tiết cách deploy ứng dụng **AI SOP Generator & Internal Process Optimizer** lên internet thông qua **Vercel** (miễn phí, nhanh chóng, bảo mật tốt nhất cho Next.js).

---

## 📌 Các bước chuẩn bị trước khi Deploy

Đảm bảo mã nguồn của bạn đã sạch các file rác và chạy tốt ở môi trường cục bộ:
1. Đã dọn dẹp các tệp metadata macOS (`._*`).
2. Dự án đã được build test thành công cục bộ.

---

## 📂 Bước 1: Đẩy mã nguồn lên GitHub

1. Khởi tạo một git repository trên máy của bạn (nếu chưa có):
   ```bash
   git init
   ```
2. Thêm file `.gitignore` để tránh đẩy các file bảo mật (như `.env.local` hoặc `node_modules`):
   ```bash
   git add .
   git commit -m "Initial commit — AI SOP Generator"
   ```
3. Tạo repository mới trên [GitHub](https://github.com/) (chế độ **Private** để bảo mật project).
4. Liên kết repo local với GitHub và đẩy code lên:
   ```bash
   git remote add origin https://github.com/USERNAME/REPO_NAME.git
   git branch -M main
   git push -u origin main
   ```

---

## ☁️ Bước 2: Deploy lên Vercel

1. Đăng nhập vào [Vercel](https://vercel.com/) (Dùng tài khoản GitHub để đồng bộ dễ dàng).
2. Tại màn hình Dashboard, chọn **Add New...** → **Project**.
3. Danh sách các repo của bạn sẽ hiện ra → Tìm repository của dự án và nhấn **Import**.
4. Cấu hình Project:
   * **Framework Preset:** Vercel tự động nhận diện là **Next.js**.
   * **Root Directory:** `./` (Thư mục hiện tại).
   * **Build and Output Settings:** Giữ mặc định.

---

## 🔑 Bước 3: Cấu hình Biến môi trường (Environment Variables)

Mở rộng mục **Environment Variables** trong phần cấu hình của Vercel và điền vào các khóa sau:

| Name | Value | Ghi chú |
| :--- | :--- | :--- |
| `OPENROUTER_API_KEY` | `sk-or-v1-...` | API Key của OpenRouter để tạo SOP |
| `NOTION_API_KEY` | `secret_...` | Notion Integration Token của bạn |
| `NOTION_DATABASE_ID` | `xxxxxxxx...` | ID của Notion Database chứa SOP |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | `{"type":...}` | Chuỗi JSON của Google Service Account |
| `GOOGLE_SHEET_ID` | `xxxxxxxx...` | ID của bảng tính Google Sheet để log lịch sử |

> ⚠️ **Lưu ý quan trọng:** Đối với `GOOGLE_SERVICE_ACCOUNT_JSON`, hãy copy toàn bộ nội dung file JSON vào ô Value dưới dạng một chuỗi JSON (không có dòng xuống hàng).

---

## ⚡ Bước 4: Chạy Build & Triển khai

1. Sau khi cấu hình xong các biến môi trường, nhấn nút **Deploy**.
2. Vercel sẽ tự động tải dependencies, build tối ưu hoá dự án và cung cấp cho bạn một domain truy cập miễn phí có dạng:
   `https://ai-sop-generator.vercel.app/`

---

## 🔄 Cập nhật và Bảo trì

Mỗi lần bạn chỉnh sửa code cục bộ và đẩy lên GitHub (`git push`), Vercel sẽ tự động thực hiện tiến trình biên dịch (CI/CD) và deploy phiên bản mới lên production mà bạn không cần cấu hình lại.
