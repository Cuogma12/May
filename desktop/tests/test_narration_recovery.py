import struct
import wave

import pytest

from may_cinema import pipeline
from may_cinema.core.characters import FilmMemory
from may_cinema.core.subtitles import Cue, load_project


def test_repair_only_changes_untranslated_cue_and_preserves_source(tmp_path, monkeypatch):
    calls = []

    class Translator:
        def __init__(self, *_):
            pass

        def batch(self, payload, ids):
            calls.append((payload, ids))
            return {ids[0]: {"text": "Hôm qua đã bị đuổi khỏi hoàng tộc.", "emotion": "neutral"}}

        def close(self):
            pass

    monkeypatch.setattr(pipeline, "ContextTranslator", Translator)
    cues = [Cue(0, 1, "Giữ nguyên", "Keep"), Cue(2, 3, "李家晓郎昨日就被隔出宗室", "Original")]
    pipeline.repair_narration_text(cues, FilmMemory(), tmp_path, tmp_path / "film.mp4", 4, lambda *_: None)
    assert len(calls) == 1 and calls[0][1] == [1]
    assert cues[0].text == "Giữ nguyên" and cues[1].source == "Original"
    assert load_project(tmp_path / "project.may.json")[2][1].text == cues[1].text


def test_failed_narration_reuses_completed_audio_and_invalidates_changed_text(tmp_path):
    calls = []

    class Narrator:
        voice_name = "fixture"
        fail = True

        def speak(self, text, path):
            calls.append(text)
            if text == "Two" and self.fail:
                raise RuntimeError("fixture empty audio")
            with wave.open(str(path), "wb") as out:
                out.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
                out.writeframes(struct.pack("<h", 2000) * 2205)

    cues = [Cue(0, 1, "One"), Cue(1, 2, "Two")]
    narrator = Narrator()
    target = tmp_path / "narration.wav"
    with pytest.raises(RuntimeError, match="Câu 2"):
        pipeline.assemble_narration(cues, 2, target, narrator, lambda *_: None, cache_voice=True)
    assert len(list((tmp_path / ".narration-cache").glob("*.wav"))) == 1
    assert not target.exists()
    narrator.fail = False
    pipeline.assemble_narration(cues, 2, target, narrator, lambda *_: None, cache_voice=True)
    assert calls == ["One", "Two", "Two"]
    target.unlink()
    cues[0].text = "Changed"
    pipeline.assemble_narration(cues, 2, target, narrator, lambda *_: None, cache_voice=True)
    assert calls == ["One", "Two", "Two", "Changed"]
