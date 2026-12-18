# Thời gian chuẩn bị bài hát

## Thay đổi

- Bản MP3 + cookie + `fetch_pot=always` đầu tiên phát được trên Oregon nhưng lượt chuẩn bị chưa cache mất hơn một phút. Chưa tách thời gian từng bước nên không quy toàn bộ độ trễ cho encode hoặc token.
- Mặc định `MAY_AUDIO_FORMAT=m4a`, chọn `bestaudio[ext=m4a]/bestaudio/best`, extract sang M4A. yt-dlp giữ AAC bằng stream copy hoặc bỏ qua chuyển đổi khi file đã là AAC/M4A. Khi chỉ có codec khác vẫn cần chuyển đổi. Có thể quay về MP3 bằng biến môi trường, không sửa code.
- Mặc định `MAY_YOUTUBE_POT_POLICY=auto`, để yt-dlp yêu cầu token khi cần thay vì ép mọi lần. Vẫn giữ provider và cookie; không bảo đảm nguồn luôn cho truy cập.
- Cả MP3/M4A đều có MIME phù hợp, Content-Length, HEAD và byte ranges. Cache cũ được dùng lại. Việc dọn cache tính chung ngân sách hai định dạng.
- File tải nằm trong thư mục staging riêng. Chỉ publish bằng rename sau khi tiến trình hoàn tất và kích thước hợp lệ, tránh trả file M4A đang tải dở cho request đồng thời.
- Log `music_audio_ready format=... elapsed_s=...` chỉ chứa định dạng và thời gian bên trong slot tải, không gồm chờ hàng đợi. Không log URL nguồn, cookie hoặc raw stderr.

## Kiểm tra

32 test backend qua, gồm MP3 và M4A cho MIME/HEAD/Range, hai request cùng bài chỉ tải một lần, không publish file dở, dọn cache hỗn hợp và các kiểm tra bảo vệ cookie trước đó. Test tự động dùng fixture, không gọi YouTube.

Thử thật cần đo một bài chưa có cache trên cloud, sau đó phát và tua qua giao diện. Chưa ghi nhận kết quả tối ưu trước khi deploy. Đây vẫn là tải hoàn chỉnh trước khi phát; chưa triển khai streaming trong lúc tải.

Tài liệu: [yt-dlp format selection](https://github.com/yt-dlp/yt-dlp#format-selection), [Safari audio formats](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/Using_HTML5_Audio_Video/Device-SpecificConsiderations/Device-SpecificConsiderations.html).
