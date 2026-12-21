# Mây

## Mây Cinema — phần phát triển hiện tại

- App desktop dịch file phim, tạo vietsub và thuyết minh nằm trong `desktop/`; đọc thêm `desktop/AGENTS.md`.
- Chạy `npm run desktop:test`, test Qt offscreen; không tự mở cửa sổ desktop lấy focus để kiểm tra.
- Tải model công khai vào dữ liệu người dùng, không gửi phim/thoại đến dịch vụ AI.
- Không deploy app desktop lên Render/Railway. Mã nghe nhạc được giữ riêng, tạm dừng phát triển.

## Ứng dụng nghe nhạc cũ

- FE và BE chung repo. Giữ các thành phần thật sự dùng lại trong `shared/` và hạ tầng trong `app/`, `core/` trước khi thêm module.
- Giao diện ưu tiên iPhone Safari; giữ theme tối và tím lavender theo design tokens.
- Player dùng một phần tử audio xuyên suốt. Không tạo player riêng cho từng màn.
- Không coi test Chromium hoặc WebKit desktop là bằng chứng đã chạy nền thành công trên iPhone thật.
- Playlist lưu ở IndexedDB; không đưa thư viện cá nhân, cache âm thanh, `.env`, cookie hoặc token vào Git.
- Chạy browser test headless, không mở cửa sổ lấy focus hoặc di chuyển con trỏ desktop.
- Mỗi thay đổi cần chạy kiểm tra phù hợp. Không test trực tiếp YouTube trong bộ test tự động; dùng fixture, và ghi riêng kết quả kiểm tra nguồn thật.
- Chưa có yêu cầu thì không deploy, tạo tài khoản dịch vụ hoặc thay đổi repository khác.
