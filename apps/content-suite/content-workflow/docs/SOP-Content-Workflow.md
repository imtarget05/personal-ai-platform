# SOP – AI Content Workflow System
## Standard Operating Procedure v1.0

> **Mục đích**: Hướng dẫn vận hành hệ thống sản xuất content tự động với AI  
> **Dành cho**: Content team, editor, và bất kỳ ai cần sử dụng workflow  
> **Cập nhật lần cuối**: Tháng 6/2026

---

## 📋 Mục Lục

1. [Tổng quan hệ thống](#1-tổng-quan)
2. [Luồng công việc](#2-luồng-công-việc)
3. [Hướng dẫn nhập topic mới](#3-nhập-topic-mới)
4. [Hướng dẫn review bản nháp AI](#4-review-bản-nháp)
5. [Hướng dẫn approve và publish](#5-approve-và-publish)
6. [Xử lý khi AI viết không tốt](#6-xử-lý-khi-ai-viết-không-tốt)
7. [Quản lý chi phí API](#7-quản-lý-chi-phí)
8. [Troubleshooting](#8-troubleshooting)
9. [FAQ](#9-faq)

---

## 1. Tổng Quan

Hệ thống này tự động hóa **80% quy trình sản xuất content** thông qua:

```
📥 Nhập topic     →  🤖 AI sinh outline + draft
📝 Draft sẵn sàng →  👁️  Editor review
✅ Approve        →  📦 Lưu vào Notion
```

**Tools sử dụng:**
| Tool | Vai trò | URL |
|------|---------|-----|
| Google Sheets | Pipeline tracker | [Link sheet] |
| OpenRouter | AI API (Claude/GPT-4) | openrouter.ai |
| n8n | Automation engine | localhost:5678 |
| Notion | Lưu trữ final | notion.so |
| Dashboard | Theo dõi real-time | localhost:3000 |

---

## 2. Luồng Công Việc

```
┌─────────────────────────────────────────────────────────────────┐
│                    AI CONTENT PIPELINE                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  [1] Nhập topic     [2] AI Generate    [3] Review              │
│   vào Sheets    →   Outline + Draft  →  bởi editor             │
│   (thủ công)       (tự động ~2 phút)   (thủ công)              │
│                          ↓                   ↓                  │
│                    Status: Draft     Approve / Reject           │
│                      Ready               ↓                      │
│                          ↓         [4] Lưu Notion              │
│                    Email + Slack    (tự động)                   │
│                    notification                                 │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Thời gian xử lý trung bình:**
- AI generate outline: ~30 giây
- AI viết bản nháp: ~1-2 phút
- Human review: 15-30 phút
- Tổng từ input đến approved: ~2-4 giờ

---

## 3. Nhập Topic Mới

### Bước 1: Mở Google Sheet Pipeline
Link: [YOUR_GOOGLE_SHEET_URL]

### Bước 2: Thêm hàng mới
Kéo xuống dưới cùng và điền vào **4 cột bắt buộc**:

| Cột | Tên | Ghi chú |
|-----|-----|---------|
| C | Topic | Tiêu đề/chủ đề content – càng cụ thể càng tốt |
| D | Keywords | Từ khóa SEO, cách nhau bằng dấu phẩy |
| E | Content Type | Chọn: Blog Post / LinkedIn Post / YouTube Script / Social Caption / Email Newsletter / Product Description |
| F | AI Model | Chọn: claude-3.5-sonnet (tốt nhất) / gpt-4o / gpt-4o-mini (rẻ nhất) |

> ⚠️ **Quan trọng**: KHÔNG cần điền cột A (ID), B (Date), G (Status) – hệ thống tự điền.

### Bước 3: Chờ n8n xử lý
Sau khi lưu, n8n sẽ:
1. Phát hiện hàng mới (polling mỗi 1 phút)
2. Gọi OpenRouter API để sinh outline + draft
3. Cập nhật Status → "Draft Ready"
4. Gửi email + Slack notification cho editor

**Thời gian chờ: 2-5 phút**

### Tips cho Topic tốt:
✅ **Nên**: "7 cách học tiếng Anh hiệu quả tại nhà cho người bận rộn"  
✅ **Nên**: "Review Samsung S26 Ultra: Camera có thật sự tốt hơn iPhone?"  
❌ **Tránh**: "học tiếng anh"  
❌ **Tránh**: "review điện thoại"

---

## 4. Review Bản Nháp AI

### Khi nhận được notification email/Slack:

1. Click link trong notification để mở Google Doc (Draft)
2. Đọc toàn bộ bản nháp với checklist sau:

### ✅ Checklist Review

**Nội dung:**
- [ ] Thông tin chính xác, không có sự kiện/số liệu sai
- [ ] Đủ độ dài theo yêu cầu (Blog: 1000-2000 từ, LinkedIn: 300-500 từ...)
- [ ] Có ví dụ cụ thể, không quá chung chung
- [ ] Giọng văn tự nhiên, không cứng như robot

**SEO:**
- [ ] Từ khóa chính có trong tiêu đề (H1)
- [ ] Từ khóa có trong đoạn văn đầu tiên
- [ ] Có ít nhất 2-3 H2 subheading
- [ ] Có call-to-action ở cuối

**Định dạng:**
- [ ] H1, H2, H3 được dùng đúng
- [ ] Đoạn văn không quá dài (max 150 từ/đoạn)
- [ ] Bullet points cho nội dung có thể liệt kê

### Sau khi review:

**Nếu Approve:**
1. Cập nhật cột G (Status) → "Approved" trong Sheets
2. (Optional) Thêm ghi chú vào cột K (Review Notes)
3. n8n sẽ tự động lưu vào Notion

**Nếu Reject (cần sửa lại):**
1. Cập nhật cột G → "Rejected"
2. Điền lý do vào cột K (Review Notes): VD: "Cần thêm số liệu, tone quá formal"
3. Thay đổi cột G → "Pending" để AI generate lại
4. (Optional) Sửa topic hoặc thêm extra_instructions

---

## 5. Approve Và Publish

### Khi content được Approve:
n8n tự động lưu bản final vào Notion database.

### Sau khi publish lên platform thực:
1. Copy URL bài đã publish
2. Paste vào cột L (Published URL) trong Sheets
3. Cập nhật cột G → "Published"

### Archive:
Sau khi confirm published và không cần chỉnh sửa gì thêm:
- Cập nhật Status → "Archived"

---

## 6. Xử Lý Khi AI Viết Không Tốt

### Vấn đề thường gặp và cách fix:

**Vấn đề 1: AI viết quá chung chung, thiếu ví dụ cụ thể**
```
Fix: Thêm vào topic: "kèm ví dụ thực tế và số liệu cụ thể"
VD: "Cách tăng traffic website [kèm case study và số liệu thực]"
```

**Vấn đề 2: Giọng văn quá formal/robotic**
```
Fix: Thêm instruction: "viết theo phong cách thân thiện, như email gửi bạn bè"
Hoặc chuyển sang model Claude thay vì GPT-4o-mini
```

**Vấn đề 3: Content không đúng độ dài**
```
Fix: Ghi rõ trong topic: "viết khoảng 1500 từ"
Hoặc thay model: Claude 3.5 Sonnet tốt hơn cho content dài
```

**Vấn đề 4: Thông tin sai hoặc lỗi thời**
```
Fix: Content liên quan đến facts/số liệu, tốt nhất nên kiểm tra lại bằng tay
Rule: Không trust 100% AI với số liệu, sự kiện cụ thể
```

**Vấn đề 5: AI không theo đúng format yêu cầu**
```
Fix: Xem và chỉnh sửa prompt template trong /prompts/
Hoặc thêm vào cuối topic: "[BẮT BUỘC: Dùng format H1>H2>H3, có bullet points]"
```

---

## 7. Quản Lý Chi Phí

### Chi phí ước tính theo model:

| Model | Rẻ nhất cho | Tốt nhất cho |
|-------|-------------|-------------|
| `gpt-4o-mini` | Caption, LinkedIn ngắn | Test, draft sơ |
| `gpt-4o` | Blog trung bình | Nội dung cân bằng |
| `claude-3.5-sonnet` | Không phải rẻ nhất | Blog dài, YouTube script |
| `gemini-pro-1.5` | Đa ngôn ngữ | Multi-language content |

### Theo dõi chi phí:
- Xem cột M (Tokens Used) và N (Cost USD) trong Sheets
- Dashboard hiển thị tổng cost tháng
- Budget gợi ý: **< $5/tháng** cho team 2-3 người (20-30 bài/tháng)

### Tối ưu chi phí:
1. Dùng `gpt-4o-mini` cho draft đầu tiên → review → chỉ dùng claude cho final
2. Tối ưu prompt ngắn gọn hơn (token ít hơn = rẻ hơn)
3. Cache outline nếu viết nhiều bài cùng topic

---

## 8. Troubleshooting

### n8n không trigger:
```
1. Kiểm tra n8n đang chạy: http://localhost:5678
2. Kiểm tra workflow đang Active (không phải paused)
3. Kiểm tra credentials Google Sheets còn valid
4. Thử trigger thủ công từ n8n UI
```

### OpenRouter API lỗi:
```
1. Kiểm tra OPENROUTER_API_KEY trong .env
2. Kiểm tra account balance: https://openrouter.ai/account
3. Xem error message trong n8n execution log
4. Common: 429 = rate limit → n8n sẽ tự retry sau 30 giây
```

### Notification không gửi:
```
Email: Kiểm tra Gmail App Password còn valid
Slack: Kiểm tra Slack webhook URL trong n8n credentials
Thử test credentials trực tiếp trong n8n
```

### Status không update trong Sheets:
```
1. Kiểm tra Service Account email có quyền edit sheet
2. Kiểm tra GOOGLE_SHEETS_ID đúng chưa
3. Xem error trong n8n execution log
```

---

## 9. FAQ

**Q: Tôi có thể thêm loại content mới không?**  
A: Được! Tạo file prompt mới trong `/prompts/`, sau đó thêm vào `CONTENT_TYPES` trong `generate-content.js`.

**Q: Làm thế nào để đổi AI model mặc định?**  
A: Thay đổi `DEFAULT_AI_MODEL` trong file `.env`. Xem danh sách models tại openrouter.ai/models.

**Q: Tôi có thể chạy nhiều content cùng lúc không?**  
A: n8n xử lý tuần tự để tránh rate limit. Nếu muốn parallel, tăng rate limit delay trong `.env`.

**Q: Có thể dùng model tiếng Anh để viết content tiếng Việt không?**  
A: Tất cả models đều hỗ trợ tiếng Việt tốt. Claude và GPT-4o cho kết quả tốt nhất.

**Q: Làm thế nào để backup dữ liệu?**  
A: Google Sheets tự động backup. Với Notion, dùng tính năng Export để backup định kỳ.

---

*SOP được viết bởi AI Content Workflow System | Cập nhật: 06/2026*
