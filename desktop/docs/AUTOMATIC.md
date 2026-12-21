# Dịch phim tự động

Mặc định: **Mở phim → Dịch & xuất phim tự động → lấy MP4 trong thư mục kết quả**. Không cần duyệt hội thoại, khai báo hồ sơ hay gán từng giọng. UI giấu editor và cấu hình kỹ thuật trong mục tùy chọn.

## Tham khảo flow

- [pyVideoTrans](https://github.com/jianchang512/pyvideotrans): nhận thoại → dịch phụ đề → TTS → ghép video, có CLI và gán giọng theo người nói.
- [Subtitle Edit](https://github.com/SubtitleEdit/subtitleedit): bảng phụ đề đi cùng preview, chỉ mở editor khi cần.

Chỉ tham khảo luồng sử dụng; không chép mã nguồn hai app này vào dự án.

## Cơ chế

1. Giữ nền Whisper CPU int8, chia audio theo khối 5 phút; bật word timestamps để tách câu theo dấu câu và mốc từ.
2. CAM++ nhận vector giọng trên audio 16 kHz, đặc trưng Kaldi fbank 80 bins. Gom profile từ câu >=1.2 giây trước, rồi gán câu ngắn vào profile gần nhất. Đoạn không đủ tin cậy dùng `unknown`; nhãn là Nhân vật 1/2…, không đoán tên thật hay nhận khuôn mặt.
3. Tạo bản dịch nhanh dự phòng bằng Argos. Sau đó Qwen3-1.7B-Q4_K_M đọc tối đa 6 câu trước, 2 câu sau, hồ sơ nhân vật, tên riêng và tóm tắt câu chuyện. Nhóm 4 câu/lượt, JSON schema kiểm tra đủ ID, không lặp, không thiếu hoặc trả rỗng. Tự thử lại một lần khi dữ liệu lỗi rồi giữ bản dự phòng và tiếp tục.
4. Tóm tắt ngữ cảnh tự được cập nhật trong `scene_memory`, lưu cùng dự án. Hồ sơ để trống vẫn chạy được; xưng hô chưa rõ dùng hướng trung tính. Đây là đầu ra model có thể sai, không phải dữ kiện đã xác minh.
5. Mỗi nhân vật giữ một preset Việt. Preset mặc định dùng cùng model vais1000 với cao độ khác nhau và giữ nhịp đọc. Đây là các biến thể âm sắc, không phải các giọng diễn viên độc lập. Sáu preset mặc định được luân phiên nếu phim có nhiều nhân vật hơn.
6. Sắc thái là gợi ý từ chữ. Chỉ áp dụng khi có từ ngữ phù hợp rõ, còn lại giữ neutral. Điều khiển tốc độ/âm lượng, chưa có model diễn cảm tái tạo giọng gốc.
7. Dành thêm tối đa 0.8 giây khoảng lặng sau câu để đọc tự nhiên hơn, không lấn câu kế tiếp. Nếu vẫn quá dài thì tăng tốc và ghi cảnh báo khi >2×.
8. Tự xuất `phim-vietsub.mp4`, kèm `vietsub.srt`, `narration.wav`, `project.may.json` và `quality-report.json`. Lỗi model ngữ cảnh/nhận người nói có đường dự phòng; lỗi media thật vẫn báo lỗi thay vì ghi nhận thành công giả.

## Code / dữ liệu

- `core/characters.py`: hồ sơ, thuật ngữ, danh sách giọng, bộ nhớ phim.
- `core/speakers.py`: embedding và clustering. Dùng ONNX Runtime trực tiếp để tránh xung đột DLL ORT giữa sherpa-onnx và Piper trên Windows.
- `core/context.py`: prompt có ngữ cảnh, schema, thử lại và dự phòng theo batch.
- `core/subtitles.py`: dự án version 2; đọc được version 1, bổ sung speaker/emotion/confidence và memory.
- `core/engines.py`: TTS và preset nhân vật. Model và dữ liệu trung gian ở local; không gửi nội dung phim lên API.
- `character_dialog.py`: ghi đè tên/giọng/ghi chú tùy chọn; không tự mở trong chế độ tự động.
- `__main__.py`: có file video trên command line thì xử lý không cần GUI.

Model lần đầu cần tải: Whisper tùy lựa chọn, Argos ~65 MB, CAM++ ~27 MB, Qwen khoảng 1.3 GB và Piper ~60 MB. CPU chạy tuần tự, giải phóng model giữa các bước. Chưa có benchmark phim dài; thời gian phụ thuộc cấu hình và số câu, không cam kết realtime.

## Kiểm tra

**47 tests tự động**: bộ 25 test nền, cộng migration hồ sơ, ngữ cảnh/câu trước-sau, schema AI, retry/fallback, giữ speaker và emotion khi lưu phiên bản, clustering câu ngắn, gán preset, không tự tạo sắc thái vô căn cứ, tận dụng khoảng lặng, flow xuất phim tự động và CLI không mở GUI.

Thử model thật riêng với clip tự sinh từ hai giọng Windows SAPI, khoảng 20 giây video / 8 câu:

- Đã bắt được lỗi tách câu ngắn thành người mới; sửa bằng profile từ câu dài, sau sửa khớp thứ tự 1,1,2,2,1,1,2,2.
- Chạy qua UI → worker → MP4 tự động; 8 cue, 2 nhãn người nói. Timer UI tiếp tục chạy trong khi model xử lý (hơn 2.000 nhịp ở bài thử).
- Chạy lại bản cuối với preset Việt mặc định, chặn TCP connect trong tiến trình Python: toàn bộ ASR → phân người nói → dịch ngữ cảnh → thuyết minh → MP4 hoàn tất offline trong khoảng 47 giây trên clip thử 20 giây. Khớp 2 người nói/8 câu, không có cảnh báo ở clip này. Đây không phải benchmark phim dài.
- Bài thử này không chứng minh khả năng xử lý thoại chồng, nhạc nền mạnh, diễn viên nói nhiều kiểu giọng hoặc chất lượng dịch trên phim dài.

Artifact kiểm tra riêng trong `.cache/cinema-characters`, không commit phim/audio/model vào Git.
