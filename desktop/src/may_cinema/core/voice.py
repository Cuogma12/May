"""One fixed Vietnamese preset, using the same engine as the listening samples."""

from __future__ import annotations

import os
from pathlib import Path

from .engines import model_dir

DEFAULT_VOICE = "Ngọc Huyền"


def configure_voice_cache() -> None:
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

        samples = np.asarray(self.model.infer(text, voice=self.voice_name), dtype=np.float32)
        if samples.ndim != 1 or not len(samples) or not np.isfinite(samples).all():
            raise RuntimeError(f"Giọng {self.voice_name} trả về âm thanh không hợp lệ.")
        if np.max(np.abs(samples)) < 1e-5:
            raise RuntimeError(f"Giọng {self.voice_name} trả về đoạn im lặng.")
        rate = self.model.sample_rate
        step = max(1, round(rate * .02))
        energy = np.array([np.sqrt(np.mean(samples[i:i + step] ** 2))
                           for i in range(0, len(samples), step)])
        active = np.flatnonzero(energy > max(.002, float(energy.max()) * .06))
        if len(active):
            begin = max(0, int(active[0]) * step - round(rate * .05))
            end = min(len(samples), (int(active[-1]) + 1) * step + round(rate * .07))
            samples = samples[begin:end]
        sf.write(path, samples, rate, subtype="PCM_16")
