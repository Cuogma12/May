# Mây Cinema — kiến trúc nền bản đầu

Tài liệu này ghi lại nền ban đầu (25 tests, một giọng). Phần cập nhật về tự động hóa, nhân vật, ngữ cảnh và các kiểm thử mới nằm trong [AUTOMATIC.md](AUTOMATIC.md).

## Mục tiêu

App desktop Windows phục vụ phim có sẵn trên máy: nhận lời thoại, thêm vietsub, tạo thuyết minh tiếng Việt, sửa và xem trước, xuất phim. Ưu tiên hoạt động local sau lần tải model đầu.

## Cấu trúc

```text
desktop/src/may_cinema/
  core/subtitles.py   # Cue, SRT UTF-8, kiểm tra timeline, dự án JSON
  core/media.py       # FFprobe, subprocess có timeout, FFmpeg export
  core/engines.py     # Model cache, tải model, dịch local, Piper
  pipeline.py         # Nhận thoại → dịch → lưu → giọng đọc theo timeline
  worker.py           # Job process, giao thức JSON lines
  ui.py               # PySide6, player, editor, job controls
  assets/             # Icon SVG tự tạo
desktop/tests/        # Unit, FFmpeg integration, Qt offscreen
desktop/start.ps1     # Cài thư viện đã lock rồi mở bằng pythonw
```

UI chỉ quản lý state và phát media. AI chạy trong Python worker riêng qua `QProcess`; UI nhận progress, subtitle checkpoint, narration, done/error. Không chạy inference trên UI thread. Mỗi cửa sổ xử lý một job tại một thời điểm.

## Luồng dữ liệu

1. FFprobe xác nhận file có hình/tiếng, FFmpeg tách WAV mono 16 kHz.
2. Whisper CPU int8 nhận từng khối 5 phút, có 1 giây context hai bên. Gán lại timestamp về timeline phim; không nạp toàn bộ phim dài vào decoder cùng lúc.
3. Trừ lựa chọn nguồn tiếng Việt, dùng tác vụ Whisper `translate` để thu lời thoại tiếng Anh; lưu `source.en.srt`. Đây là bản tiếng Anh trung gian, không phải transcript nguyên ngữ của phim Nhật/Hàn/Trung.
4. Model Argos English–Vietnamese 1.9 dịch từng câu, batch 8 cue, CTranslate2 CPU int8. Chuẩn hóa ký hiệu khoảng trắng SentencePiece. Lưu SRT/dự án trước TTS để còn phụ đề nếu TTS lỗi.
5. Piper đọc lần lượt các cue. FFmpeg tăng tốc câu quá dài, thêm khoảng lặng cho câu ngắn; ghép WAV streaming theo timeline, không giữ WAV cả phim trong RAM.
6. Preview dùng hai `QMediaPlayer`: hình/tiếng gốc và WAV thuyết minh. Đồng bộ play/pause/seek, chỉnh lại khi drift >250 ms. Subtitle label theo position.
7. Export MP4 mã hóa H.264/AAC, phụ đề cứng qua libass hoặc track `mov_text` có language `vie`. Khi thêm thuyết minh, giảm âm lượng phim gốc và trộn với limiter. File dở có suffix `.partial.mp4`; chỉ chuyển sang tên đích sau khi FFmpeg thành công.

## Lưu trữ và hành vi

- Model tại `%LOCALAPPDATA%\MayCinema\models`; môi trường Python tại `desktop/.venv/`.
- Default kết quả trong `Videos\MayCinema\<tên phim> - <timestamp>\`.
- Mỗi lần tạo hoặc lưu bản đã chỉnh sửa tạo thư mục phiên bản mới. Bản cũ được giữ lại; giọng đọc cũ không tự gắn vào bản dịch mới.
- Dự án giữ đường dẫn phim, duration, start/end, vietsub và thoại trung gian. Chuyển phim sang nơi khác thì cần trả lại đường dẫn cũ trước khi mở dự án.
- Không ghi đè phim nguồn/file xuất đã tồn tại; không gọi shell với tên file.
- Hủy trên Windows dùng đúng PID worker và cây tiến trình con, bao gồm FFmpeg. Force-cancel có thể để lại `.part`/`.partial` và thư mục tạm; app không nhận chúng là kết quả hoàn thành. Chạy lại tạo thư mục mới.
- Checkpoint SRT/dự án đã tạo trước khi hủy TTS vẫn mở lại được để tạo giọng từ đầu. Chưa resume giữa chừng một job ASR/TTS.
- Nên mở một cửa sổ Mây Cinema tại một thời điểm để tránh hai job cùng tải model vào cache.

## Kiểm thử — 2026-12-21

### Tự động

25 tests Windows, `uv run --project desktop pytest desktop/tests -q`:

- SRT UTF-8/BOM/CRLF/nhiều dòng, roundtrip, làm tròn mốc phút, reject NaN/Infinity và timeline sai.
- JSON project giữ chữ Việt, đường dẫn và lời nguồn.
- Giải mã audio thật qua PyAV đã lock; khóa `av<19` vì faster-whisper 1.2.1 chưa tương thích PyAV 19.
- FFmpeg xuất clip tổng hợp ở cả phụ đề cứng/mềm, có voice-over, đường dẫn có dấu/khoảng trắng.
- Bảo vệ file nguồn/đích đã tồn tại, narration có gap, căn câu dài, đúng tổng thời lượng, không công bố audio dở khi lỗi.
- Chia audio có context và coverage liên tục, giới hạn kích thước chunk.
- Dịch nhiều câu và chuẩn hóa SentencePiece; từ có underscore không bị hỏng.
- Từ chối zip model có đường dẫn traversal.
- Qt offscreen: sửa phụ đề tạo phiên bản mới, hủy liên kết giọng cũ; lỗi timeline; worker lỗi/hủy trả UI về trạng thái sẵn sàng, dọn request file.

Các test này dùng tone/clip tự sinh và stub translation/TTS; không tải model trong bộ test.

### Thử model thật, tách khỏi bộ test

- Tải Whisper Base, Argos en→vi 1.9, Piper vi_VN-vais1000-medium vào cache người dùng.
- Tạo video ~6.8 giây bằng FFmpeg và lời tiếng Anh bằng Windows SAPI; không dùng phim/nhạc bên thứ ba.
- Nhận đúng: “Hello everyone. Welcome to our home. We need to leave before the sun goes down.”
- Bản dịch: “Xin chào mọi người. Chào mừng đến nhà chúng tôi. Chúng ta phải đi trước khi mặt trời lặn.”
- Tạo WAV giọng Việt không trống, xuất MP4 có video/audio, thời lượng ~6.82 giây.
- Chạy cùng luồng qua UI → QProcess worker; nhận subtitle/narration/done. Preview Qt thực sự tiến tới ~1.95 giây, hai player cùng vị trí.
- Chạy lại toàn bộ nhận thoại → dịch → TTS → xuất MP4 sau khi chặn TCP connect trong tiến trình Python: thành công với model đã cache, không cần kết nối dịch vụ AI.
- Kết quả riêng tại `.cache/cinema-check/`, không đưa vào Git. Clip ngắn này chưa chứng minh chất lượng dịch phim dài, nhận nhiều người nói hay độ tự nhiên của giọng đọc.

## Phần tiếp theo

- Thử trích đoạn phim thực tế 1–3 phút do người dùng chọn; chỉnh chia câu, xuống dòng và tốc độ đọc theo kết quả.
- Split/merge cue, phím tắt editor, provider dịch chất lượng cao tùy chọn.
- Tách thoại/nhạc nền, nhận người nói và nhiều giọng.
- Đóng gói Windows sau khi test codec/player trên máy khác và rà soát giấy phép thư viện/model.
