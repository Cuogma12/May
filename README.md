# Mây Cinema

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

1. **Mở phim** MP4/MKV/MOV/AVI/WebM. Để ngôn ngữ nguồn ở **Tự nhận diện**.
2. Giữ **Kèm thuyết minh** nếu muốn có giọng Việt, rồi bấm **Dịch & xuất phim tự động**.
3. Đợi hoàn tất → **Mở thư mục** để lấy `phim-vietsub.mp4`, `vietsub.srt` và `narration.wav`.

App tự nhận người nói, gán giọng, dịch với ngữ cảnh, căn thời gian và xuất phim; không yêu cầu nhập tên nhân vật hay duyệt từng câu. Màn hình chính giữ flow ngắn theo hướng pyVideoTrans. **Xem phụ đề** và **Tùy chọn nâng cao** chỉ dành cho khi muốn can thiệp.

Có sẵn phụ đề tiếng Việt? Mở phim → **Nhập SRT** → **Tạo thuyết minh**. Không cần nhận thoại/dịch lại.

## Những gì đã làm

- Giao diện desktop tiếng Việt, theme tối và tím lavender; trình xem phim, tua và phụ đề theo thời gian.
- Whisper nhận/biên dịch lời thoại trên CPU; model Tiny/Base/Small.
- Dịch Anh → Việt bằng model Argos/OPUS-MT chạy CTranslate2 int8.
- Nhận người nói bằng CAM++/ONNX, lưu nhãn nhân vật xuyên phim; dùng câu dài làm mốc trước khi gán câu ngắn.
- Qwen3 1.7B chạy local: đọc các câu trước/sau, hồ sơ và tóm tắt ngữ cảnh để dịch. Tự thử lại khi đầu ra sai, dùng bản dịch nhanh dự phòng khi cần.
- Giọng Piper Việt hiện đại, tự gán các preset âm sắc cho nhân vật; căn timeline và tận dụng tối đa 0.8 giây khoảng lặng sau câu.
- Xuất `vietsub.srt`, `narration.wav`, dự án `project.may.json`; mở lại và sửa tiếp.
- Xuất MP4 H.264/AAC: gắn chữ vào hình hoặc thêm track phụ đề tiếng Việt, trộn thuyết minh với âm thanh gốc.
- Job AI/FFmpeg chạy trong tiến trình riêng, có tiến độ và hủy; tự xuất MP4, kết quả lưu vào thư mục mới và có báo cáo `quality-report.json`.

Model cần Internet ở lần tải đầu. Sau khi đã tải model tương ứng, xử lý trên máy không cần API key, tài khoản dịch vụ hay server cloud. Mặc định lưu model tại `%LOCALAPPDATA%\MayCinema\models`; lưu kết quả tại `Videos\MayCinema` hoặc thư mục bạn chọn. Phim/audio/phụ đề không được gửi đến dịch vụ AI.

## Giới hạn bản đầu

- Nhãn người nói là dự đoán, chưa nhận danh tính từ khuôn mặt. Các preset mặc định là biến thể âm sắc từ cùng giọng Việt, không phải clone giọng diễn viên. Không có lip sync.
- Tốc độ/âm lượng có điều chỉnh theo gợi ý sắc thái từ chữ; chưa tái tạo cảm xúc giọng gốc. Mặc định giữ trung tính nếu không có dấu hiệu rõ.
- Whisper chuyển phim ngôn ngữ khác sang tiếng Anh trước khi dịch sang Việt; có thể mất sắc thái. Chọn **Tiếng Việt (giữ lời thoại)** nếu phim đã nói tiếng Việt.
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

Thêm `--fast` để bỏ bước AI ngữ cảnh, dùng dịch nhanh; vẫn tự nhận người nói, tạo giọng và xuất phim.
