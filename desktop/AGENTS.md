# Mây Cinema

- App desktop nằm riêng trong `desktop/`; không deploy lên các dịch vụ nghe nhạc cũ.
- Dùng `uv` với Python 3.12. Chạy kiểm tra Qt bằng `QT_QPA_PLATFORM=offscreen`.
- Common nằm trong `core/`; xử lý phim trong `pipeline.py`; giao diện không chạy AI/FFmpeg trên UI thread.
- Model được tải từ nguồn công khai vào thư mục dữ liệu người dùng; không đưa model, phim, giọng đọc, phụ đề cá nhân vào Git.
- Không ghi đè phim nguồn hoặc kết quả đã tồn tại. Xuất vào thư mục dự án mới.
- Hủy job phải kết thúc tiến trình con, giữ lại phụ đề đã tạo và không công bố file xuất dở dang.
- TTS là giọng tổng hợp có sẵn, không phải clone giọng diễn viên.
