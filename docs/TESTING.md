# Kiểm thử Mây

## Kiểm tra tự động

- Backend: 19 ca — session/cookie, rate limit, lọc/cache search, lỗi nguồn, HEAD/Range/suffix range/416, static path, đồng bộ download, cleanup và retry, giới hạn cache, ẩn stderr, timeout process, phân biệt lỗi upstream mà không lộ thông tin nhạy cảm, cấu hình PO Token tắt/bật và log chẩn đoán an toàn.
- FE unit: 7 ca — cuối hàng chờ, repeat-one/all, shuffle, xóa item hàng chờ, import an toàn và Unicode, format thời gian.
- E2E Chrome headless mobile: 3 ca — tạo playlist/tìm/thêm bài/yêu thích/reload, một audio element xuyên navigation + tua + auto-next, lỗi nguồn + retry UI + không tràn ngang.
- `npm run build`: TypeScript và production build.

E2E dùng âm thanh WAV fixture 4 giây và mock HTTP; không phải bằng chứng về độ ổn định nguồn YouTube hoặc phát nền iOS.

## Kiểm tra nguồn thật trong session phát triển

- yt-dlp trả kết quả truy vấn Vũ/Bước Qua Mùa Cô Đơn.
- Backend tìm được 9 kết quả hợp lệ cho truy vấn mẫu.
- Đã lấy MP3 thực tế, request `Range: bytes=0-1023` trả `206`, `audio/mpeg`, `Content-Range` đúng và 1.024 byte.
- Tìm + lần tải/chuyển bài mẫu chưa cache mất khoảng 16 giây ở máy local trong lần đo này; không phải SLA.
- Đã phát MP3 thật trên Chrome headless: audio ở trạng thái playing, duration khoảng 342,8 giây, currentTime tăng. Kiểm tra UI mobile/desktop không có JavaScript exception hoặc tràn ngang trong các màn đã chụp.
- Docker build trên Render đã thành công và service đã live; daemon local không chạy nên không build Docker local.

## Kiểm tra Render sau deploy

- HTTPS `/api/health` trả 200; FFmpeg và Node đều sẵn sàng.
- Search không đăng nhập trả 401; đăng nhập bằng mật khẩu service trả 200.
- Tìm kiếm từ Render trả 11 kết quả hợp lệ trong lần thử.
- UI mobile 393×852 không có JavaScript exception hoặc tràn ngang trong phiên kiểm tra.
- Request audio mẫu đầu tiên trả 502 từ nguồn. Chưa xác nhận phát nhạc thành công trên Render và chưa xác định chính xác cơ chế upstream từ chối ở bản deploy đầu.

## Thử đổi vùng Render sang Oregon

Đã tạo một service Free độc lập tại Oregon từ commit `02b677b`, cùng Docker image configuration và chính sách xác thực. Build/deploy live, health check, FFmpeg/Node, đăng nhập và search đều hoạt động.

| Truy vấn | Video ID đã thử | Kết quả audio |
| --- | --- | --- |
| Vũ — Bước Qua Mùa Cô Đơn | `n6Pnzi6r9NU` | 502, `source_bot_verification` |
| Sơn Tùng — Lạc Trôi | `Llw9Q6akRo4` | 502, `source_bot_verification` |
| Đen — Lối Nhỏ | `KKc_RMln5UY` | 502, `source_bot_verification` |

Kết quả: **0/3** lấy được audio. Chưa thể kiểm tra phát/tua trên Oregon do nguồn yêu cầu xác minh bot ngay ở bước lấy âm thanh. Đổi từ Singapore sang Oregon chưa giải quyết được lỗi trong phép thử này; không suy rộng rằng mọi cloud hoặc mọi IP đều sẽ thất bại.

Service Oregon thử nghiệm đã tạm dừng để không tiếp tục dùng quota. Công cụ Render hiện không cung cấp thao tác xóa service; đây là tạm dừng, chưa phải xóa. Service chính Singapore vẫn giữ nguyên.

## Thử PO Token trên Oregon

- Provider 2.0.2 và script Node biên dịch/chạy được trên native và trong image Docker. Health check xác nhận cấu hình bật trên service thử.
- `mweb` + PO Token: 0/3 bài mẫu lấy được âm thanh; đều bị yêu cầu xác minh bot dù đã nạp và gọi provider.
- Client dự phòng `mweb,tv,web_safari`: 0/1 bài mẫu. Log xác nhận có token được nhận ở ít nhất một bước, đồng thời có lỗi tạo token ở bước khác; kết quả cuối vẫn là xác minh bot.
- Không thể test phát/tua do chưa có audio. Đã tạm dừng lại service thử, giữ cấu hình PO Token tắt trên app chính.
- Chi tiết và giới hạn diễn giải log: [PO_TOKEN.md](PO_TOKEN.md).

## Bắt buộc thử trên iPhone thật

1. Mở Safari, tìm một bài, chạm phát. Xác nhận âm thanh thực, không chỉ icon đổi trạng thái.
2. Mở/đóng player, chuyển Home/Search/Library, xác nhận bài không bị ngắt.
3. Tua tới giữa bài và gần cuối. Kiểm tra thời gian/âm thanh đồng bộ.
4. Khóa màn hình ít nhất 5 phút, kiểm tra có tiếp tục phát và có metadata/controls.
5. Xếp ít nhất ba bài. Khóa màn hình và để bài đầu kết thúc tự nhiên, không chạm màn hình; kiểm tra tự chuyển bài 2 và 3.
6. Thử pause/play/next từ Lock Screen, Control Center và tai nghe Bluetooth.
7. Thử Safari tab và app được thêm bằng Share → Add to Home Screen trên HTTPS.
8. Chuyển Wi-Fi/di động, mất mạng rồi thử lại, bài không lấy được và Render cold start.
9. Tạo playlist, thêm/bỏ bài, đổi tên/xóa; tắt/mở lại app. Xuất và import bản sao, xác nhận trước khi ghi đè.
10. Thử chữ lớn, màn hình nhỏ, xoay ngang, mở bàn phím tìm kiếm; nút không bị safe area che.

Chưa có iPhone thật trong môi trường này: các ca khóa màn hình/auto-next/Bluetooth vẫn **chưa xác nhận**. Nếu hệ điều hành dừng JavaScript, có thể tiếp tục nghe bài hiện tại nhưng không đổi được bài tiếp; cần ghi rõ kết quả riêng cho từng phiên bản iOS.
