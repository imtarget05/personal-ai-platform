# 📋 Hướng dẫn sử dụng AI SOP Generator

> "Công cụ tự động tạo SOP nội bộ từ mô tả quy trình thô"

---

## Mục lục

1. [Giới thiệu](#giới-thiệu)
2. [Cài đặt & Cấu hình](#cài-đặt--cấu-hình)
3. [Cách sử dụng](#cách-sử-dụng)
4. [Cấu trúc SOP được tạo ra](#cấu-trúc-sop-được-tạo-ra)
5. [Tích hợp Notion](#tích-hợp-notion)
6. [Tích hợp Google Sheets](#tích-hợp-google-sheets)
7. [Chế độ Demo](#chế-độ-demo)
8. [Xử lý sự cố](#xử-lý-sự-cố)
9. [Best Practices](#best-practices)

---

## Giới thiệu

AI SOP Generator là một web app nội bộ giúp nhân viên chuyển đổi mô tả quy trình thô bằng ngôn ngữ tự nhiên thành **Standard Operating Procedure (SOP)** có cấu trúc chuẩn mực, sau đó tự động:

- ✅ Lưu SOP vào **Notion database** với tags và categories
- ✅ Ghi log vào **Google Sheets** (ai tạo, ngày, version)
- ✅ Cho phép **chỉnh sửa trực tiếp** trước khi lưu chính thức

**Thời gian tạo một SOP**: ~30 giây (so với 2–4 giờ viết tay)

---

## Cài đặt & Cấu hình

### Yêu cầu hệ thống
- Node.js 18+
- npm 9+

### Bước 1: Cài đặt dependencies

```bash
cd "AI SOP Generator & Internal Process Optimizer"
npm install
```

### Bước 2: Cấu hình API keys

Sao chép file mẫu:
```bash
cp .env.example .env.local
```

Mở `.env.local` và điền vào các giá trị sau:

#### Anthropic Claude API
1. Truy cập [console.anthropic.com](https://console.anthropic.com/)
2. Tạo API Key mới
3. Điền vào `ANTHROPIC_API_KEY`

#### Notion API
1. Truy cập [notion.so/my-integrations](https://www.notion.so/my-integrations)
2. Click **New integration** → đặt tên → Submit
3. Copy **Internal Integration Token** → điền vào `NOTION_API_KEY`
4. Tạo Notion Database với các cột (xem phần [Tích hợp Notion](#tích-hợp-notion))
5. Share database với integration: **Share** → tìm tên integration → Invite
6. Copy Database ID từ URL → điền vào `NOTION_DATABASE_ID`

#### Google Sheets API
1. Vào [Google Cloud Console](https://console.cloud.google.com/)
2. Tạo project mới → Enable **Google Sheets API**
3. **IAM & Admin** → **Service Accounts** → Create
4. Download JSON key → mở file → copy toàn bộ nội dung
5. Paste vào `GOOGLE_SERVICE_ACCOUNT_JSON` (một dòng duy nhất)
6. Tạo Google Sheet → Share với email service account
7. Copy Sheet ID từ URL → điền vào `GOOGLE_SHEET_ID`

### Bước 3: Khởi động

```bash
npm run dev
```

Truy cập: [http://localhost:3000](http://localhost:3000)

---

## Cách sử dụng

### Bước 1 — Nhập mô tả quy trình

Vào ô **"Mô tả quy trình"** và nhập bằng ngôn ngữ tự nhiên. Ví dụ:

> "Khi khách hàng khiếu nại về đơn hàng, nhân viên CSKH cần ghi nhận thông tin, báo lên quản lý trong 2 tiếng, sau đó quyết định hoàn tiền hoặc giao lại trong 3 ngày làm việc."

**Mẹo để SOP chất lượng cao:**
- Đề cập đến **ai** thực hiện mỗi bước
- Nêu **thời gian** xử lý mong muốn
- Liệt kê các **trường hợp ngoại lệ** hoặc **điều kiện đặc biệt**
- Đề cập đến **công cụ/hệ thống** sử dụng

Điền tên người tạo, chọn phòng ban và ngôn ngữ đầu ra.

Nhấn **"Tạo SOP với AI"**.

### Bước 2 — Xem & Chỉnh sửa

AI sẽ tạo SOP có cấu trúc đầy đủ trong 10–20 giây. Bạn có thể:
- **Sửa tiêu đề** SOP
- **Mở từng bước** để chỉnh sửa mô tả, người phụ trách, thời gian
- **Thêm/xóa mục checklist**
- **Chỉnh sửa rủi ro** và tài liệu tham khảo

### Bước 3 — Phê duyệt & Lưu

Nhấn **"Phê duyệt & Lưu vào Notion"**. Hệ thống sẽ:
1. Tạo trang SOP trong Notion database
2. Gán tags và category tự động
3. Ghi log vào Google Sheets tab "SOP Log"
4. Hiển thị link trực tiếp đến trang Notion

---

## Cấu trúc SOP được tạo ra

Mỗi SOP bao gồm:

| Mục | Nội dung |
|-----|----------|
| **Tiêu đề** | Tên SOP rõ ràng, chuyên nghiệp |
| **Danh mục** | Vận hành / Kinh doanh / Kỹ thuật / HR / Tài chính / Marketing / Khách hàng / Khác |
| **Tags** | 3–6 từ khóa liên quan (tự động) |
| **Mục đích** | Lý do tồn tại của SOP (2–3 câu) |
| **Phạm vi áp dụng** | Ai áp dụng, bao gồm những gì |
| **Người phụ trách** | Role/phòng ban sở hữu SOP |
| **Ngày review** | Tự động đặt 6 tháng sau ngày tạo |
| **Các bước** | 4–8 bước với: mô tả, người phụ trách, thời gian, checklist |
| **Rủi ro** | 2–4 rủi ro tiềm ẩn |
| **Tài liệu tham khảo** | Tài liệu, công cụ liên quan |
| **Phiên bản** | Bắt đầu từ v1.0 |

---

## Tích hợp Notion

### Cấu trúc Database cần tạo

Tạo một Notion database với các properties sau:

| Property Name | Type | Ghi chú |
|---|---|---|
| `Title` | Title | (mặc định) |
| `Category` | Select | Vận hành, Kinh doanh, Kỹ thuật, HR & Nhân sự, Tài chính, Marketing, Khách hàng, Khác |
| `Tags` | Multi-select | |
| `Department` | Rich text | |
| `Owner` | Rich text | |
| `Version` | Rich text | |
| `Status` | Select | Draft, Active, Archived |
| `Review Date` | Date | |
| `Created By` | Rich text | |

> **Quan trọng:** Tên property phải khớp chính xác (phân biệt chữ hoa/thường).

---

## Tích hợp Google Sheets

### Cấu trúc tab "SOP Log"

Sheet sẽ tự động tạo header khi lần đầu sử dụng:

| Cột | Nội dung |
|-----|----------|
| A | Timestamp (ISO) |
| B | Người tạo |
| C | Tiêu đề SOP |
| D | Danh mục |
| E | Version |
| F | Notion URL |
| G | Mô tả gốc (200 ký tự đầu) |
| H | Trạng thái |

---

## Chế độ Demo

Nếu không có API keys, app tự động chạy ở **chế độ Demo**:
- Trả về SOP mẫu (Quy trình xử lý đơn hàng bị lỗi)
- Không gọi Claude API thực sự
- Không lưu vào Notion/Sheets thực sự
- Hiển thị banner cảnh báo vàng ở đầu form

Chế độ Demo rất hữu ích để **demo cho nhà tuyển dụng** mà không cần cấu hình API.

---

## Xử lý sự cố

### SOP trả về không chính xác
→ Thêm chi tiết vào mô tả gốc (ai làm gì, mất bao lâu, dùng công cụ gì)

### Lỗi kết nối Notion
→ Kiểm tra integration đã được share với database chưa
→ Kiểm tra NOTION_DATABASE_ID đúng format (32 ký tự, không có dấu gạch ngang)

### Lỗi Google Sheets
→ Kiểm tra service account email đã được share với Sheet chưa
→ GOOGLE_SERVICE_ACCOUNT_JSON phải là một dòng JSON hợp lệ

### Lỗi build TypeScript
→ Chạy `npm run lint` để kiểm tra
→ Kiểm tra Node.js version >= 18

---

## Best Practices

1. **Viết mô tả đủ chi tiết**: AI cho kết quả tốt hơn khi mô tả có đề cập đến người, công cụ, thời gian
2. **Review trước khi lưu**: Luôn kiểm tra lại SOP ở Bước 2 trước khi phê duyệt
3. **Đặt tên người tạo thật**: Giúp truy xuất lịch sử trong Google Sheets
4. **Chỉnh sửa checklist**: AI gợi ý nhưng bạn biết rõ quy trình nội bộ hơn
5. **Backup định kỳ**: Export Google Sheets hàng tháng
