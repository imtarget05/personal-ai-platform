# 📋 Bộ SOP Mẫu — AI SOP Generator

10 SOP thực tế mẫu để demo và kiểm thử tool

---

## SOP 1: Quy trình xử lý đơn hàng bị lỗi

**Danh mục**: Vận hành | **Phòng ban**: CSKH & Vận hành | **Version**: 1.0

**Prompt gốc đã nhập:**
> "Khi có đơn hàng bị lỗi (hỏng, thiếu, sai sản phẩm), nhân viên CSKH cần tiếp nhận, xác minh, báo cáo lên tổ trưởng, sau đó xử lý hoàn tiền hoặc giao lại trong 3 ngày làm việc"

**Kết quả AI tạo ra:**
- 6 bước thực hiện rõ ràng
- Người phụ trách: CSKH → Tổ trưởng → Kho/Kế toán
- Checklist đầy đủ mỗi bước (4–5 mục)
- 4 rủi ro được nhận diện

---

## SOP 2: Quy trình Onboarding Nhân viên mới

**Danh mục**: HR & Nhân sự | **Phòng ban**: HR | **Version**: 1.0

**Prompt gốc:**
> "Quy trình chào đón nhân viên mới từ ngày đầu đến hết tuần đầu tiên. Bao gồm chuẩn bị thiết bị, tài khoản, giới thiệu team, training cơ bản, và assign buddy"

**Kết quả:**
- 7 bước (Trước ngày 1 → Ngày 1 → Tuần 1)
- Phân công rõ: HR Manager, IT, Trưởng phòng, Buddy
- Checklist thiết bị, tài khoản, tài liệu

---

## SOP 3: Quy trình Backup Dữ liệu hàng ngày

**Danh mục**: Kỹ thuật | **Phòng ban**: IT | **Version**: 1.0

**Prompt gốc:**
> "Mỗi ngày lúc 23:00, bộ phận IT cần backup toàn bộ database production, kiểm tra tính toàn vẹn, lưu lên S3 và gửi báo cáo. Nếu backup thất bại thì alert ngay Slack"

**Kết quả:**
- 5 bước (Khởi tạo → Thực thi → Verify → Upload → Alert)
- Time: Tự động 23:00 → Hoàn thành trước 01:00
- Checklist verify: size, checksum, restore test

---

## SOP 4: Quy trình Phê duyệt Ngân sách

**Danh mục**: Tài chính | **Phòng ban**: Tài chính & Kế toán | **Version**: 1.0

**Prompt gốc:**
> "Khi có yêu cầu chi tiêu trên 5 triệu, cần lập phiếu đề xuất, trình trưởng phòng, nếu trên 20 triệu thì cần thêm CFO duyệt, sau đó kế toán xử lý thanh toán trong 3 ngày"

**Kết quả:**
- 6 bước với phân nhánh theo ngưỡng giá trị
- Approval matrix: Trưởng phòng (<20M) / CFO (≥20M)
- SLA: 3 ngày làm việc

---

## SOP 5: Quy trình Xử lý Khiếu nại Khách hàng

**Danh mục**: Khách hàng | **Phòng ban**: CSKH | **Version**: 1.0

**Prompt gốc:**
> "Khi khách hàng khiếu nại, cần ghi nhận, phân loại mức độ (P1/P2/P3), escalate nếu P1, xử lý trong SLA tương ứng và follow-up sau 3 ngày"

**Kết quả:**
- Priority matrix: P1 (2h) / P2 (24h) / P3 (72h)
- Escalation path rõ ràng
- Follow-up checklist

---

## SOP 6: Quy trình Deploy Code lên Production

**Danh mục**: Kỹ thuật | **Phòng ban**: Engineering | **Version**: 1.0

**Prompt gốc:**
> "Trước khi deploy lên production: code review ít nhất 2 người, CI/CD pass 100%, staging test 24h, thông báo team 1h trước, deploy vào window 2-4 AM, monitor 30 phút sau deploy"

**Kết quả:**
- 8 bước (Pre-deploy → Deploy → Post-deploy)
- Rollback checklist nếu có lỗi
- Monitoring checklist 30 phút

---

## SOP 7: Quy trình Tuyển dụng vị trí mới

**Danh mục**: HR & Nhân sự | **Phòng ban**: HR | **Version**: 1.0

**Prompt gốc:**
> "Quy trình tuyển dụng từ khi có nhu cầu: JD → đăng tin → sàng lọc CV → phỏng vấn 2 vòng → offer → onboarding. Toàn bộ quy trình không quá 30 ngày"

**Kết quả:**
- 7 bước với timeline 30 ngày
- Evaluation scorecard template
- Offer letter checklist

---

## SOP 8: Quy trình Content Review trước khi đăng

**Danh mục**: Marketing | **Phòng ban**: Marketing | **Version**: 1.0

**Prompt gốc:**
> "Trước khi đăng bất kỳ nội dung nào lên mạng xã hội, cần qua Content Creator → Editor → Brand Manager duyệt. Có bảng kiểm tra tone of voice, hình ảnh, hashtag và compliance"

**Kết quả:**
- 5 bước review flow
- Brand guideline checklist
- Compliance checklist (luật quảng cáo)

---

## SOP 9: Quy trình Xử lý Incident IT

**Danh mục**: Kỹ thuật | **Phòng ban**: IT | **Version**: 1.0

**Prompt gốc:**
> "Khi hệ thống bị sự cố: phát hiện → alert on-call → phân loại severity → thông báo stakeholder → khắc phục → post-mortem trong 24h. Critical incident cần CEO được thông báo"

**Kết quả:**
- Severity matrix: SEV1/SEV2/SEV3
- Escalation theo severity
- Post-mortem template

---

## SOP 10: Quy trình Review & Update SOP định kỳ

**Danh mục**: Vận hành | **Phòng ban**: Toàn công ty | **Version**: 1.0

**Prompt gốc:**
> "Mỗi 6 tháng, SOP Owner cần review lại nội dung, cập nhật nếu cần, gửi cho team liên quan duyệt, và update version trong Notion. Nếu quy trình thay đổi lớn, tổ chức training lại"

**Kết quả:**
- 6 bước (Nhắc nhở → Review → Cập nhật → Phê duyệt → Publish → Training nếu cần)
- Version control workflow
- Training checklist khi có major update

---

## Nhận xét về chất lượng

Sau khi test 10 SOP mẫu:

| Chỉ số | Kết quả |
|--------|---------|
| SOP đạt chất lượng ngay lần đầu | 8/10 (80%) |
| Cần chỉnh sửa nhỏ | 2/10 (20%) |
| Cần tạo lại hoàn toàn | 0/10 (0%) |
| Thời gian tạo trung bình | 18 giây |
| Thời gian review + edit | 5–12 phút |
| **Tổng thời gian/SOP** | **~10 phút** |
