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

Lượt đo bản `d7cb4b6` trên Oregon với bài `n6Pnzi6r9NU`: chuẩn bị chưa cache **82,4 giây**, M4A 5.545.399 byte; Range, phát và tua thành công. Đổi AAC + token auto **chưa giảm đủ độ trễ**; vẫn có yêu cầu token. Không quảng cáo thay đổi này là phát tức thì.

Đây vẫn là tải hoàn chỉnh trước khi phát; chưa triển khai streaming trong lúc tải.

## Sửa luồng app từ màn hình chính

- Tải tối đa bốn đoạn âm thanh đồng thời với yt-dlp, thay vì một đoạn mỗi lượt; cần đo thật để biết mức cải thiện.
- POST prepare trả 202 ngay khi đã xếp job, GET status kiểm tra tiến độ mà không tạo job mới. Job dùng chung với stream và các request cùng bài. Khi lỗi, status trả thông báo đã lọc; chỉ một POST mới chủ động thử lại. Trạng thái lỗi giới hạn 40 bài.
- Frontend kiểm tra mỗi hai giây, có thời hạn chung; đổi bài/hủy/unmount thì hủy polling. Chỉ đặt URL media sau khi bài sẵn sàng, tránh để media loader chờ cả lượt tải chưa cache.
- Phần tử audio duy nhất được kích hoạt bằng WAV im lặng 50 ms ngay trong thao tác chạm đầu tiên. Không dùng vòng lặp im lặng để giữ app chạy nền. Nếu autoplay vẫn bị từ chối, hiện yêu cầu chạm Phát và dùng trực tiếp file đã sẵn sàng.
- Request âm thanh có `crossOrigin=use-credentials`; API vẫn dùng cookie cùng origin. Không đưa cookie YouTube vào trình duyệt.
- Search có deadline 45 giây phía server tính cả chờ slot và 50 giây phía frontend. Lỗi mạng hết thời gian chờ hiển thị thử lại, không quay vô hạn.
- Metadata, playbackState và vị trí được cập nhật theo sự kiện media và khi quay lại app; API tùy chọn không được làm hỏng phát nhạc nếu trình duyệt không hỗ trợ.
- Có nút hướng dẫn thêm vào màn hình chính, tự ẩn trong chế độ standalone. Giữ manifest standalone, thêm scope/id và tên app cho iOS. Không thêm service worker cache API hoặc nhạc.

Kiểm tra: 34 test backend, 9 unit test frontend, 6 test E2E Chromium và build đều qua. E2E kiểm tra chế độ standalone giả lập, chờ trạng thái sẵn sàng trước khi request audio, metadata đang phát và chạm lại sau NotAllowedError. Kiểm tra thêm lỗi prepare không bị sự kiện WAV kích hoạt xóa mất hoặc chuyển nhầm bài; không ghi tiến độ WAV đè lên vị trí nghe. Đây không phải bằng chứng đã sửa hoàn toàn lỗi Safari/PWA hoặc màn hình khóa trên iPhone thật.

Ngày 2026-12-21, deploy `3166c04` trên Oregon: health/login/search qua nhưng prepare bài Vũ trả 502 `source_bot_verification`; provider được nạp nhưng `pot_requested=False pot_retrieved=False pot_error=False`. Cookie cục bộ vẫn đọc hợp lệ và lấy được metadata/49 format trên máy phát triển; điều này không chứng minh phiên tài khoản được chấp nhận trên cloud. Chưa thể xác nhận phát thật với bản sửa ngày này; thử lại policy `always` một lần để đối chiếu.

Đối chiếu bản `ae524c0`, deploy `dep-dck8sj5bedkc739srb8g`, policy `always`: health/login/search qua; POST prepare được chấp nhận và GET status cuối cùng trả 502 `source_bot_verification`. Log `pot_provider_loaded=True pot_requested=True pot_retrieved=True pot_error=False`. Token được nhận vẫn không đủ để phát. Không có dữ liệu để kết luận mức giảm thời gian tải với bốn fragment hoặc xác nhận lỗi iPhone thật đã hết. Trả policy về `auto` sau đối chiếu; không thay cookie hoặc cấu hình service Singapore. Giữ app Oregon hoạt động để thử giao diện, không tuyên bố nguồn hiện ổn định.

Tài liệu: [yt-dlp format selection](https://github.com/yt-dlp/yt-dlp#format-selection), [Safari audio formats](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/Using_HTML5_Audio_Video/Device-SpecificConsiderations/Device-SpecificConsiderations.html).
