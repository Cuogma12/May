import json
import wave
from types import SimpleNamespace

import pytest

from may_cinema import pipeline
from may_cinema.core.characters import FilmMemory
from may_cinema.core.context import ContextTranslator
from may_cinema.core.subtitles import Cue
from may_cinema.core.translation import dialogue_batches, translation_issue


def test_recognition_keeps_original_chinese_and_locks_auto_detected_language(tmp_path, monkeypatch):
    calls = []

    class Model:
        def transcribe(self, audio, **kwargs):
            calls.append(kwargs)
            return iter([SimpleNamespace(start=0.1, end=0.8, text="王爷，您回来了。")]), SimpleNamespace(
                language="zh"
            )

    def extract(source, target):
        with wave.open(str(target), "wb") as audio:
            audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            audio.writeframes(bytes(32000))

    monkeypatch.setattr(pipeline, "extract_audio", extract)
    monkeypatch.setattr(pipeline, "load_whisper", lambda *_: Model())
    monkeypatch.setattr(
        pipeline,
        "audio_chunks",
        lambda audio, target: iter(
            [
                (audio, 0, 0, 1, 2),
                (audio, 1, 1, 2, 2),
            ]
        ),
    )
    cues = pipeline.transcribe(tmp_path / "film.mp4", tmp_path, "base", "auto", lambda *_: None)
    assert all(c["task"] == "transcribe" for c in calls)
    assert [c["language"] for c in calls] == [None, "zh"]
    assert all(c.source == c.text == "王爷，您回来了。" for c in cues)
    assert (tmp_path / "source.original.srt").exists() and not (tmp_path / "source.en.srt").exists()
    assert json.loads((tmp_path / "recognition.json").read_text())["language"] == "zh"


@pytest.mark.parametrize(
    "text",
    [
        "李家晓郎昨日就被隔出宗室",
        "I can't stop",
        "Unfortunately",
        "Otherwise, this can be protected",
        "こんにちは",
        "안녕하세요",
    ],
)
def test_leaked_source_text_fails_quality_gate(text):
    assert translation_issue(text, text)


@pytest.mark.parametrize(
    "text",
    [
        "Vương gia, ngài đã về rồi.",
        "Tôi không thể dừng lại.",
        "John",
        "ACME",
        "OK",
        "toi khong biet",
        "Bổn vương chưa từng nói vậy.",
    ],
)
def test_vietnamese_and_proper_names_are_not_rejected(text):
    assert translation_issue(text, text) is None


def test_dialogue_batches_break_on_long_pauses_and_long_spans():
    cues = [Cue(0, 1, "a"), Cue(1, 2, "b"), Cue(7, 8, "c"), Cue(8, 60, "d")]
    assert list(dialogue_batches(cues, 0, 8)) == [(0, 2), (2, 3), (3, 4)]


def test_glossary_survives_batches_without_overwriting_existing_names():
    translator = object.__new__(ContextTranslator)
    seen = []

    def batch(payload, ids):
        seen.append(payload["glossary"].copy())
        translator.last_terms = {"李明": "Lý Minh", "王爷": "Tên sai"}
        return {i: {"text": "Vương gia đã về.", "emotion": "neutral"} for i in ids}

    translator.batch = batch
    cues = [Cue(0, 1, "原文", "王爷李明来了"), Cue(2, 3, "原文", "王爷")]
    memory = FilmMemory()
    translator.translate(cues, memory, lambda *_: None, batch_size=1)
    assert seen[0]["王爷"] == seen[1]["王爷"] == "vương gia"
    assert seen[1]["李明"] == "Lý Minh"


def test_translation_failure_prevents_voice_and_export(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "probe", lambda _: {"duration": 2, "has_video": True, "has_audio": True})
    monkeypatch.setattr(pipeline, "transcribe", lambda *_a, **_k: [Cue(0, 1, "原文", "原文")])

    def fail(*_):
        raise RuntimeError("translation unavailable")

    monkeypatch.setattr(pipeline, "ContextTranslator", fail)
    monkeypatch.setattr(
        pipeline, "SingleVoiceNarrator", lambda *_: pytest.fail("must not synthesize raw source")
    )
    with pytest.raises(RuntimeError, match="translation unavailable"):
        pipeline.generate(
            {
                "source": str(tmp_path / "film.mp4"),
                "output": str(tmp_path / "out"),
                "model": "base",
                "language": "zh",
                "context": False,
            },
            lambda *_: None,
            lambda _: None,
        )
    assert not list((tmp_path / "out").glob("*/vietsub.srt"))
    assert list((tmp_path / "out").glob("*/project.may.json"))
