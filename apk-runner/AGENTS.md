# APK Runner

- Công cụ Windows riêng biệt; không phụ thuộc hoặc thay đổi Mây Cinema.
- Giao diện dùng Tkinter, Android chạy headless và scrcpy được nhúng vào player bằng Win32.
- Không đưa bước chọn AVD/ADB vào luồng chơi chính; không mở cửa sổ điện thoại Google.
- Không tự tải APK, giả lập hoặc thay đổi BIOS/Windows. scrcpy tải từ upstream đã ghim SHA-256.
- Chỉ quản lý Android riêng của Mây; không sửa/chạy/dừng AVD của dự án khác.
- Không mở GUI/giả lập lấy focus khi kiểm tra. Chạy `npm run apk:test` cho backend bằng fixture.
- APK, cấu hình cá nhân, dữ liệu Android và tài khoản không được lưu vào Git.
- Gọi tiến trình bằng danh sách đối số, không dùng shell. Mọi lệnh ADB thao tác app phải chỉ rõ thiết bị.
