# Dịch phim tự động

Mặc định: **Mở phim → Dịch & xuất phim tự động → lấy MP4 trong thư mục kết quả**. Không cần duyệt hội thoại, khai báo hồ sơ hay gán từng giọng. UI giấu editor và cấu hình kỹ thuật trong mục tùy chọn.

## Tham khảo flow

- [pyVideoTrans](https://github.com/jianchang512/pyvideotrans): nhận thoại → dịch phụ đề → TTS → ghép video, có CLI và gán giọng theo người nói.
- [Subtitle Edit](https://github.com/SubtitleEdit/subtitleedit): bảng phụ đề đi cùng preview, chỉ mở editor khi cần.

Chỉ tham khảo luồng sử dụng; không chép mã nguồn hai app này vào dự án.

## Cơ chế

1. Whisper Small mặc định, CPU int8, chia audio theo khối 5 phút. Luôn dùng `task=transcribe` để giữ thoại nguyên ngữ; lưu `source.original.srt` và `recognition.json`. Word timestamps bật khi nhận người nói.
2. CAM++ nhận vector giọng trên audio 16 kHz, đặc trưng Kaldi fbank 80 bins. Gom profile từ câu >=1.2 giây trước, rồi gán câu ngắn vào profile gần nhất. Đoạn không đủ tin cậy dùng `unknown`; nhãn là Nhân vật 1/2…, không đoán tên thật hay nhận khuôn mặt.
3. HY-MT1.5-7B Q4_K_M dịch trực tiếp sang Việt. Gom tối đa 8 câu gần nhau, ngắt nhóm ở khoảng nghỉ >=3 giây hoặc độ dài >45 giây; đây không phải nhận diện cảnh bằng hình ảnh. Mỗi câu được dịch với thoại trước/sau và thuật ngữ; không qua tiếng Anh, không ép model viết JSON/tóm tắt thay cho dịch.
4. Bảng thuật ngữ đi cùng dự án. Quét toàn bộ thoại gốc tìm tên ngắn đứng riêng hoặc sau lời giới thiệu như `我叫…`, tra âm đọc từ bảng Unihan 17.0.0 kèm một số hiệu chỉnh họ phổ biến, rồi lưu tên Hán–Việt vào hồ sơ. Tên đã nhận diện được thay bằng mã giữ chỗ khi dịch và khôi phục sau đó; model làm mất/đổi/lặp mã tên thì nhóm câu thất bại, giữ checkpoint. Mục thuật ngữ người dùng đã nhập luôn được ưu tiên, kể cả khi người dùng muốn cách viết riêng. Không học tên từ đầu ra model nữa nên không tự ghi pinyin vào bảng tên.
   Phần nhận diện còn là heuristic: có thể bỏ sót tên trong câu dài, nhầm cụm ngắn có dạng họ tên, hoặc chọn âm không hợp ngữ cảnh. Không đoán chữ bị ASR nghe sai; bảng đọc có chỗ thiếu hoặc là âm cổ. Chưa nhận danh tính thật/biệt danh; không tự sửa các câu đã hoàn tất trong checkpoint cũ. Không cần thêm lượt gọi model để tra tên. `scene_memory` nhận ghi chú có sẵn, không tự sinh tóm tắt câu chuyện bằng model dịch.
5. Kiểm tra chữ Trung/Nhật/Hàn còn sót, một số câu tiếng Anh rõ và đầu ra bị cắt. Thử lại cùng model; vẫn lỗi thì dừng, giữ checkpoint, không dùng nguyên văn nguồn làm bản Việt. Kiểm tra này không chấm được đúng sai ngữ nghĩa.
6. Một giọng Ngọc Huyền xuyên suốt, không tự đổi giọng. Lưu từng câu đọc trong `.narration-cache`, dùng lại khi chạy lại cùng phụ đề/giọng; thử lại tối đa 3 lần nếu model trả audio rỗng. Mặc định không đoán cảm xúc từ model dịch.
7. Dành thêm tối đa 0.8 giây khoảng lặng sau câu để đọc tự nhiên hơn, không lấn câu kế tiếp. Nếu vẫn quá dài thì tăng tốc và ghi cảnh báo khi >2×.
8. Chỉ xuất `vietsub.srt` khi đã dịch đủ; nháp ở `translation-draft.srt`, tiến độ ở `context-progress.json`. Sau đó tạo giọng và xuất `phim-vietsub.mp4`, giữ checkpoint khi lỗi.

## Code / dữ liệu

- `core/characters.py`: hồ sơ, thuật ngữ, danh sách giọng, bộ nhớ phim.
- `core/speakers.py`: embedding và clustering. Dùng ONNX Runtime trực tiếp để tránh xung đột DLL ORT giữa sherpa-onnx và Piper trên Windows.
- `core/context.py`: nhóm hội thoại, bảng thuật ngữ, thử lại và tiến độ.
- `core/mt.py`: model dịch chuyên dụng, prompt HY-MT, revision/checksum cố định.
- `core/translation.py`: kiểm tra sót ngôn ngữ nguồn theo heuristic, chia nhóm theo thời gian.
- `core/subtitles.py`: dự án version 2; đọc được version 1, bổ sung speaker/emotion/confidence và memory.
- `core/engines.py`: TTS và preset nhân vật. Model và dữ liệu trung gian ở local; không gửi nội dung phim lên API.
- `character_dialog.py`: ghi đè tên/giọng/ghi chú tùy chọn; không tự mở trong chế độ tự động.
- `__main__.py`: có file video trên command line thì xử lý không cần GUI.

Model lần đầu cần tải: Whisper tùy lựa chọn, HY-MT 7B khoảng 4,6 GB, VieNeu và CAM++ nếu bật nhận người nói. CPU chạy tuần tự, giải phóng model giữa các bước. Chưa có benchmark phim dài cho luồng mới, không cam kết realtime. Argos/Qwen/Piper cũ được giữ để tương thích, không dùng trong luồng dịch mới.

## Kiểm tra

Tests gồm luồng gốc, giữ nguyên ngữ ở ASR, khóa ngôn ngữ tự nhận diện, kiểm tra sót chữ nguồn, dừng trước TTS khi dịch lỗi, giữ checkpoint, thuật ngữ và cache thuyết minh. Chạy `uv run pytest` để lấy số lượng hiện tại.

Các kiểm tra model thật dưới đây thuộc luồng cũ, trước thay đổi dịch trực tiếp; không dùng làm benchmark cho HY-MT. Clip tự sinh từ hai giọng Windows SAPI, khoảng 20 giây video / 8 câu:

- Đã bắt được lỗi tách câu ngắn thành người mới; sửa bằng profile từ câu dài, sau sửa khớp thứ tự 1,1,2,2,1,1,2,2.
- Chạy qua UI → worker → MP4 tự động; 8 cue, 2 nhãn người nói. Timer UI tiếp tục chạy trong khi model xử lý (hơn 2.000 nhịp ở bài thử).
- Chạy lại bản cuối với preset Việt mặc định, chặn TCP connect trong tiến trình Python: toàn bộ ASR → phân người nói → dịch ngữ cảnh → thuyết minh → MP4 hoàn tất offline trong khoảng 47 giây trên clip thử 20 giây. Khớp 2 người nói/8 câu, không có cảnh báo ở clip này. Đây không phải benchmark phim dài.
- Bài thử này không chứng minh khả năng xử lý thoại chồng, nhạc nền mạnh, diễn viên nói nhiều kiểu giọng hoặc chất lượng dịch trên phim dài.

Artifact kiểm tra riêng trong `.cache/cinema-characters`, không commit phim/audio/model vào Git.
