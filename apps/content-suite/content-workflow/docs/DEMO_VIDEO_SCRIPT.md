# 🎬 Kịch Bản Video Demo — AI Content Workflow System

> **Thời lượng dự kiến:** 3–5 phút.  
> **Mục tiêu:** Trình diễn luồng hoạt động tự động hóa khép kín từ Google Sheets → n8n → OpenRouter AI → Notion & Live Dashboard cho nhà tuyển dụng.

---

## 📽️ Sơ đồ phân cảnh (Storyboard)

| Thời lượng | Phân cảnh hiển thị trên màn hình | Nội dung thuyết minh (Voiceover) |
|------------|---------------------------------|----------------------------------|
| **0:00 - 0:30** | **Mở đầu:** Giao diện Google Sheet trống. Chỉ vào hàng đầu tiên có status `Pending`. | "Xin chào mọi người, hôm nay mình xin demo Hệ thống sản xuất content tự động bằng AI kết hợp Google Sheets, n8n và Notion. Đây là bảng tracking pipeline của mình. Khi mình nhập một chủ đề mới và các từ khóa chính, hệ thống sẽ tự động bắt đầu quy trình viết bài." |
| **0:30 - 1:15** | **AI sinh bài nháp:** Chuyển sang màn hình n8n workflow. Thấy node Webhook kích hoạt, luồng đi qua OpenRouter gọi Claude 3.5 Sonnet. | "Khi có hàng mới, n8n workflow của mình sẽ kích hoạt webhook và gửi yêu cầu sang AI Engine. AI sẽ chạy qua 3 giai đoạn: tạo cấu trúc outline chuẩn SEO, viết bản nháp chi tiết dài 1500 từ và tối ưu từ khóa SEO tự động. Tất cả chỉ mất khoảng 1 phút." |
| **1:15 - 2:00** | **Cập nhật status & Email:** Quay lại Google Sheet, thấy status tự động đổi thành `Draft Ready` và xuất hiện link Google Doc. Sau đó mở hộp thư Email/Slack thấy thông báo gửi đến Editor. | "Ngay khi bản nháp sẵn sàng, trạng thái trên Google Sheet sẽ chuyển sang 'Draft Ready' kèm link xem trước bản nháp. Đồng thời, một email và tin nhắn Slack tự động được gửi tới Editor để thông báo bài viết đã sẵn sàng duyệt." |
| **2:00 - 2:45** | **Duyệt bài & Đồng bộ Notion:** Trực tiếp đổi status trên Sheet từ `Draft Ready` sang `Approved`. Chuyển sang Notion Database, thấy trang bài viết mới được tạo kèm đầy đủ Tags, Category và Metadata. | "Sau khi Editor chỉnh sửa và đổi trạng thái bài viết thành 'Approved', n8n sẽ tự động đẩy nội dung hoàn thiện lên Notion Database. Tại đây bài viết được định dạng chuẩn chỉnh, lưu trữ an toàn và phân loại tự động phục vụ truyền thông." |
| **2:45 - 3:30** | **Live Dashboard & Kết thúc:** Mở dashboard giao diện tối hiển thị cột Kanban và biểu đồ Token/Cost tracker. | "Cuối cùng, dự án được quản lý tập trung qua một Live Dashboard thời gian thực, giúp theo dõi trực quan vị trí các bài viết và kiểm soát chi phí API thực tế. Cảm ơn các bạn đã theo dõi!" |

---

## 💡 Mẹo khi quay video:
1. **Sử dụng công cụ quay màn hình:** Dùng OBS Studio hoặc Loom (free, hỗ trợ vẽ lên màn hình) để quay nét 1080p.
2. **Chuẩn bị dữ liệu mẫu:** Hãy nhập sẵn một topic thực tế như *"5 công cụ AI tốt nhất cho Marketer năm 2026"* để luồng chạy sinh nội dung phong phú.
3. **Chèn nhạc nền nhẹ:** Nhạc nền Lofi nhỏ dưới tiếng nói giúp video chuyên nghiệp hơn.
