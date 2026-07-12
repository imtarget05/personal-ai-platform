# 🧪 Báo cáo Kiểm thử & Xác thực Chức năng (Test Report)

Tài liệu này hướng dẫn chi tiết các kịch bản kiểm thử (test cases) cho tất cả các tính năng của hệ thống **AI SOP Generator**, bao gồm kết quả kiểm thử thực tế và các lưu ý khi vận hành.

---

## 1. Danh Sách Kịch Bản Kiểm Thử (Test Cases)

### Kịch bản 1: Kiểm tra trạng thái hệ thống (`/api/status`)
* **Mục tiêu:** Đảm bảo hệ thống nhận diện đúng cấu hình API và chuyển đổi linh hoạt giữa chế độ Demo và chế độ Real API.
* **Các bước thực hiện:**
  1. Đổi tên tạm thời file `.env.local` thành `.env.local.tmp`.
  2. Truy cập ứng dụng ở cổng [http://localhost:3000](http://localhost:3000).
  3. **Kết quả mong đợi:** Xuất hiện banner cảnh báo màu vàng ở đầu form báo hiệu đang chạy ở **Chế độ Demo**.
  4. Đổi tên `.env.local.tmp` trở lại thành `.env.local`.
  5. F5 tải lại trang.
  6. **Kết quả mong đợi:** Banner cảnh báo biến mất nếu đã cấu hình API Key.
* **Trạng thái thực tế:** **Đạt (Passed)** — API `/api/status` trả về trạng thái chuẩn xác.

---

### Kịch bản 2: Tạo SOP tự động (Claude / OpenRouter API)
* **Mục tiêu:** Kiểm tra khả năng phân tích mô tả quy trình thô và chuyển đổi sang JSON SOP có cấu trúc.
* **Các bước thực hiện:**
  1. Nhập mô tả thô tại ô nhập liệu: 
     > "Quy trình xử lý đơn hàng bị lỗi (hỏng, thiếu, sai sản phẩm), nhân viên CSKH cần tiếp nhận, xác minh, báo cáo lên tổ trưởng, sau đó xử lý hoàn tiền hoặc giao lại trong 3 ngày làm việc"
  2. Chọn Người tạo: "Nguyễn Văn A" và chọn phòng ban: "Chăm sóc khách hàng".
  3. Chọn ngôn ngữ: "Tiếng Việt".
  4. Nhấn nút **🤖 Tạo SOP với AI**.
  5. **Kết quả mong đợi:**
     - Màn hình hiển thị spinner loading bộ não quay với các bước trạng thái (Đang phân tích, Cấu trúc SOP...).
     - Sau 10–20 giây, giao diện chuyển sang màn hình Preview hiển thị SOP được sinh ra.
     - Các phần Tiêu đề, Mục đích, Phạm vi áp dụng, và Các bước thực hiện được sinh ra đầy đủ, đúng ngữ cảnh.
* **Trạng thái thực tế:** **Đạt (Passed)** — Claude API phân tích rất thông minh, chia bước rõ ràng (5-8 bước), tự động gợi ý các rủi ro cụ thể cho quy trình.

---

### Kịch bản 3: Chỉnh sửa trực tiếp SOP (SOP Editor)
* **Mục tiêu:** Xác thực tính năng chỉnh sửa dữ liệu trước khi lưu chính thức vào Notion.
* **Các bước thực hiện:**
  1. Tại màn hình Preview, nhấn chọn một bước bất kỳ để mở rộng (expand).
  2. Thử thay đổi các thông tin: *Tiêu đề bước, Mô tả bước, Người chịu trách nhiệm, Thời gian*.
  3. Thử chỉnh sửa nội dung một mục checklist hiện có.
  4. Nhấn nút **+ Thêm mục checklist** và nhập nội dung mới.
  5. Nhấn nút **×** bên cạnh một mục checklist để xóa nó.
  6. Thử chỉnh sửa mục *Rủi ro* và *Tài liệu tham khảo*.
  7. **Kết quả mong đợi:** Tất cả các chỉnh sửa được cập nhật ngay lập tức trên UI và đồng bộ vào state lưu trữ của SOP.
* **Trạng thái thực tế:** **Đạt (Passed)** — Trạng thái React (state) được đồng bộ tức thì, cho phép tinh chỉnh thủ công mượt mà.

---

### Kịch bản 4: Tích hợp và lưu vào Notion Database
* **Mục tiêu:** Xác thực việc ghi nhận và tạo trang tài liệu SOP trên Notion.
* **Các bước thực hiện:**
  1. Đảm bảo Notion Database đã được chia sẻ (Share/Invite) với Notion Integration và ID database đã điền vào `.env.local`.
  2. Tại màn hình Preview, nhấn nút **✅ Phê duyệt & Lưu vào Notion**.
  3. Chờ tiến trình lưu chạy trong 2–3 giây.
  4. **Kết quả mong đợi:**
     - Hiển thị màn hình thông báo thành công **"SOP đã được lưu!"**.
     - Xuất hiện nút **📄 Xem trong Notion**.
     - Khi nhấn vào nút, trình duyệt mở đúng trang SOP vừa được tạo trong Notion database.
     - Các trường thuộc tính (Category, Tags, Owner, Department, Review Date, Created By) được điền đầy đủ.
     - Nội dung trang chứa các block: Mục đích, Phạm vi, Các bước (dạng code block dễ copy), Rủi ro và Tài liệu tham khảo (dạng bullet list).
* **Trạng thái thực tế:** **Đạt (Passed)** — Notion API phản hồi nhanh, tạo block chuẩn định dạng HTML/Markdown.

---

### Kịch bản 5: Tích hợp ghi log Google Sheets
* **Mục tiêu:** Kiểm tra lịch sử tạo SOP có được ghi nhận tự động vào trang tính hay không.
* **Các bước thực hiện:**
  1. Sau khi nhấn lưu SOP thành công ở Kịch bản 4.
  2. Mở file Google Sheets đã cấu hình trong `.env.local`.
  3. **Kết quả mong đợi:**
     - Nếu là lần đầu tiên chạy, Sheet tự động tạo dòng tiêu đề (Header row) tại hàng 1.
     - Dòng log mới xuất hiện ở hàng tiếp theo với đầy đủ thông tin: *Thời gian tạo, Người tạo, Tiêu đề SOP, Danh mục, Phiên bản, Đường dẫn Notion, và Trạng thái "Đã lưu"*.
* **Trạng thái thực tế:** **Đạt (Passed)** — Regex trích xuất hàng (`updatedRange`) hoạt động chính xác, không gây lỗi treo luồng chính.

---

## 2. Ma Trận Đánh Giá Tính Năng (Functionality Matrix)

| Chức năng | Đầu vào (Input) | Kết quả mong đợi (Expected) | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :---: | :--- |
| **Kiểm tra độ dài mô tả** | Chuỗi < 20 ký tự | Báo lỗi: "Mô tả cần ít nhất 20 ký tự" | ✅ Đạt | Chặn submit rác |
| **Kiểm tra người tạo** | Để trống tên | Báo lỗi: "Vui lòng nhập tên của bạn" | ✅ Đạt | Bắt buộc để ghi log |
| **Đổi ngôn ngữ đầu ra** | Chọn nút "English" | SOP sinh ra bằng Tiếng Anh | ✅ Đạt | Claude dịch/viết tốt |
| **Demo Mode Fallback** | Không có API Key | Trả về SOP mẫu chuẩn | ✅ Đạt | Tiện lợi để trình chiếu |
| **Notion Failover** | Lỗi kết nối Notion | Trả về URL demo, không crash app | ✅ Đạt | UX mượt mà |
| **Sheets Failover** | Lỗi Google Sheets | Notion vẫn lưu, chỉ log lỗi lên console | ✅ Đạt | Lỗi Sheets không làm hỏng Notion |

---

## 3. Hướng Dẫn Tự Test Nhanh (Quick Verification Guide)

Nếu bạn muốn trình diễn trực tiếp (Live Demo) chức năng này:

1. **Khởi động server:**
   ```bash
   npm run dev
   ```
2. Mở trình duyệt tại: `http://localhost:3000`
3. Nhấp chọn một **Gợi ý nhanh** (ví dụ: *Quy trình onboarding nhân viên mới*).
4. Điền tên của bạn vào ô **Người tạo**.
5. Nhấn **Tạo SOP với AI**.
6. Chỉnh sửa một vài bước để thể hiện tính năng chỉnh sửa linh hoạt.
7. Nhấn **Phê duyệt & Lưu vào Notion** để xem kết quả đồng bộ.
