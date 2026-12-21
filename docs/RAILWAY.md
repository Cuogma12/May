# Thử triển khai Railway

## Tài nguyên

- Project riêng tư: **May Music**, ID `2d8f331d-700a-4860-848e-ccedbb49ee52`.
- Environment: **production**, ID `177a792d-2ed6-4eae-b734-52455036952a`.
- Service: **may-music**, ID `20977304-3b39-407a-93e8-4733940ca7d7`.
- Dashboard: https://railway.com/project/2d8f331d-700a-4860-848e-ccedbb49ee52
- Domain: https://may-music-production.up.railway.app
- Nguồn GitHub `Cuogma12/May`, branch `main`, Dockerfile ở root. Watch patterns chỉ gồm `backend/**`, `frontend/**`, `Dockerfile`, `.dockerignore`, tránh build lại do chỉ sửa docs.

Tài khoản tại lúc tạo đang ở Trial, còn $5 credit, không có gói trả phí. Không tự nâng gói hoặc thêm thanh toán.

## Cấu hình

Cấu hình service qua Railway Dashboard/API, không có file Railway IaC đồng bộ đè lên. Health check `/api/health`, timeout 120 giây; `sleepApplication=true`; tối đa 1 vCPU và 0,5 GB bộ nhớ, restart ON_FAILURE tối đa hai lần. Mặc định Railway đặt bản thử này ở `iad`.

Các biến không bí mật: `PORT=8000`, `COOKIE_SECURE=true`, `MAY_CACHE_DIR=/tmp/may-audio`, `MAY_AUDIO_FORMAT=m4a`, `MAY_POT_PROVIDER_DIR=/opt/bgutil/server`, `MAY_YOUTUBE_PLAYER_CLIENTS=mweb,tv,web_safari`, `MAY_YOUTUBE_POT_POLICY=auto`, `MAY_YOUTUBE_COOKIE_FILE` trống.

`APP_PASSWORD`, `SESSION_SECRET` và `MAY_YOUTUBE_COOKIES_BASE64` đặt riêng trên service. Không ghi giá trị vào Git hoặc log; session secret mới, độc lập Render. Đã dùng cookie trong phép thử đầu, sau đó xóa giá trị biến cookie trên cấu hình hiện tại để thử anonymous. File cookie cục bộ vẫn bị Git bỏ qua và không nằm trong image. Không tạo database, volume, worker hoặc agent tính phí.

Cache audio tạm mất khi container bị thay thế. Playlist ở IndexedDB theo origin, độc lập với thư viện trên domain Render; dùng xuất/nhập JSON để chuyển nếu cần. Không thay cấu hình hoặc dừng các service Render trong phép thử này.

## Xác minh

Ngày 2026-12-21, cùng source `632f27d`:

- Deploy đầu `ba137483-d467-4ed3-8a44-2811d89865ca`: SUCCESS. Health 200, FFmpeg/Node có sẵn, đăng nhập app 200. Tìm kiếm bài Vũ hết thời gian chờ, trả 504.
- Bỏ qua tìm kiếm và chuẩn bị trực tiếp bài `n6Pnzi6r9NU`, có cookie + `web_safari`: POST prepare 202; GET status cuối cùng trả 502 `source_no_formats`. Log provider được nạp, yêu cầu và nhận token, không có dấu hiệu lỗi provider. Không lấy được file audio.
- Deploy thứ hai `04441b7f-09ef-446e-b372-8cfa09ed2f86`: SUCCESS. Cookie để trống, client `mweb,tv,web_safari`, token auto. POST prepare trả 202 trong khoảng 327 ms; kết quả cuối cùng vẫn 502, thông báo yêu cầu xác minh YouTube.
- Không có audio nên chưa kiểm tra được Range/phát/tua thật trên Railway. Chưa xác nhận PWA iPhone hoặc màn hình khóa với host này. Các test fixture của source không thay thế kết quả nguồn thật.
- Người dùng cho biết chỉ thấy Trial, không thấy cảnh báo Limited Trial. Chưa đủ bằng chứng để kết luận tình trạng xác minh tài khoản hoặc quy toàn bộ lỗi cho giới hạn Trial.
- Giữ app Trial ở chế độ ngủ khi không dùng, không nâng gói. Chưa khuyến nghị chuyển domain dùng hằng ngày từ Render sang Railway; đổi host trong phép thử này chưa giải quyết nguồn YouTube.

Tài liệu: [Dockerfiles](https://docs.railway.com/builds/dockerfiles), [Free/Trial](https://docs.railway.com/pricing/free-plan).
