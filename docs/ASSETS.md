# Asset và giao diện

- Giao diện dựa trên HTML ba màn Trang chủ/Tìm kiếm/Đang phát do người dùng cung cấp trong cuộc trò chuyện. Source đã chuyển thành React components và CSS tokens, không dùng Tailwind CDN runtime.
- Các URL ảnh Google trong HTML tham chiếu hiện chuyển sang trang đăng nhập. Không đưa HTML phản hồi đó vào build. Ảnh minh họa playlist trống được thay bằng ảnh Unsplash bên dưới.
- Artwork của bài nhạc lấy URL `https://i.ytimg.com/vi/{id}/hqdefault.jpg`, không lưu file nhạc hay thumbnail bài vào Git.
- `frontend/public/icon.svg` là vector tạo cho Mây; `apple-touch-icon.png` là bản raster từ vector này.
- Icon UI: `lucide-react` (ISC).
- Font: Be Vietnam Pro từ Google Fonts (SIL Open Font License), có system fallback.

Ảnh bìa placeholder tải từ Unsplash, chỉ mang tính minh họa playlist trống, không đại diện album thật:

| File | Nguồn |
| --- | --- |
| `cover-0.jpg` | https://images.unsplash.com/photo-1519501025264-65ba15a82390 |
| `cover-1.jpg` | https://images.unsplash.com/photo-1519608487953-e999c86e7455 |
| `cover-2.jpg` | https://images.unsplash.com/photo-1472396961693-142e6e269027 |
| `cover-3.jpg` | https://images.unsplash.com/photo-1475924156734-496f6cac6ec1 |

Khi có bài trong playlist: dùng artwork bài đầu hoặc collage bốn bài đầu. Bản build không cần tải ảnh placeholder từ Google hoặc Unsplash lúc chạy.
