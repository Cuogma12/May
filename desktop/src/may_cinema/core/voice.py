"""One fixed Vietnamese preset, using the same engine as the listening samples."""

from __future__ import annotations

import os
import re
from pathlib import Path

from .engines import configure_storage, model_dir
from .translation import FAILED_TRANSLATION

DEFAULT_VOICE = "Ngọc Huyền"


def has_untranslated_cjk(text: str) -> bool:
    return bool(re.search(r"[\u3400-\u9fff\uf900-\ufaff]", text))


def configure_voice_cache() -> None:
    configure_storage()
    # Call in the owned worker before Whisper/Hugging Face imports cache constants.
    os.environ["HF_HOME"] = str(model_dir() / "vieneu" / "huggingface")


class SingleVoiceNarrator:
    def __init__(self, report):
        configure_voice_cache()
        from vieneu import Vieneu

        report(f"Nạp giọng {DEFAULT_VOICE}. Lần đầu có thể cần tải model…", 0)
        self.voice_name = DEFAULT_VOICE
        self.model = Vieneu(device="cpu", backend="onnx", threads=2)
        self.model.get_preset_voice(self.voice_name)

    def speak(self, text: str, path: Path) -> None:
        import numpy as np
        import soundfile as sf

        if text == FAILED_TRANSLATION:
            sf.write(path, np.zeros(480, dtype=np.float32), 48000, subtype="PCM_16")
            return
        if has_untranslated_cjk(text):
            raise ValueError("Câu còn chữ Trung chưa dịch; cần dịch sang tiếng Việt trước khi đọc.")
        for attempt in range(3):
            samples = np.asarray(self.model.infer(text, voice=self.voice_name), dtype=np.float32)
            valid = samples.ndim == 1 and len(samples) and np.isfinite(samples).all()
            if valid and np.max(np.abs(samples)) >= 1e-5:
                break
            if attempt == 2:
                raise RuntimeError(f"Giọng {self.voice_name} trả về âm thanh không hợp lệ sau 3 lần thử.")
        rate = self.model.sample_rate
        step = max(1, round(rate * 0.02))
        energy = np.array(
            [np.sqrt(np.mean(samples[i : i + step] ** 2)) for i in range(0, len(samples), step)]
        )
        active = np.flatnonzero(energy > max(0.002, float(energy.max()) * 0.06))
        if len(active):
            begin = max(0, int(active[0]) * step - round(rate * 0.05))
            end = min(len(samples), (int(active[-1]) + 1) * step + round(rate * 0.07))
            samples = samples[begin:end]
        sf.write(path, samples, rate, subtype="PCM_16")
