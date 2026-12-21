from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

EMOTIONS = {
    "neutral": "Bình thường",
    "happy": "Vui",
    "sad": "Buồn",
    "angry": "Gắt",
    "whisper": "Nhẹ giọng",
}
VOICES = {"vais1000": "Piper · giọng mặc định"}
PRESETS = {
    "low": ("Trầm", 0.88),
    "clear": ("Sáng", 1.08),
    "warm": ("Ấm", 0.95),
    "soft": ("Nhẹ", 1.03),
    "high": ("Cao", 1.14),
    "deep": ("Rất trầm", 0.82),
}
VOICES.update({f"preset:{key}": f"Tiếng Việt · {title}" for key, (title, _) in PRESETS.items()})
VOICES.update({f"vivos:{i}": f"VIVOS cũ · {i + 1:02} (thiếu một số âm)" for i in range(65)})


@dataclass
class Character:
    id: str
    name: str = ""
    voice: str = "vais1000"
    notes: str = ""

    def validate(self) -> None:
        if not re.fullmatch(r"speaker_[1-9]\d{0,2}|unknown", self.id):
            raise ValueError("Mã nhân vật không hợp lệ.")
        if self.voice not in VOICES:
            raise ValueError("Giọng nhân vật chưa được hỗ trợ.")
        if len(self.name) > 100 or len(self.notes) > 1500:
            raise ValueError("Tên hoặc ghi chú nhân vật quá dài.")


@dataclass
class FilmMemory:
    synopsis: str = ""
    scene_memory: str = ""
    relationships: str = ""
    glossary: dict[str, str] = field(default_factory=dict)
    characters: dict[str, Character] = field(default_factory=dict)

    def ensure(self, speaker: str) -> Character:
        if speaker not in self.characters:
            number = len([key for key in self.characters if key != "unknown"])
            self.characters[speaker] = Character(
                speaker,
                "Chưa rõ" if speaker == "unknown" else f"Nhân vật {number + 1}",
                "vais1000" if speaker == "unknown" else f"preset:{list(PRESETS)[number % len(PRESETS)]}",
            )
        return self.characters[speaker]

    def validate(self) -> None:
        if (
            len(self.synopsis) > 4000
            or len(self.scene_memory) > 1500
            or len(self.relationships) > 4000
            or len(self.glossary) > 100
        ):
            raise ValueError("Hồ sơ phim quá dài. Giữ lại các ghi chú quan trọng nhất.")
        if any(len(k) > 100 or len(v) > 150 for k, v in self.glossary.items()):
            raise ValueError("Mục tên riêng/thuật ngữ quá dài.")
        for key, person in self.characters.items():
            person.validate()
            if key != person.id:
                raise ValueError("Hồ sơ nhân vật không khớp mã người nói.")

    def to_dict(self) -> dict:
        self.validate()
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None):
        if not data:
            return cls()
        memory = cls(
            synopsis=data.get("synopsis", ""),
            relationships=data.get("relationships", ""),
            scene_memory=data.get("scene_memory", ""),
            glossary=data.get("glossary", {}),
            characters={key: Character(**value) for key, value in data.get("characters", {}).items()},
        )
        memory.validate()
        return memory


def glossary_from_text(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        if "=" not in line:
            raise ValueError("Tên riêng/thuật ngữ cần viết mỗi dòng: tên gốc = tên tiếng Việt")
        key, value = [part.strip() for part in line.split("=", 1)]
        if not key or not value:
            raise ValueError("Không để trống tên gốc hoặc bản dịch thuật ngữ.")
        result[key] = value
    return result
