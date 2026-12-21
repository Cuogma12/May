# Kiến trúc Mây

## Thứ tự và ranh giới

1. Shared UI/tokens, API contract, storage, helpers.
2. Providers/layout dùng chung.
3. Player sống xuyên các màn.
4. Search, Library, Home sử dụng lại các phần trên.

React components chỉ gọi API thông qua `shared/api.ts`. Types `Track`, `Playlist`, `Library`, `Playback` nằm trong `shared/types.ts`. `LibraryProvider` điều phối cập nhật và xếp hàng ghi IndexedDB để tránh kết quả ghi cũ đè thay đổi mới. Dữ liệu import có kiểm tra cấu trúc, kích thước và URL artwork.

`PlayerProvider` giữ duy nhất một `<audio>` ngoài các màn. Gọi `play()` ngay trong thao tác người dùng trước khi chờ mạng để tương thích chính sách Safari. Bản lưu chỉ khôi phục trạng thái dừng; không tự phát lúc mở app. Dùng `ended` để chuyển bài, không dùng timer giả. Lưu tiến độ theo chu kỳ và khi pause/pagehide; việc đóng cưỡng bức Safari vẫn có thể mất vài giây cuối.

## Đường đi âm thanh

```mermaid
flowchart LR
    A[Search UI] --> B[GET /api/search]
    B --> C[yt-dlp search]
    P[PlayerProvider] --> Q[POST prepare + GET status]
    Q --> F{AAC/M4A hoặc MP3 đã cache?}
    F -->|Có| H[FileResponse + byte ranges]
    F -->|Chưa| G[yt-dlp + FFmpeg]
    G --> H
    P -->|Sau khi ready| D[Audio element]
    D --> E[GET /api/stream/id]
    E --> H
    H --> D
```

Backend tự xây URL YouTube từ video ID gồm đúng 11 ký tự; không nhận URL tùy ý để fetch. Subprocess sử dụng argv, không qua shell. Có timeout và dọn cả process tree khi hủy. Chỉ cho một download/transcode chạy đồng thời, tối đa bốn job chờ để tránh quá tải máy nhỏ. Các request cùng video ID dùng chung task. Hủy HTTP client không cắt download đang dùng chung; shutdown sẽ hủy các task còn lại.

Sau khi có file AAC/M4A hoặc MP3 hoàn chỉnh, FastAPI/Starlette trả `Content-Length`, `Accept-Ranges`, hỗ trợ GET/HEAD, partial/suffix ranges. Frontend chờ prepare/status bằng các request ngắn trước khi gắn URL media, không giữ media loader chờ tải chưa cache. Ưu tiên nguồn AAC để giảm encode lại. Không chuyển luồng âm thanh qua React hoặc JavaScript buffer.

Search cache tối đa 40 truy vấn, TTL 5 phút. Audio cache trên disk tối đa 256 MiB; prune file cũ khi có job mới hoặc startup. Không dùng disk này để lưu playlist.

Tải trước bài kế tiếp nhằm giảm khoảng chờ. Với shuffle, lựa chọn ngẫu nhiên lúc chuyển có thể khác bài được tải trước; đây chỉ là tối ưu. iOS có thể đình chỉ JS khi khóa màn hình, nên cần kiểm thử thật trước khi xác nhận auto-next.

## API

| Endpoint | Hành vi |
| --- | --- |
| `GET /api/health` | Health check, kiểm tra có FFmpeg và Node |
| `GET /api/session` | Cho biết có cần mật khẩu và cookie còn hợp lệ |
| `POST /api/session` | Nhận `{password}`, cấp cookie HttpOnly/SameSite=Strict |
| `GET /api/search?q=...` | 2–100 ký tự, tối đa 12 kết quả, bỏ live/bài quá dài |
| `POST /api/tracks/{id}/prepare` | 200 `{ready:true}` nếu có cache, 202 `{ready:false}` khi đã nhận job; chủ động thử lại sau lỗi |
| `GET /api/tracks/{id}/status` | `{ready:boolean}`, lỗi nguồn đã lọc hoặc 409 nếu không còn job/cache; không tạo job mới |
| `GET, HEAD /api/stream/{id}` | Audio AAC/M4A hoặc MP3, hỗ trợ byte ranges |

Service error có dạng `{ "error": { "message": "..." } }`; lỗi validation đầu vào dùng status 422 của FastAPI. Client có fallback cho lỗi không theo envelope. Giới hạn request theo địa chỉ peer và nhóm endpoint; không tin `X-Forwarded-For` do người gọi tự đặt. API không bật CORS vì production và Vite proxy đều cùng origin.

Cookie có thời hạn 30 ngày. Nếu không đặt `SESSION_SECRET`, một secret ngẫu nhiên theo process được tạo; restart sẽ hết session cũ. Một process Uvicorn là cấu hình hỗ trợ cho cache/limit/job coordination hiện tại. Muốn tăng nhiều worker hoặc nhiều instance cần shared queue và storage.
