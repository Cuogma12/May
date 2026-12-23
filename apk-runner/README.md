# Mây Player

Player Android trên Windows với **thư viện game và màn hình chơi trong cùng cửa sổ**.
Android chạy nền, không mở điện thoại ảo Google và không yêu cầu chọn AVD/ADB trong luồng chơi.
Phần này độc lập với Mây Cinema và app nghe nhạc.

## Sử dụng

1. Nhấp đúp **`Run-APK-Runner.cmd`** ở root repo, hoặc chạy `npm run apk`.
2. Bấm **Cài APK**, chọn file game. Player tự chuẩn bị Android riêng, cài và mở game.
3. Lần sau bấm **Chơi** trong thư viện. Tìm game theo tên; menu **⋯** cho phép đổi tên hoặc gỡ game.

Thanh bên trong màn hình chơi có Quay lại, Thư viện, Toàn màn hình (F11), Chụp ảnh và Dừng game.
Chuột tương ứng thao tác chạm; bàn phím hoạt động theo hỗ trợ của game. **Chưa có trình gán phím
thành vị trí chạm như BlueStacks**, macro, nhiều phiên hoặc tính năng tương đương toàn bộ BlueStacks.
Về thư viện sẽ dừng truyền hình/âm thanh; Android và game có thể vẫn chạy nền.
**Tắt Android nền** hoặc đóng player để giải phóng tài nguyên. Dữ liệu game được giữ cho lần sau.

## Máy hiện tại và lần chạy đầu

- Windows 11, Python 3.11+ có Tkinter. Giao diện không cần thư viện Python bên ngoài.
- Máy phát triển đã có Android SDK, Emulator và image Android 15 x86_64. Player tự nhận SDK,
  tạo **Android riêng tên MayPlayer**, không dùng/sửa các AVD đã có của bạn.
- Lần đầu cần mạng để tải **scrcpy 3.3.4 từ Genymobile**, kiểm tra SHA-256 đã ghim trước khi giải nén.
  scrcpy cung cấp truyền hình, âm thanh và nhập liệu; cửa sổ của nó được nhúng vào player bằng Win32.
- Lần khởi động Android đầu tiên có thể mất vài phút. SDK vẫn cần ảo hóa SVM / hypervisor phù hợp.
  Player không tự thay đổi BIOS, Hyper-V hoặc tính năng bảo mật Windows.
- Vào **Cài đặt** để chỉnh RAM/CPU, áp dụng sau khi đóng và mở lại player.
  Với RAM máy 16 GB có thể bắt đầu 2048–4096 MB, 2–4 nhân. Android có thể tăng RAM lên mức tối thiểu của image.

Đây là giao diện player dựa trên Android Emulator nền, không phải engine Android tự viết hoặc bộ cài
Android hoàn chỉnh. **Máy khác vẫn cần Android SDK + Emulator + một system image x86_64 API 26+**;
nếu không tự tìm thấy, chọn thư mục SDK trong Cài đặt. Không cần tạo AVD thủ công.
Khả năng chạy APK ARM và các bản Ngọc Rồng mod phụ thuộc system image/ABI, phiên bản Android và APK.
Chưa có APK thật của người dùng để kiểm tra đăng nhập hoặc chơi game.

## Dữ liệu

- Cấu hình, tên game và thành phần hiển thị: `%LOCALAPPDATA%/MayApkRunner/`.
- Android riêng mặc định ở `MayApkRunner/android/`. Nếu ổ này thiếu khoảng 8 GB và máy có
  `ANDROID_AVD_HOME` trên ổ còn trống, player dùng thư mục con riêng `MayPlayerData/android/` tại đó.
- Vị trí đã chọn được giữ trong `android-location.json`; không tự di chuyển dữ liệu game đã cài.
- Không copy APK, tài khoản hoặc dữ liệu Android vào repo. Player không gửi APK đến dịch vụ AI/phân tích.
  APK vẫn kết nối mạng theo hành vi của game.
- Chỉ một cửa sổ player được dùng Android riêng tại một thời điểm. Không tắt ADB server hoặc Android của app khác.

## Lỗi thường gặp

| Lỗi | Cách xử lý |
| --- | --- |
| Thiếu bộ máy Android | Chọn thư mục SDK trong Cài đặt; cài Emulator, Platform Tools và system image bằng SDK Manager. |
| Thiếu dung lượng | Android cần vài GB dữ liệu riêng; kiểm tra ổ chứa Android. Không xóa dữ liệu game để xử lý tự động. |
| Sai SHA-256 / tải hiển thị lỗi | Kiểm tra mạng rồi thử lại. Gói sai checksum không được chạy. |
| `INSTALL_FAILED_NO_MATCHING_ABIS` | APK và kiến trúc Android không khớp. Cần image có hỗ trợ ABI của APK. |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | APK khác chữ ký với app đã cài. Gỡ app cũ sẽ xóa dữ liệu và cần bạn xác nhận. |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | Bản APK thấp hơn bản đã cài. Player không tự ép hạ phiên bản. |
| `INSTALL_FAILED_MISSING_SPLIT` | Thiếu split APK; hiện chỉ hỗ trợ APK đơn hoàn chỉnh, chưa hỗ trợ XAPK/APKS. |
| Cài thành công nhưng game văng | Kiểm tra bản game, phiên bản Android, ABI hoặc Google Play Services. Lệnh mở thành công không chứng minh game hoạt động. |

## Kiểm tra phát triển

```powershell
npm run apk:test
python -X utf8 apk-runner/tests/player_smoke.py
python -m compileall -q apk-runner
```

Unit test dùng fixture, không cần Android hoặc mạng. Smoke test Tk dùng một desktop Windows riêng,
**không kích hoạt desktop và không chuyển focus**. Lệnh sau kiểm tra tích hợp thật, cần SDK đã cài;
sẽ khởi động Android riêng ở chế độ headless, kiểm tra cửa sổ nhúng rồi tắt:

```powershell
python -X utf8 apk-runner/tests/player_smoke.py --integration
```

Nguồn: [ADB](https://developer.android.com/tools/adb),
[Android Emulator headless](https://developer.android.com/studio/run/emulator-commandline),
[scrcpy và checksum bản Windows](https://github.com/Genymobile/scrcpy/blob/v3.3.4/doc/windows.md).
