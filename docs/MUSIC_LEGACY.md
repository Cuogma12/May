# Mây

Web app nghe nhạc cá nhân cho iPhone Safari. React + TypeScript + Vite và Python + FastAPI chung repository; khi build, FastAPI phục vụ cả giao diện và API trên một domain.

## Chạy local

Cần Node.js **22.12+** (hoặc Node 24 LTS), `npm`, Python **3.12+**, [uv](https://docs.astral.sh/uv/getting-started/installation/) và **FFmpeg/ffprobe** có trong PATH. Máy phát triển hiện đã có các công cụ này.

```powershell
npm run setup
npm run dev
```

- Giao diện: `http://localhost:5173`
- API: `http://localhost:8000/api/health`
- iPhone cùng Wi-Fi: mở `http://<IP-LAN-của-máy>:5173`. Máy tính phải đang chạy; Windows Firewall cần cho phép truy cập mạng riêng.
- Vite proxy `/api` sang FastAPI, không cần cấu hình CORS.
- Trên Windows, backend dev không bật auto-reload vì event loop của chế độ reload không hỗ trợ subprocess yt-dlp/FFmpeg. Sau khi sửa Python, khởi động lại `npm run dev`. FE vẫn có HMR.
- HTTPS trên môi trường deploy là cách kiểm tra Safari/PWA đầy đủ; HTTP qua LAN chỉ là bản thử, một số API hệ thống có thể không khả dụng.

Chạy bản build bằng một server:

```powershell
npm run build
npm start
```

Mở `http://localhost:8000`.

## Đã có

- Common: design tokens, button/input, icon button, artwork có fallback, dialog có quản lý focus, loading, empty state, toast, API client, validation và lưu trữ.
- Layout mobile/desktop, điều hướng, mini player và trình phát đầy đủ theo HTML tham chiếu.
- Tìm kiếm YouTube theo bài/nghệ sĩ, hủy kết quả cũ khi đổi truy vấn, hiển thị lỗi và thử lại.
- Một audio element dùng xuyên các màn; phát/tạm dừng, tua, trước/sau, shuffle, repeat, hàng chờ.
- Media Session: tên bài, ảnh, điều khiển hệ thống khi trình duyệt hỗ trợ; tải trước bài kế tiếp.
- Playlist: tạo/đổi tên/xóa, thêm/bỏ bài; yêu thích và nghe gần đây.
- IndexedDB lưu thư viện và phiên nghe; reload khôi phục bài/vị trí ở trạng thái dừng.
- Xuất/khôi phục thư viện JSON, xác nhận trước khi thay dữ liệu hiện tại.
- Mật khẩu riêng tùy chọn, cookie HttpOnly, giới hạn request và thời gian xử lý nguồn.
- Dockerfile và Render Blueprint cho một dịch vụ; manifest và icon để thêm lên màn hình chính.

## Cấu trúc

```text
frontend/src/
  shared/             # UI, tokens, API client, types, storage, helpers
  app/                # Providers, layout, session gate, dialogs
  modules/
    home/
    search/
    library/
    player/
backend/app/
  core/               # Config, errors, access control
  shared/             # Subprocess runner có timeout và cleanup
  modules/music.py    # Search, chuẩn hóa bài, download/cache
  main.py             # API và static frontend
docs/                  # Kiến trúc, triển khai, kiểm thử
tools/                 # Chạy dev, kiểm tra UI headless
```

## Cấu hình

Copy `.env.example` thành `.env` nếu cần đặt mật khẩu local. Backend tự đọc `.env` ở root; file này bị Git ignore.

| Biến | Ý nghĩa |
| --- | --- |
| `APP_PASSWORD` | Mật khẩu mở API, để trống chỉ phù hợp local; đặt trước khi đưa app ra Internet |
| `SESSION_SECRET` | Chuỗi ngẫu nhiên dài dùng ký cookie; giữ cố định khi deploy |
| `COOKIE_SECURE` | `true` với HTTPS production, `false` với HTTP local |
| `MAY_CACHE_DIR` | Thư mục cache âm thanh, mặc định `.cache/audio` theo working directory |
| `MAY_POT_PROVIDER_DIR` | Tùy chọn thử PO Token, Docker dùng `/opt/bgutil/server`; để trống để tắt |
| `MAY_YOUTUBE_PLAYER_CLIENTS` | Client thử nghiệm khi bật PO Token, mặc định `mweb` |
| `MAY_YOUTUBE_POT_POLICY` | `auto` chỉ yêu cầu token khi cần, `always` để chẩn đoán |
| `MAY_AUDIO_FORMAT` | `m4a` mặc định ưu tiên nguồn AAC/M4A, giữ được codec để tránh encode lại; `mp3` để quay về cách cũ |
| `MAY_YOUTUBE_COOKIE_FILE` | Đường dẫn secret file cookie YouTube dạng Netscape, mặc định không dùng; xem [hướng dẫn](docs/YOUTUBE_COOKIES.md) |
| `MAY_YOUTUBE_COOKIES_BASE64` | Nguồn cookie thay thế qua biến môi trường bí mật, không dùng đồng thời với đường dẫn file |

Không có tài khoản người dùng hay đồng bộ đám mây. Mỗi trình duyệt có thư viện riêng. Xóa website data có thể mất playlist; có chức năng xuất JSON để sao lưu.

## Kiểm tra

```powershell
npm test
npm --prefix frontend run test:e2e
npm run build
```

E2E dùng Chrome đã cài, chạy headless, mock nguồn nhạc và dùng WAV fixture. Không tải nhạc thật trong CI. Có thể cài Chrome hoặc chỉnh Playwright channel phù hợp môi trường.

Kiểm tra UI + nguồn thật (tùy chọn, có dùng mạng): chạy bản build trên port 8000, sau đó `node tools/check-ui.mjs`. Script chụp hình headless và kiểm tra audio thật; không điều khiển desktop.

Xem [kịch bản kiểm thử](docs/TESTING.md), [kiến trúc](docs/ARCHITECTURE.md), [deploy Render](docs/DEPLOY.md).

Có [phép thử triển khai Railway](docs/RAILWAY.md) riêng để kiểm tra nguồn trên host khác; xem kết quả thực tế trong tài liệu trước khi chuyển link dùng hằng ngày.

Có [cấu hình PO Token thử nghiệm](docs/PO_TOKEN.md), mặc định chưa bật. Tích hợp provider không tự bảo đảm xử lý được việc YouTube từ chối IP cloud.

## Giới hạn bản đầu

- Backend vẫn cần tải xong file trước khi bắt đầu bài chưa cache. Ưu tiên nguồn AAC/M4A và tránh encode lại khi nguồn đã là AAC; nguồn khác có thể cần chuyển đổi. Cache tạm tối đa 256 MiB, bài tối đa 30 phút/48 MiB, một tiến trình tải/chuyển âm thanh tại một thời điểm. File chỉ xuất hiện trong cache sau khi tải/kiểm tra xong; MP3 cũ vẫn phát được.
- Nguồn YouTube không chính thức có thể đổi cơ chế hoặc chặn IP máy chủ; tìm thấy bài không đảm bảo luôn phát được. Không hỗ trợ live hoặc DRM. Cấu hình cookie + PO Token đã phát/tua được một bài trên Render Oregon; xem [kết quả và giới hạn](docs/YOUTUBE_COOKIES.md).
- Đã kiểm tra phát thật trên Chrome headless và byte ranges. **Khóa màn hình, tự chuyển bài khi khóa và Bluetooth trên iPhone thật chưa được xác nhận.** Media Session không tự bảo đảm phát nền.
- Render Free ngủ khi không có request và có giới hạn lưu lượng; cache mất khi restart. Đã Docker build/deploy lên [may-music.onrender.com](https://may-music.onrender.com), nhưng lượt lấy âm thanh mẫu đầu tiên trên cloud trả 502. Đăng nhập/search hoạt động; chưa xác nhận nghe được trên Render.
- Có thể thêm lên Home Screen nhưng chưa cache app/nhạc offline bằng service worker.

Ảnh bìa minh họa của playlist trống lấy từ Unsplash; khi thêm bài sẽ dùng thumbnail bài thật. Nguồn và vai trò của asset ghi ở [ASSETS.md](docs/ASSETS.md). Không đóng gói file nhạc trong repository.
