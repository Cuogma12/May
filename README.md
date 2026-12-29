# Mây Cinema

**Nét Chiến** — game web vẽ quái và đối kháng vật lý nằm trong [`draw-brawl/`](draw-brawl/README.md), dùng giao diện cam / xanh chanh riêng. Mở `Run-NetChien.cmd` hoặc chạy `npm run game:setup` rồi `npm run game` tại root repo. Có đấu máy, hai người cùng bàn phím, lưu quái và xuất PNG. Chi tiết điều khiển/kiểm tra trong README của game.

**Mây Player** nằm riêng trong [`apk-runner/`](apk-runner/README.md): thư viện game, cài APK và chơi
trong cùng cửa sổ; Android chạy nền. Mở bằng `Run-APK-Runner.cmd` hoặc `npm run apk`.

App desktop mở file phim, tạo **phụ đề tiếng Việt và giọng thuyết minh**, chỉnh phụ đề, xem thử rồi xuất MP4. Phần phát triển mới nằm trong `desktop/`.

## Mở app trên Windows

Nhấp đúp **`Run-Cinema.cmd`** ở thư mục này. Lần đầu launcher cài thư viện bằng `uv`, sau đó mở app không kèm cửa sổ console.

Hoặc chạy từ terminal tại root repo:

```powershell
npm run desktop:setup
npm run desktop
```

Cần Windows 10/11, Python **3.12** (uv có thể tải nếu máy chưa có), [uv](https://docs.astral.sh/uv/getting-started/installation/), **FFmpeg/ffprobe** trong PATH. Các công cụ và thư viện đã được cài trên máy phát triển hiện tại.

## Cách dùng

Nếu một nhóm câu dịch lỗi, app thử lại rồi tách thử từng câu riêng. Câu vẫn lỗi được đánh dấu
`[Chưa dịch được câu này]` trong sub, giữ lời nguồn và mốc thời gian trong `translation-review.json`,
đồng thời bỏ đọc thuyết minh câu đó. Các câu sau tiếp tục chạy; báo cáo chất lượng liệt kê câu cần sửa.

### Nơi lưu model và dữ liệu xử lý

Mây đọc vị trí dữ liệu từ `%LOCALAPPDATA%\MayCinema\storage.json` (`root` là đường dẫn tuyệt đối).
Trên máy này đã chuyển sang `G:\MayCinema`: model trong `models`, file tạm trong `temp`, cache trong
`cache`, bản xuất mặc định trong `outputs`. Ổ C chỉ cần giữ file cấu hình trỏ đường dẫn nhỏ.
Launcher cũng đặt cache cài thư viện uv và log trong thư mục dữ liệu đã chọn.

Muốn chuyển model lần sau: **Tùy chọn nâng cao → Chuyển thư mục model…**, chọn thư mục đích trống.
App sao chép và kiểm tra nội dung từng file trước khi đổi cấu hình, rồi dọn bản model cũ.
Không thực hiện khi đang dịch video. Nút **Chọn thư mục lưu…** vẫn dùng riêng cho nơi lưu bản xuất.

1. **Mở phim** MP4/MKV/MOV/AVI/WebM. Để ngôn ngữ nguồn ở **Tự nhận diện**.
2. Giữ **Kèm thuyết minh** nếu muốn có giọng Việt, rồi bấm **Dịch & xuất phim tự động**.
3. Đợi hoàn tất → **Mở thư mục** để lấy `phim-vietsub.mp4`, `vietsub.srt` và `narration.wav`.

App dịch với ngữ cảnh, đọc bằng **một giọng Ngọc Huyền xuyên suốt**, căn thời gian và xuất phim;
không yêu cầu nhập tên nhân vật hay duyệt từng câu. Giọng dùng preset VieNeu-TTS v3 Turbo,
cùng engine ONNX/CPU với mẫu nghe thử số 02. Mặc định tắt phân biệt người nói để bỏ bước phân vai.
Nếu bật lại nhận người nói trong tùy chọn nâng cao, giọng đọc vẫn giữ Ngọc Huyền.
**Xem phụ đề** và **Tùy chọn nâng cao** dành cho khi muốn can thiệp.

Giọng Ngọc Huyền áp dụng cho video mới, từng tập Douyin và nút **Tạo thuyết minh** từ dự án/SRT.
Nếu không nạp được giọng, app giữ phụ đề và báo lỗi, không tự đổi sang giọng khác.
File `narration-settings.json` cạnh bản xuất ghi engine và giọng đã sử dụng. Video/giọng đã xuất trước đó được giữ nguyên.

Có sẵn phụ đề tiếng Việt? Mở phim → **Nhập SRT** → **Tạo thuyết minh**. Không cần nhận thoại/dịch lại.

### Tải và dịch nhiều tập Douyin

Bấm **Tải bộ Douyin…**, dán các link tập theo thứ tự (có thể dán cả đoạn chia sẻ), rồi **Đọc danh sách tập**.
Danh sách cho phép bỏ chọn và kéo đổi thứ tự. Bấm **Tải & dịch các tập đã chọn** để tải, dịch,
thuyết minh theo tùy chọn hiện tại và tự xuất MP4 từng tập. **Mở thư mục** mở thư mục cả bộ.

Mỗi tập có video gốc, dự án, SRT và MP4 riêng. Hàng đợi `hang-doi.json` ghi trạng thái từng tập;
nếu lỗi hoặc đóng app giữa chừng, chọn **Tiếp tục bộ đang dở…** và mở file đó. Các tập đã hoàn thành
được bỏ qua, video đã tải được dùng lại; tập đang dịch dở sẽ dịch lại vào phiên bản mới, giữ dự án cũ.
Một tập lỗi không ngăn các tập sau; app chỉ báo hoàn thành cả bộ khi mọi tập đã xuất được MP4.

Bộ tải dùng yt-dlp, hỗ trợ tùy chọn file cookies Netscape do người dùng chọn, không tự đọc cookie trình duyệt.
Trang tác giả/tìm kiếm không được tải hàng loạt. Link tuyển tập chỉ dùng được nếu yt-dlp đọc được danh sách;
link một tập chưa tự tìm các tập cùng bộ. Link mẫu Douyin thực tế bị bộ tải báo cần cookies;
chưa xác định do phiên truy cập hay giới hạn của bộ tải. Luồng mới được kiểm tra bằng dữ liệu mô phỏng,
chưa xác nhận tải được video mẫu hoặc nguyên tuyển tập.
Nếu Douyin từ chối hoặc link tuyển tập chưa được hỗ trợ, app báo lỗi; có thể cung cấp cookies hoặc nhập link từng tập.

### Che chữ Trung và xóa logo đã dính vào hình

Mặc định app bật **blur dải chữ gốc**, vẽ vietsub lên vùng đó, **xóa logo cũ góc trên trái** bằng hòa nền và gắn **logo MÂY SUB** ở góc trên phải.
Vùng xóa logo góc trái chiếm khoảng 15.5% chiều rộng và 10.5% chiều cao; cần chỉnh hoặc tắt nếu video khác không có logo tại đó.
Vào **Blur chữ Trung / logo…** để chỉnh vị trí/chiều cao dải chữ theo từng video; app chưa tự dò chữ.
Có thể đổi sang nền đen, tắt vùng che hoặc tắt logo kênh. Xem trước minh họa vùng blur và logo.

**Bitrate video** trên màn hình chính có chế độ tự động chất lượng cao (H.264 CRF 18), hoặc các mức
2 / 4 / 6 / 8 / 12 / 20 Mbps. Mức chọn là bitrate mục tiêu của hình ảnh, không bao gồm âm thanh AAC;
bitrate thực tế có thể thay đổi theo cảnh. Thiết lập áp dụng cho dịch tự động, hàng đợi Douyin và xuất MP4.
App giữ kích thước khung hình gốc, không tự nâng 720p thành 1080p. Tăng bitrate làm file lớn hơn,
giảm mất chi tiết do mã hóa lại nhưng không khôi phục được chi tiết thiếu trong nguồn.

Mở phim, phát rồi tạm dừng tại khung hình có chữ/logo. Bấm **Che chữ Trung / logo…**:

- Bật **Che chữ Trung và đặt vietsub lên vùng che**, chỉnh chiều cao và khoảng cách từ đáy để phủ hết chữ gốc.
- Bật **Xóa logo**, chọn **Hòa nền xung quanh**, kéo khoanh vùng nhỉnh hơn logo hoặc dùng **Chọn nhanh góc** (trên/dưới, trái/phải). Có thể chọn che màu đen nếu muốn phủ kín vùng đó.
- Bấm **OK**, rồi dịch và xuất tự động hoặc xuất lại MP4 từ dự án có phụ đề.

Dải chữ được blur hoặc che đen theo lựa chọn; chữ Việt được vẽ sau vùng che. Xóa logo bằng hòa nền nội suy từ các điểm ảnh quanh vùng chọn, có thể còn vệt trên cảnh nhiều chi tiết; không bảo đảm khôi phục hình gốc. Vùng chọn cố định suốt video, không tự tìm hoặc bám logo di chuyển. Phim gốc được giữ nguyên. Hình xem trước chỉ minh họa vị trí; kết quả được áp dụng khi xuất MP4.

## Những gì đã làm

- Giao diện desktop tiếng Việt, theme tối và tím lavender; trình xem phim, tua và phụ đề theo thời gian.
- Whisper nhận thoại **nguyên ngữ**, mặc định Small trên CPU int8; có thể chọn Base/Tiny để thử nhanh.
- HY-MT1.5-7B Q4_K_M dịch thẳng từ thoại gốc sang Việt, không qua bản tiếng Anh trung gian.
- Nhận người nói bằng CAM++/ONNX, lưu nhãn nhân vật xuyên phim; dùng câu dài làm mốc trước khi gán câu ngắn.
- Dịch theo nhóm hội thoại gần nhau, có câu trước/sau và bảng thuật ngữ xuyên nhóm. Kiểm tra câu còn chữ nguồn hoặc có dấu hiệu sót tiếng Anh; nếu thử lại vẫn lỗi thì giữ checkpoint và dừng trước khi tạo giọng.
- Giọng Ngọc Huyền của VieNeu-TTS v3 Turbo chạy ONNX/CPU, không cần CUDA; căn timeline và tận dụng tối đa 0.8 giây khoảng lặng sau câu.
- Xuất `vietsub.srt`, `narration.wav`, dự án `project.may.json`; mở lại và sửa tiếp.
- Xuất MP4 H.264/AAC: gắn chữ vào hình hoặc thêm track phụ đề tiếng Việt, trộn thuyết minh với âm thanh gốc.
- Job AI/FFmpeg chạy trong tiến trình riêng, có tiến độ và hủy; tự xuất MP4, kết quả lưu vào thư mục mới và có báo cáo `quality-report.json`.

Model cần Internet ở lần tải đầu. Sau khi đã tải model tương ứng, xử lý trên máy không cần API key, tài khoản dịch vụ hay server cloud. Mặc định lưu model tại `%LOCALAPPDATA%\MayCinema\models`; lưu kết quả tại `Videos\MayCinema` hoặc thư mục bạn chọn. Phim/audio/phụ đề không được gửi đến dịch vụ AI.

## Giới hạn bản đầu

- Nhãn người nói là dự đoán, chưa nhận danh tính từ khuôn mặt. Thuyết minh dùng một preset Ngọc Huyền, không clone diễn viên và không có lip sync.
- Tốc độ/âm lượng có điều chỉnh theo gợi ý sắc thái từ chữ; chưa tái tạo cảm xúc giọng gốc. Mặc định giữ trung tính nếu không có dấu hiệu rõ.
- Bản dự án cũ có `source.en.srt` không chứa thoại Trung nguyên gốc; muốn dùng luồng mới cần nhận thoại lại từ phim. Bản mới lưu `source.original.srt`, `recognition.json`, và nháp chưa hoàn tất trong `translation-draft.srt`.
- Model dịch nhỏ ưu tiên chạy trên máy; tên riêng, xưng hô và thoại phức tạp có thể sai. Chạy hoàn toàn tự động không đồng nghĩa bảo đảm đúng nội dung 100%.
- Câu dài hơn khoảng thoại sẽ bị tăng tốc để giữ timeline. Thuyết minh vẫn trộn cùng toàn bộ tiếng phim gốc, chưa tách nhạc nền khỏi thoại gốc.
- Đã kiểm tra với clip tổng hợp ngắn; chưa benchmark phim dài hoặc chất lượng bản dịch trên phim thực tế. Chưa đóng gói bộ cài `.exe` độc lập.

## Kiểm tra / tài liệu

```powershell
npm run desktop:test
uv run --project desktop ruff check desktop/src desktop/tests
```

- [Chế độ tự động, model và kiểm thử mới nhất](desktop/docs/AUTOMATIC.md)
- [Kiến trúc nền](desktop/docs/PROJECT.md)
- [Nguồn model và thư viện](desktop/THIRD_PARTY.md)

Ứng dụng nghe nhạc cũ được tạm dừng phát triển; mã nguồn vẫn nằm trong `frontend/` và `backend/`, tài liệu cũ ở [MUSIC_LEGACY.md](docs/MUSIC_LEGACY.md). Các lệnh `npm run dev/build/start/test` cũ vẫn thuộc ứng dụng nghe nhạc. Chưa thay đổi các dịch vụ Render/Railway đang có.

Chạy tự động không cần mở UI:

```powershell
uv run --project desktop may-cinema "D:\Phim\movie.mp4" --output "D:\PhimDaDich"
```

Thêm `--fast` để giảm lượng ngữ cảnh, vẫn dịch trực tiếp và giữ kiểm tra trước khi tạo giọng.

HY-MT 7B cần tải khoảng 4,6 GB lần đầu và chạy chậm hơn model nhỏ. Model được ghim revision và kiểm SHA-256.
Cache mặc định ở `%LOCALAPPDATA%\MayCinema\models`; có thể đổi bằng
`%LOCALAPPDATA%\MayCinema\model-storage.json`, dạng `{"root":"F:/DOCUMENT/MayCinema-models"}`.
Thư mục mới cần có các model đã chuyển sang nếu muốn dùng lại cache; app không tự xóa model cũ.
