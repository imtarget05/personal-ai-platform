# Tech News Crawler

Workflow local thu thập tin công nghệ từ RSS, tải ảnh đại diện, chống trùng và lưu vào SQLite. Dashboard chỉ lắng nghe tại `127.0.0.1`, vì vậy dữ liệu không tự phơi ra mạng LAN hoặc Internet.

Cấu hình mẫu đã bật 10 website: VnExpress, Tuổi Trẻ, VietnamNet, GenK, Dân Trí, Znews, VTC News, TechCrunch, Ars Technica và The Verge.

## Kiến trúc

```text
Windows Task Scheduler (08:00, chạy bù khi máy vừa bật)
                         |
                         v
RSS sources -> retry -> parse/normalize -> deduplicate -> SQLite
                                        |                 |
                                        v                 v
                                  data/images/       Flask dashboard
```

Các quyết định chính:

- **RSS trước HTML scraping:** bền hơn khi báo đổi giao diện, tải nhẹ và thường là kênh phân phối chính thức.
- **SQLite + WAL:** một file DB, không cần cài server; dashboard vẫn đọc được khi crawler đang ghi.
- **Windows Task Scheduler:** không cần giữ Python scheduler chạy liên tục. `StartWhenAvailable` sẽ chạy bù nếu máy tắt lúc 08:00 và bật lại sau đó.
- **Múi giờ rõ ràng:** lịch chạy dùng giờ Windows local; dashboard đổi timestamp RSS sang `Asia/Ho_Chi_Minh`.
- **Cô lập lỗi theo nguồn:** một RSS lỗi không chặn các nguồn còn lại.
- **Ảnh local:** chỉ nhận JPEG, PNG, WebP, GIF; tối đa 8 MB; tên file là hash nên không có path traversal.

## Cài đặt trên Windows

Yêu cầu Python 3.10 trở lên. Trong PowerShell tại thư mục project:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup.ps1
```

Chạy thử ngay, không chờ 08:00:

```powershell
.\.venv\Scripts\python.exe -m technews crawl
.\.venv\Scripts\python.exe -m technews stats
```

Mở dashboard bằng cách double-click `run_dashboard.cmd`, hoặc:

```powershell
.\.venv\Scripts\python.exe -m technews serve
```

Sau đó mở <http://127.0.0.1:5000>. Dừng bằng `Ctrl+C`.

## Tự động chạy lúc 08:00

Cài scheduled task cho user Windows hiện tại, không cần quyền Administrator:

```powershell
.\scripts\install_task.ps1
```

Kiểm tra task ngay:

```powershell
Start-ScheduledTask -TaskName TechNewsCrawler0800
Start-Sleep -Seconds 10
Get-Content .\logs\task.log -Tail 50
```

Đổi giờ chạy:

```powershell
.\scripts\install_task.ps1 -At "07:30"
```

Gỡ task:

```powershell
.\scripts\uninstall_task.ps1
```

Task chạy khi user đang đăng nhập. Nếu laptop đang sleep, task chạy khi máy hoạt động lại; Windows không thể crawl khi máy tắt hoàn toàn.

## Thêm hoặc tắt nguồn

Sửa `config/sources.json`:

```json
{
  "name": "Ten nguon",
  "feed_url": "https://example.com/rss.xml",
  "enabled": true,
  "max_items": 30
}
```

Chỉ thêm RSS được website công bố và kiểm tra điều khoản sử dụng. Nếu URL nguồn thay đổi, job ghi lỗi rõ trong `logs/crawler.log` và bảng `crawl_runs`, còn các nguồn khác vẫn tiếp tục.

## Dữ liệu

- Database: `data/news.db`
- Ảnh: `data/images/`
- Log crawler: `logs/crawler.log`
- Log Task Scheduler: `logs/task.log`

Mở DB trực tiếp bằng [DB Browser for SQLite](https://sqlitebrowser.org/) nếu cần xem bảng hoặc chạy SQL. Với nhu cầu thường ngày, dashboard ít thao tác hơn.

Các bảng:

- `articles`: nguồn, URL, tiêu đề, mô tả, thời gian đăng, ảnh và thời gian thu thập.
- `crawl_runs`: trạng thái `success`/`partial`/`failed`, số nguồn lỗi, số bài mới và tóm tắt lỗi.

## Lệnh quản trị

```powershell
# Khởi tạo thư mục và schema
.\.venv\Scripts\python.exe -m technews init

# Crawl một lần
.\.venv\Scripts\python.exe -m technews crawl

# Thống kê nhanh
.\.venv\Scripts\python.exe -m technews stats

# Dashboard trên port khác
.\.venv\Scripts\python.exe -m technews serve --port 8080

# Chạy test
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

## Nâng cấp nên làm tiếp

1. **Thông báo lỗi:** gửi Telegram khi 2-3 lần chạy liên tiếp có trạng thái `failed`; tránh báo động vì một lỗi mạng thoáng qua.
2. **Sao lưu:** mỗi tuần copy `news.db` bằng SQLite backup API sang ổ khác và áp dụng retention, thay vì copy nóng tùy ý.
3. **Full-text search:** thêm SQLite FTS5 khi dữ liệu lên hàng chục nghìn bài.
4. **Tóm tắt AI:** chỉ tóm tắt bài mới, lưu `model`, `prompt_version`, chi phí và trạng thái; không gửi toàn bộ nội dung có bản quyền nếu điều khoản nguồn không cho phép.
5. **Quan sát hệ thống:** trang dashboard riêng cho tỷ lệ lỗi từng nguồn, thời gian crawl và dung lượng ảnh.
6. **Bảo mật dashboard:** nếu cần xem từ điện thoại ngoài máy local, dùng VPN như Tailscale hoặc reverse proxy có xác thực; không bind thẳng Flask ra `0.0.0.0` trên Internet.

## Tự động hóa với GitHub Pages & GitHub Actions

Dự án này đã được cấu hình để chạy tự động và lưu trữ miễn phí trên GitHub:

1. **GitHub Actions**: Tự động chạy crawler mỗi 6 giờ, cập nhật database `data/news.db` và xuất file `docs/data.json`.
2. **GitHub Pages**: Đọc từ thư mục `/docs` trên nhánh `main` để hiển thị giao diện đọc tin tức tương tác (tìm kiếm, lọc nguồn, phân trang chạy trên trình duyệt).

### Cách kích hoạt trên GitHub của bạn:

1. Đẩy mã nguồn lên GitHub repository của bạn:
   ```powershell
   git init
   git add .
   git commit -m "Initial commit with Tech News Crawler and GitHub Pages automation"
   git branch -M main
   git remote add origin https://github.com/imtarget05/News.git
   git push -u origin main
   ```
2. Trên trang GitHub repository (`https://github.com/imtarget05/News`):
   - Vào mục **Settings** -> **Pages**.
   - Tại **Build and deployment** -> **Source**, chọn **Deploy from a branch**.
   - Tại **Branch**, chọn **main** và thư mục là `/docs`. Nhấn **Save**.
3. Cho phép workflow tự động commit:
   - Vào mục **Settings** -> **Actions** -> **General**.
   - Cuộn xuống phần **Workflow permissions**, chọn **Read and write permissions**.
   - Nhấn **Save**.
4. Chạy thử thủ công:
   - Vào tab **Actions** -> chọn **Crawl and Deploy Static Site** -> nhấn **Run workflow**.

Sau khi chạy xong, website cá nhân của bạn sẽ hoạt động tại: `https://imtarget05.github.io/News/`

## Lưu ý pháp lý và vận hành

RSS không đồng nghĩa với quyền tái xuất bản vô hạn. Hãy giữ tiêu đề, mô tả ngắn, ảnh đại diện và link về bài gốc; tuân thủ điều khoản, bản quyền, robots.txt và tốc độ truy cập của từng nguồn. Không dùng crawler để vượt đăng nhập, paywall, CAPTCHA hoặc biện pháp chống bot.

