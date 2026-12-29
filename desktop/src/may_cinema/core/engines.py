from __future__ import annotations

import json
import os
import re
import shutil
import urllib.request
import wave
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath

Report = Callable[[str, float], None]
VOICE = "vi_VN-vais1000-medium"
VOICE_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/e929968/vi/vi_VN/vais1000/medium"
ARGOS_URL = "https://argos-net.com/v1/translate-en_vi-1_9.argosmodel"


def data_dir() -> Path:
    root = bootstrap_dir()
    settings = root / "storage.json"
    configured = os.environ.get("MAY_DATA_DIR")
    if not configured and settings.is_file():
        configured = json.loads(settings.read_text(encoding="utf-8-sig"))["root"]
    if configured:
        root = Path(configured).expanduser()
        if not root.is_absolute():
            raise ValueError("Thư mục dữ liệu Mây phải là đường dẫn tuyệt đối.")
    root.mkdir(parents=True, exist_ok=True)
    return root


def bootstrap_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "MayCinema"


def configure_storage() -> None:
    import tempfile

    root = data_dir()
    temp = root / "temp"
    temp.mkdir(exist_ok=True)
    os.environ["TEMP"] = os.environ["TMP"] = str(temp)
    os.environ["TMPDIR"] = str(temp)
    os.environ["HF_HOME"] = str(model_dir() / "vieneu" / "huggingface")
    os.environ["HF_HUB_CACHE"] = str(model_dir() / "vieneu" / "huggingface" / "hub")
    os.environ["XDG_CACHE_HOME"] = str(root / "cache")
    os.environ["NUMBA_CACHE_DIR"] = str(root / "cache" / "numba")
    os.environ["MPLCONFIGDIR"] = str(root / "cache" / "matplotlib")
    tempfile.tempdir = str(temp)


def model_dir() -> Path:
    path = data_dir() / "models"
    settings = data_dir() / "model-storage.json"
    if settings.exists():
        configured = Path(json.loads(settings.read_text(encoding="utf-8-sig"))["root"])
        if not configured.is_absolute():
            raise ValueError("Thư mục model phải là đường dẫn tuyệt đối.")
        path = configured
    path.mkdir(parents=True, exist_ok=True)
    return path


def download(url: str, target: Path, report: Report) -> None:
    if target.is_file() and target.stat().st_size:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    report(f"Đang tải {target.name}…", 0)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "MayCinema/0.1"})
        with urllib.request.urlopen(request, timeout=45) as response, partial.open("wb") as output:
            total = int(response.headers.get("Content-Length", 0))
            if total and shutil.disk_usage(target.parent).free < total + 128 * 1024 * 1024:
                raise RuntimeError(
                    f"Không đủ chỗ tải model ({total / 1e9:.1f} GB) vào {target.parent}. "
                    "Đổi thư mục cache trong model-storage.json rồi thử lại."
                )
            received, previous = 0, -1
            while chunk := response.read(256 * 1024):
                output.write(chunk)
                received += len(chunk)
                percent = int(received * 100 / total) if total else -1
                if percent != previous:
                    report(
                        f"Tải {target.name}: {received / 1048576:.1f} MB"
                        + (f" / {total / 1048576:.1f} MB" if total else ""),
                        max(0, percent / 100),
                    )
                    previous = percent
        if not received:
            raise RuntimeError("Máy chủ trả về file model trống.")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


def translation_model(report: Report) -> Path:
    root = model_dir() / "en-vi-1.9"
    if (root / "ready").exists():
        return root
    archive = model_dir() / "translate-en_vi-1_9.argosmodel"
    download(ARGOS_URL, archive, report)
    staging = model_dir() / "en-vi-1.9.installing"
    staging.mkdir(exist_ok=True)
    try:
        with zipfile.ZipFile(archive) as package:
            for entry in package.infolist():
                relative = PurePosixPath(entry.filename)
                if relative.is_absolute() or ".." in relative.parts or "\\" in entry.filename:
                    raise ValueError("Gói model chứa đường dẫn không hợp lệ.")
                # Argos archives have a single top-level package directory.
                parts = relative.parts[1:]
                if not parts or entry.is_dir():
                    continue
                if parts[0] != "model" and parts[-1] not in (
                    "sentencepiece.model",
                    "metadata.json",
                    "README.md",
                    "LICENSE",
                    "LICENSE.txt",
                ):
                    continue
                target = staging.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with package.open(entry) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
        if not (staging / "model" / "model.bin").exists() or not (staging / "sentencepiece.model").exists():
            raise RuntimeError("Gói dịch không có đủ dữ liệu. Xóa gói tải về và thử lại.")
        (staging / "ready").write_text("argos-en-vi-1.9", encoding="utf-8")
        if root.exists():
            shutil.rmtree(root)
        staging.rename(root)
        archive.unlink(missing_ok=True)
        return root
    finally:
        if staging.exists():
            shutil.rmtree(staging)


class LocalTranslator:
    def __init__(self, report: Report):
        import ctranslate2
        import sentencepiece

        root = translation_model(report)
        self.tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(root / "sentencepiece.model"))
        self.model = ctranslate2.Translator(
            str(root / "model"), device="cpu", compute_type="int8", inter_threads=1, intra_threads=2
        )

    def translate(self, texts: list[str]) -> list[str]:
        sentences = [re.split(r"(?<=[.!?。！？])\s+", text.strip()) for text in texts]
        tokens = [self.tokenizer.encode(sentence, out_type=str) for group in sentences for sentence in group]
        results = self.model.translate_batch(tokens, beam_size=4, max_decoding_length=512)
        decoded = iter(
            self.tokenizer.decode(result.hypotheses[0]).replace("▁", " ").strip() for result in results
        )
        return [" ".join(next(decoded) for _ in group) for group in sentences]


def load_whisper(name: str, report: Report):
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    from huggingface_hub.errors import LocalEntryNotFoundError

    cache = str(model_dir() / "whisper")
    try:
        local = Path(download_model(name, cache_dir=cache, local_files_only=True))
    except LocalEntryNotFoundError:
        local = None
    if local is None or not all((local / part).is_file() for part in ("model.bin", "tokenizer.json")):
        report(f"Đang tải Whisper {name}. Tốc độ phụ thuộc kết nối mạng…", 0.05)
        local = Path(download_model(name, cache_dir=cache))
    return WhisperModel(
        str(local), device="cpu", compute_type="int8", cpu_threads=max(1, min(8, (os.cpu_count() or 2) // 2))
    )


def voice_model(report: Report) -> Path:
    root = model_dir() / "piper"
    for name in (f"{VOICE}.onnx", f"{VOICE}.onnx.json", "MODEL_CARD"):
        download(f"{VOICE_BASE}/{name}", root / name, report)
    return root / f"{VOICE}.onnx"


class Narrator:
    def __init__(self, report: Report):
        try:
            from piper_tts import PiperVoice
        except ImportError:
            from piper import PiperVoice
        self.voice = PiperVoice.load(str(voice_model(report)))

    def speak(self, text: str, path: Path) -> None:
        with wave.open(str(path), "wb") as audio:
            self.voice.synthesize_wav(text, audio)


class CharacterNarrator:
    """One reusable multi-speaker model plus explicit, modest delivery controls."""

    def __init__(self, memory, report: Report):
        from piper_tts import PiperVoice

        self.memory = memory
        self.models = {}
        if any(character.voice.startswith("vivos:") for character in memory.characters.values()):
            name = "vi_VN-vivos-x_low"
            root = model_dir() / "piper" / "vivos"
            base = "https://huggingface.co/rhasspy/piper-voices/resolve/e929968/vi/vi_VN/vivos/x_low"
            for file in (f"{name}.onnx", f"{name}.onnx.json", "MODEL_CARD"):
                download(f"{base}/{file}", root / file, report)
            self.models["vivos"] = PiperVoice.load(str(root / f"{name}.onnx"))
        if any(not c.voice.startswith("vivos:") for c in memory.characters.values()):
            self.models["vais1000"] = PiperVoice.load(str(voice_model(report)))

    def pitch_for(self, cue) -> float:
        from .characters import PRESETS

        voice = self.memory.ensure(cue.speaker).voice
        return PRESETS[voice.split(":", 1)[1]][1] if voice.startswith("preset:") else 1.0

    def speak_cue(self, cue, path: Path) -> None:
        from piper_tts import SynthesisConfig

        character = self.memory.ensure(cue.speaker)
        vivos = character.voice.startswith("vivos:")
        voice = self.models["vivos" if vivos else "vais1000"]
        speaker_id = int(character.voice.split(":")[1]) if vivos else 0
        speed, volume = {
            "neutral": (1.0, 1.0),
            "happy": (0.95, 1.0),
            "sad": (1.12, 0.85),
            "angry": (0.92, 1.0),
            "whisper": (1.08, 0.6),
        }[cue.emotion]
        config = SynthesisConfig(speaker_id=speaker_id, length_scale=speed, volume=volume)
        with wave.open(str(path), "wb") as audio:
            voice.synthesize_wav(cue.text, audio, syn_config=config)
