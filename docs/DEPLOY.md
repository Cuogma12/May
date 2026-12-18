# Deploy một dịch vụ trên Render

Đã tạo service `may-music` trên Render Free, vùng Singapore, bằng Render MCP (direct creation).

- App: https://may-music.onrender.com
- Dashboard: https://dashboard.render.com/web/srv-dcieh1jl550s738mm78g
- Mật khẩu nằm trong biến `APP_PASSWORD` ở mục Environment. Không ghi giá trị vào Git, log hoặc tài liệu.
- `SESSION_SECRET` đã được cấu hình riêng, cookie Secure trên HTTPS.
- Docker build và health check đã qua. Kiểm tra public API bị chặn khi chưa đăng nhập, đăng nhập đúng hoạt động và search trả kết quả.
- Lượt lấy âm thanh YouTube thực tế đầu tiên từ Render trả `502`; chưa xác nhận nghe được trên cloud. Phát thật ở máy local đã qua. Không xem trạng thái deploy live là bằng chứng nguồn nhạc hoạt động.

Service hiện tạo trực tiếp, không do Blueprint quản lý. `render.yaml` bên dưới là cấu hình để tái tạo, không tạo Blueprint mới vào cùng service nếu chưa chủ động chọn cơ chế quản lý.

Render Free dùng để thử cá nhân; có cold start, quota băng thông và khả năng nguồn chặn IP cloud.

## Qua Render Blueprint

1. Kết nối repository `Cuogma12/May` với Render.
2. Chọn New Blueprint, dùng `render.yaml` ở root.
3. Điền `APP_PASSWORD` riêng. `SESSION_SECRET` được Render sinh; giữ nguyên để cookie không hết hiệu lực mỗi lần deploy.
4. Giữ `COOKIE_SECURE=true` trên HTTPS.
5. Deploy Docker. Mở domain được cấp, nhập mật khẩu, thử tìm và phát một bài.

Docker build React ở stage Node, cài backend bằng `uv.lock`, có FFmpeg và Node runtime cho yt-dlp. FastAPI phục vụ build React, API và audio cùng domain; không cần Cloudflare hoặc DB cho bản này. Render cung cấp `PORT`, image mặc định dùng port 8000 nếu không có biến này.

Playlist nằm trên thiết bị. Cache âm thanh trong `/tmp/may-audio` có thể mất sau restart; không gắn volume hoặc SQLite trên free service.

## Docker local

```powershell
docker build -t may-music .
docker run --rm -p 8000:8000 --env-file .env may-music
```

`.env` local để `COOKIE_SECURE=false` nếu mở bằng HTTP. Không đưa `.env` vào Git hoặc build context.

## Kiểm tra sau deploy

- `/api/health` trả 200, `ffmpeg` và `node` là true.
- Không có mật khẩu/cookie hợp lệ thì API search/stream bị từ chối.
- Tìm và phát thật được một bài; thử tua trước và lùi.
- Làm các ca iPhone trong `TESTING.md`, nhất là khóa màn hình hết một bài.
- Tạo playlist, reload, xác nhận còn dữ liệu; thử xuất bản sao.
- Nếu search được nhưng không phát được, phân biệt yt-dlp lỗi/chặn IP với lỗi UI; không cam kết cloud sẽ hoạt động giống máy local.

Nguồn vận hành: [Render Free](https://render.com/docs/free), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [EJS runtime](https://github.com/yt-dlp/yt-dlp/wiki/EJS). Kiểm tra lại quota và runtime khi deploy, không xem các gói miễn phí là không giới hạn.
