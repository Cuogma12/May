# Thư viện và model

Model tải riêng vào dữ liệu người dùng, không commit vào repo.

| Thành phần | Nguồn / vai trò |
|---|---|
| PySide6 / Qt | [Qt for Python](https://doc.qt.io/qtforpython-6/), giao diện và multimedia; giấy phép theo module Qt |
| faster-whisper | [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper), MIT, ASR và dịch sang tiếng Anh |
| Whisper models | [Systran models](https://huggingface.co/Systran), bản CTranslate2 của Whisper; xem model card từng model |
| CTranslate2 | [OpenNMT/CTranslate2](https://github.com/OpenNMT/CTranslate2), MIT |
| SentencePiece | [google/sentencepiece](https://github.com/google/sentencepiece), Apache-2.0 |
| English → Vietnamese | [Argos package index](https://github.com/argosopentech/argospm-index), `translate-en_vi-1_9.argosmodel`; OPUS-MT của Jörg Tiedemann và Santhosh Thottingal, model gốc CC-BY 4.0 theo README trong gói. App giữ README/metadata cạnh model |
| Piper | [OHF-Voice/piper1-gpl](https://github.com/OHF-Voice/piper1-gpl), GPL-3.0; dùng Python API local |
| VieNeu-TTS v3 Turbo | Gói `vieneu==3.9.0`, model [pnnbao-ump/VieNeu-TTS-v3-Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo), preset Ngọc Huyền; ONNX/CPU; xem giấy phép trong package/model card |
| Giọng Việt | [vais1000 model card](https://huggingface.co/rhasspy/piper-voices/blob/e929968/vi/vi_VN/vais1000/medium/MODEL_CARD), một speaker, 22,050 Hz, dataset VAIS-1000 CC-BY 4.0 theo card; app giữ MODEL_CARD cùng model |
| FFmpeg | [FFmpeg](https://ffmpeg.org/), executable do người dùng cài; giấy phép phụ thuộc bản build/codec |
| yt-dlp | [yt-dlp](https://github.com/yt-dlp/yt-dlp), tải video Douyin qua API Python; xem giấy phép và danh sách website hỗ trợ của dự án |
| Qwen3 1.7B | [ggml-org conversion](https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF), model gốc Qwen; Q4_K_M, tải riêng khoảng 1.3 GB |
| llama-cpp-python | [abetlen/llama-cpp-python](https://github.com/abetlen/llama-cpp-python), MIT; dùng wheel CPU Windows/Python 3.12 từ release upstream |
| CAM++ embedding | [K2 ONNX model release](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models), `3dspeaker_speech_campplus_sv_zh-cn_16k-common.onnx`; inference trực tiếp bằng ONNX Runtime |
| Kaldi fbank | [csukuangfj/kaldi-native-fbank](https://github.com/csukuangfj/kaldi-native-fbank), đặc trưng log-Mel 80 bins, chuẩn hóa trung bình trước CAM++ |

Luồng thuyết minh hiện tại dùng preset Ngọc Huyền của VieNeu-TTS v3 Turbo. Mã Piper/preset cao độ và VIVOS từ phiên bản cũ vẫn được giữ, nhưng không được dùng tự động thay cho giọng đã chọn. Không dùng voice cloning. Xem [Piper Voices](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md) cho các model cũ.

Chưa phát hành binary. Khi đóng gói/phân phối cần giữ thông báo, attribution và tuân thủ giấy phép tương ứng; không coi mọi model/thư viện là cùng một giấy phép.
