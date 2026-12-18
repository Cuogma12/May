# Thử cookie YouTube trên Render

Đây là phép thử sau khi PO Token vẫn trả lỗi xác minh trên Oregon. Chưa xác nhận phát được trên cloud. Cookie không bảo đảm xử lý chặn IP; dùng tài khoản với yt-dlp có nguy cơ khóa tạm thời hoặc vĩnh viễn. Chỉ dùng tài khoản phụ do chính bạn quản lý, không dùng tài khoản chính.

## Xuất cookie trên máy cá nhân

1. Dùng Chrome trên máy tính. Chọn extension xuất Netscape cookie theo liên kết **Get cookies.txt LOCALLY** trong [FAQ chính thức của yt-dlp](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp). Cấp quyền chạy trong cửa sổ ẩn danh khi xuất; tránh nhầm extension khác tên gần giống.
2. Mở một cửa sổ ẩn danh mới, đăng nhập tài khoản phụ tại YouTube.
3. Trong chính tab đó, mở `https://www.youtube.com/robots.txt`, giữ đây là tab ẩn danh duy nhất.
4. Xuất cookie của **youtube.com** dạng Netscape bằng extension, rồi đóng toàn bộ cửa sổ ẩn danh đó. Không mở lại phiên này. Không xuất toàn bộ cookie của mọi website.
5. Giữ file ngoài repo. Không gửi cookie vào chat, ảnh chụp, ticket hoặc Git. Có thể tắt quyền ẩn danh/gỡ extension sau khi xuất.

Cookie là thông tin đăng nhập. Hướng dẫn xuất và giới hạn theo [yt-dlp Extractors](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies). Khi ngừng thử, xóa secret trên Render, xóa bản xuất và thu hồi phiên tài khoản tương ứng trong Google Account.

## Truyền bằng biến môi trường bí mật

Khi công cụ triển khai không có chức năng tạo Secret File, có thể truyền nội dung Netscape qua `MAY_YOUTUBE_COOKIES_BASE64`. Đây là base64 của toàn bộ file, **không phải mã hóa bảo mật**, cần giữ bí mật tương đương cookie gốc. Để `MAY_YOUTUBE_COOKIE_FILE` trống khi dùng cách này; nếu cả hai có giá trị backend từ chối cấu hình.

Không in giá trị ra terminal/chat hoặc lưu trong Git. Backend giải mã trong thư mục tạm có quyền hạn chế rồi dùng cùng bước lọc/kiểm tra như secret file. Xóa giá trị trên Render khi ngừng dùng. Cấu hình nằm trên service qua Render Dashboard/API, không khai báo giá trị bí mật trong Blueprint.

## Thêm vào service thử nghiệm bằng Secret File (cách khác)

Service thử nghiệm: **may-music-oregon-test**. Dùng [Environment của service Oregon](https://dashboard.render.com/web/srv-dcif3d5bedkc73elsnr0/env), không sửa service chính Singapore. Cách Secret File bên dưới là phương án khác; phép thử thành công hiện dùng biến môi trường base64.

1. Trong **Secret Files**, chọn **Add file**.
2. File name: `youtube-cookies.txt`.
3. Dán nội dung file vừa xuất vào **Contents**, chọn **Done**, rồi **Save only** nếu có lựa chọn. Không cần gửi nội dung cho người hỗ trợ.
4. Báo đã thêm xong để tiếp tục resume, build bản code mới và thử một bài trước. Lưu secret hoặc HTTP health 200 chưa phải bằng chứng phát được nhạc.

Cấu hình cho phép thử (lưu không deploy khi chưa có cookie):

```dotenv
MAY_YOUTUBE_COOKIE_FILE=/etc/secrets/youtube-cookies.txt
MAY_POT_PROVIDER_DIR=/opt/bgutil/server
MAY_YOUTUBE_PLAYER_CLIENTS=web_safari
```

Đường dẫn secret theo [Render Secret Files](https://render.com/docs/configure-environment-variables#secret-files). Docker user thuộc group 1000 để đọc secret theo [Render Docker Secrets](https://render.com/docs/docker-secrets#accessing-secret-files-at-runtime). Không đọc secret trong Docker build hoặc đưa nó vào image.

## Cách backend sử dụng

- Cookie chỉ áp dụng cho tải audio, không cho tìm kiếm flat hoặc frontend. Không có API upload/read cookie.
- Mỗi lượt tải tạo thư mục tạm riêng, kiểm tra file Netscape tối đa 1 MiB, chỉ sao chép cookie của youtube.com và các subdomain. File tạm được tạo với quyền 0600 trên Linux.
- yt-dlp được phép ghi lại bản sao tạm; file secret gốc giữ nguyên. Thư mục tạm được xóa khi thành công, lỗi hoặc hủy tác vụ bình thường. Không cam kết xóa khi tiến trình/container bị kill đột ngột; filesystem tạm biến mất khi container bị thay thế.
- Thiếu/hỏng secret trả lỗi cấu hình 503 chung, không trả đường dẫn hoặc nội dung cookie. Không ghi cookie/raw stderr ra log.
- Bỏ trống `MAY_YOUTUBE_COOKIE_FILE` để tắt. Playlist và session mở app độc lập với cookie YouTube.

## Kiểm tra

30 test backend đã qua trên máy phát triển, gồm cookie giả: bản sao không chứa cookie website khác, file gốc giữ nguyên, xóa bản tạm sau thành công/lỗi/hủy, cấu hình thiếu/hỏng bị từ chối và không đưa nội dung ra thông báo/log/warning. Kiểm tra thêm nguồn base64, giới hạn kích thước, lỗi hai nguồn cùng bật và che giá trị trong repr cấu hình. Không sử dụng tài khoản thật trong test tự động.

## Kết quả Render ngày 2026-12-18

- Người dùng cho phép chuyển file cookie cục bộ của họ vào cấu hình service Oregon. File gốc nằm trong danh sách Git bỏ qua cục bộ; không đưa giá trị vào repo/chat/log. Không cần người dùng tự dán Secret File.
- Bản `bc88318`, deploy `dep-dcift7mgekts73etmm3g`: dùng biến môi trường cookie base64, PO Token script và client `web_safari`. Cấu hình file-path để trống. Không thay cấu hình service chính Singapore.
- Health 200, đăng nhập app thành công, tìm kiếm Vũ trả 11 kết quả.
- Bài `n6Pnzi6r9NU`: audio MP3 3.262.780 byte, request Range trả 206; Range ở giữa file trả đúng 512 byte.
- Chrome headless phát thật thành công, thời lượng 342,84263 giây; tua bằng slider giao diện tới giây 171 và tiếp tục phát.
- Giữ service Oregon hoạt động tại https://may-music-oregon-test.onrender.com để người dùng kiểm tra. URL khác service chính nên IndexedDB/playlist của hai origin độc lập.
- Đây là bằng chứng một bài phát/tua được trên Oregon ở thời điểm thử, không chứng minh mọi bài, độ ổn định lâu dài hoặc iPhone Safari phát nền/khóa màn hình. Lượt chuẩn bị audio đầu tiên mất hơn một phút; bài đã cache phát nhanh hơn. Cookie có thể hết hiệu lực hoặc bị thu hồi.
