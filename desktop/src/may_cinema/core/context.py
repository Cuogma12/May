from __future__ import annotations

import re

from .api_translator import DEFAULT_API_BATCH, ApiTranslationModel
from .characters import EMOTIONS, FilmMemory
from .engines import Report
from .mt import DEFAULT_DEVICE, DEFAULT_MODEL, HunyuanTranslationModel
from .names import seed_names
from .subtitles import Cue
from .translation import FAILED_TRANSLATION, dialogue_batches


def apply_glossary(text: str, glossary: dict[str, str]) -> str:
    if not glossary:
        return text
    values = {key.casefold(): value for key, value in glossary.items()}
    pattern = (
        r"(?<!\w)(?:" + "|".join(re.escape(k) for k in sorted(glossary, key=len, reverse=True)) + r")(?!\w)"
    )
    return re.sub(pattern, lambda m: values[m.group().casefold()], text, flags=re.IGNORECASE)


def context_payload(cues: list[Cue], start: int, end: int, memory: FilmMemory) -> dict:
    nearby = cues[max(0, start - 6) : min(len(cues), end + 2)]
    speakers = {cue.speaker for cue in nearby}
    return {
        "film_notes": memory.synopsis,
        "story_so_far": memory.scene_memory,
        "relationships_and_addressing": memory.relationships,
        "glossary": memory.glossary,
        "characters": [vars(memory.ensure(key)) for key in sorted(speakers)],
        "previous_dialogue": [
            {"speaker": c.speaker, "source": c.source, "vietnamese": c.text}
            for c in cues[max(0, start - 6) : start]
        ],
        "next_dialogue": [{"speaker": c.speaker, "source": c.source} for c in cues[end : end + 2]],
        "translate": [
            {
                "id": i,
                "speaker": cues[i].speaker,
                "source": cues[i].source,
                "duration_s": round(cues[i].end - cues[i].start, 2),
            }
            for i in range(start, end)
        ],
    }


def validate_response(value: dict, indices: list[int]) -> dict[int, dict]:
    if not isinstance(value, dict) or not isinstance(value.get("translations"), list):
        raise ValueError("AI không trả về danh sách bản dịch hợp lệ.")
    result = {}
    for item in value["translations"]:
        if not isinstance(item, dict) or type(item.get("id")) is not int:
            raise ValueError("AI trả về mã câu không hợp lệ.")
        index, text = item["id"], item.get("text")
        if index in result or index not in indices:
            raise ValueError("AI trả về thừa hoặc lặp câu thoại.")
        if not isinstance(text, str) or not text.strip() or len(text) > 3000:
            raise ValueError("AI trả về nội dung trống hoặc quá dài.")
        if item.get("emotion", "neutral") not in EMOTIONS:
            raise ValueError("AI trả về sắc thái không hợp lệ.")
        result[index] = {"text": text.strip(), "emotion": item.get("emotion", "neutral")}
    if set(result) != set(indices):
        raise ValueError("AI bỏ sót câu thoại. Giảm độ dài đoạn hoặc dùng bản dịch nhanh.")
    return result


def grounded_emotion(source: str, suggested: str) -> str:
    markers = {
        "happy": r"\b(great|wonderful|congratulations|hooray|delighted|happy)\b",
        "sad": r"\b(sorry|crying|heartbroken|died|sad|miss you)\b",
        "angry": r"\b(hate|damn|shut up|how dare|idiot|furious)\b",
        "whisper": r"\b(whisper|quietly)\b",
    }
    pattern = markers.get(suggested)
    return suggested if pattern and re.search(pattern, source, re.I) else "neutral"


def create_translator(
    report: Report,
    *,
    model: str = DEFAULT_MODEL,
    device: str = DEFAULT_DEVICE,
    api_config: dict | None = None,
):
    if model == "api":
        return ApiTranslationModel(report, api_config)
    return ContextTranslator(report, model_key=model, device=device)


def default_batch_size(model: str) -> int:
    return DEFAULT_API_BATCH if model == "api" else 8


class ContextTranslator(HunyuanTranslationModel):
    def translate(
        self,
        cues: list[Cue],
        memory: FilmMemory,
        report: Report,
        checkpoint=lambda: None,
        warnings: list[str] | None = None,
        *,
        start_index: int = 0,
        batch_size: int = 8,
        compact: bool = False,
    ):
        memory.validate()
        if type(start_index) is not int or not 0 <= start_index <= len(cues):
            raise ValueError("Mốc tiếp tục không hợp lệ.")
        if not 1 <= batch_size <= 40:
            raise ValueError("Kích thước nhóm câu không hợp lệ.")
        self.completed_cues = start_index
        if any(not c.source.strip() for c in cues):
            raise ValueError("Thiếu thoại nguồn. Nhận thoại từ phim trước khi dịch theo ngữ cảnh.")
        # Scan the full original transcript so names introduced later also protect earlier scenes.
        seed_names([c.source for c in cues], memory.glossary)
        source_text = " ".join(c.source for c in cues)
        for original, target in {
            "王爷": "vương gia",
            "王妃": "vương phi",
            "陛下": "bệ hạ",
            "皇上": "hoàng thượng",
            "太子": "thái tử",
            "本王": "bổn vương",
            "本宫": "bổn cung",
        }.items():
            if original in source_text and len(memory.glossary) < 100:
                memory.glossary.setdefault(original, target)
        for start, end in dialogue_batches(cues, start_index, batch_size):
            result = None
            error = None
            for _ in range(2):
                try:
                    payload = context_payload(cues, start, end, memory)
                    if compact:
                        payload["previous_dialogue"] = payload["previous_dialogue"][-2:]
                        payload["next_dialogue"] = payload["next_dialogue"][:1]
                    result = self.batch(payload, list(range(start, end)))
                    break
                except (ValueError, RuntimeError) as problem:
                    error = problem
            if result is None:
                result = {}
                for index in range(start, end):
                    single = context_payload(cues, index, index + 1, memory)
                    single["previous_dialogue"] = single["previous_dialogue"][-2:]
                    single["next_dialogue"] = single["next_dialogue"][:1]
                    entry = None
                    for _ in range(2):
                        try:
                            entry = self.batch(single, [index])[index]
                            break
                        except ValueError as problem:
                            error = problem
                    if entry is None:
                        entry = {"text": FAILED_TRANSLATION, "emotion": "neutral"}
                        message = f"Câu {index + 1}: chưa dịch được sau khi thử riêng; bỏ đọc câu này. {error}"
                        if warnings is not None:
                            warnings.append(message)
                        report(message, index / len(cues))
                    result[index] = entry
            for index, value in result.items():
                cues[index].text = apply_glossary(value["text"], memory.glossary)
                cues[index].emotion = grounded_emotion(cues[index].source, value["emotion"])
            if getattr(self, "last_summary", ""):
                memory.scene_memory = self.last_summary
            for original, target in getattr(self, "last_terms", {}).items():
                if len(memory.glossary) < 100:
                    memory.glossary.setdefault(original, target)
            self.completed_cues = end
            checkpoint()
            report(f"Dịch theo hồ sơ nhân vật: {end} / {len(cues)} câu", end / len(cues))
