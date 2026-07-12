# Prompt Template: Outline Generator
# Dùng cho: Tất cả loại content cần cấu trúc rõ ràng (Blog, LinkedIn, YouTube, Email)

---

## Metadata
- **Version**: v1.2 (đã tối ưu lần 3)
- **Best model**: claude-3.5-sonnet, gpt-4o
- **Avg tokens**: 400-600
- **Last tested**: 2026-06

---

## Input Variables
- `{{topic}}` – Chủ đề chính của bài content
- `{{keywords}}` – Danh sách từ khóa SEO (cách nhau bằng dấu phẩy)
- `{{content_type}}` – Loại content (Blog Post / LinkedIn / YouTube Script / Email)
- `{{word_count}}` – Số từ mục tiêu (ví dụ: 1000-2000 từ)
- `{{extra_instructions}}` – Yêu cầu đặc biệt thêm (nếu có)

---

## Prompt

```
Bạn là chuyên gia content marketing với 10 năm kinh nghiệm tại thị trường Việt Nam.

Nhiệm vụ: Tạo một outline chi tiết cho {{content_type}} về chủ đề "{{topic}}".

Thông tin đầu vào:
- Chủ đề: {{topic}}
- Từ khóa SEO cần xuất hiện: {{keywords}}
- Loại content: {{content_type}}
- Độ dài mục tiêu: {{word_count}}
{{extra_instructions}}

Yêu cầu outline:
1. Tiêu đề chính (H1) – hấp dẫn, chứa từ khóa chính, dưới 70 ký tự
2. Mô tả ngắn (2-3 câu tóm tắt nội dung sẽ cover)
3. Cấu trúc bài viết với H2 và H3:
   - Mỗi H2 có 2-4 H3 con
   - Mỗi mục ghi rõ điểm chính sẽ viết (1-2 câu)
   - Đánh dấu H2 nào sẽ chứa từ khóa nào
4. Call to Action đề xuất ở cuối bài

Format output:
---
# [Tiêu đề H1]

**Tóm tắt**: [2-3 câu]

## [H2: Mục 1] — Từ khóa: [keyword]
   - Điểm chính: [mô tả ngắn]
   ### [H3: Sub-mục 1.1]
      - Sẽ cover: [nội dung]
   ### [H3: Sub-mục 1.2]
      - Sẽ cover: [nội dung]

## [H2: Mục 2] ...

**CTA đề xuất**: [gợi ý call-to-action]
---

Viết outline bằng tiếng Việt, chuyên nghiệp, đúng SEO.
```

---

## Ví dụ Output mẫu

**Input**: topic = "Cách học tiếng Anh hiệu quả", type = Blog Post

```
---
# 7 Cách Học Tiếng Anh Hiệu Quả Tại Nhà Cho Người Bận Rộn

**Tóm tắt**: Bạn muốn học tiếng Anh nhưng không có thời gian? Bài viết này tổng hợp 7 phương pháp đã được kiểm chứng, phù hợp ngay cả khi bạn chỉ có 20 phút mỗi ngày.

## 1. Tại Sao Học Tiếng Anh Truyền Thống Không Hiệu Quả — Từ khóa: học tiếng Anh, phương pháp học
   - Điểm chính: Phân tích vì sao 80% người học thất bại
   ### 1.1. Học sai phương pháp
      - Sẽ cover: Ghi nhớ từ vựng đơn lẻ, học ngữ pháp quá nhiều
   ### 1.2. Thiếu môi trường luyện tập
      - Sẽ cover: Giải pháp tạo môi trường tiếng Anh tại nhà

## 2. 7 Phương Pháp Học Tiếng Anh Hiệu Quả — Từ khóa: hiệu quả, tại nhà
   ### 2.1. Spaced Repetition với Anki
   ### 2.2. Shadowing technique
   ...

**CTA đề xuất**: "Tải ngay checklist 30 ngày học tiếng Anh miễn phí"
---
```

---

## Tips Tối Ưu

- **Cho blog kỹ thuật**: Thêm "Yêu cầu có ví dụ code/số liệu cho mỗi H2"
- **Cho content viral**: Thêm "Tiêu đề phải dạng list number (7 cách, 5 bí quyết...)"
- **Cho content E-A-T**: Thêm "Mỗi mục cần có nguồn tham khảo đề xuất"
