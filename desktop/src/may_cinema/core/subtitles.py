from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .characters import EMOTIONS, Character, FilmMemory


@dataclass
class Cue:
    start: float
    end: float
    text: str
    source: str = ""
    speaker: str = "speaker_1"
    emotion: str = "neutral"
    confidence: float = 0.0

    def validate(self) -> None:
        if not all(math.isfinite(t) for t in (self.start, self.end)):
            raise ValueError("Mốc thời gian không hợp lệ.")
        if self.start < 0 or self.end <= self.start:
            raise ValueError("Thời điểm kết thúc phải lớn hơn bắt đầu.")
        if not self.text.strip():
            raise ValueError("Có dòng phụ đề đang để trống.")
        Character(self.speaker).validate()
        if self.emotion not in EMOTIONS:
            raise ValueError("Sắc thái lời thoại không hợp lệ.")
        if not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("Độ tin cậy người nói không hợp lệ.")


def validate_cues(cues: list[Cue]) -> None:
    if not cues:
        raise ValueError("Chưa có phụ đề. Hãy nhận thoại hoặc nhập file SRT.")
    previous = -1.0
    for cue in cues:
        cue.validate()
        if cue.start < previous:
            raise ValueError("Phụ đề cần được sắp theo thời gian bắt đầu.")
        previous = cue.start


def timestamp(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    seconds, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def parse_timestamp(value: str) -> float:
    match = re.fullmatch(r"(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})", value.strip())
    if not match:
        raise ValueError(f"Mốc thời gian SRT không hợp lệ: {value[:40]}")
    h, m, s, ms = map(int, match.groups())
    return h * 3600 + m * 60 + s + ms / 1000


def srt_text(cues: list[Cue]) -> str:
    validate_cues(cues)
    blocks = []
    for i, cue in enumerate(cues, 1):
        text = "\n".join(line.strip() for line in cue.text.strip().splitlines() if line.strip())
        blocks.append(f"{i}\n{timestamp(cue.start)} --> {timestamp(cue.end)}\n{text}")
    return "\n\n".join(blocks) + "\n"


def parse_srt(text: str) -> list[Cue]:
    cues = []
    for block in re.split(r"\n\s*\n", text.lstrip("\ufeff").replace("\r\n", "\n").strip()):
        lines = block.splitlines()
        if lines and lines[0].strip().isdigit():
            lines = lines[1:]
        if not lines or " --> " not in lines[0] or len(lines) < 2:
            raise ValueError("File SRT sai cấu trúc hoặc thiếu nội dung.")
        start, end = lines[0].split(" --> ", 1)
        cues.append(Cue(parse_timestamp(start), parse_timestamp(end), "\n".join(lines[1:]).strip()))
    validate_cues(cues)
    return cues


def atomic_text(path: Path, text: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def save_project(
    path: Path, source: Path, duration: float, cues: list[Cue], memory: FilmMemory | None = None
) -> None:
    validate_cues(cues)
    atomic_text(
        path,
        json.dumps(
            {
                "version": 2,
                "video": str(source.resolve()),
                "duration": duration,
                "cues": [asdict(cue) for cue in cues],
                "memory": (memory or FilmMemory()).to_dict(),
            },
            ensure_ascii=False,
            indent=2,
        ),
    )


def load_project(path: Path) -> tuple[Path, float, list[Cue]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") not in (1, 2):
        raise ValueError("Phiên bản dự án chưa được hỗ trợ.")
    cues = [Cue(**cue) for cue in data["cues"]]
    validate_cues(cues)
    duration = float(data["duration"])
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Thời lượng dự án không hợp lệ.")
    return Path(data["video"]), duration, cues


def load_memory(path: Path) -> FilmMemory:
    return FilmMemory.from_dict(json.loads(path.read_text(encoding="utf-8")).get("memory"))
