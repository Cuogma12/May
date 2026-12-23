import hashlib
import json

import pytest

from may_cinema import pipeline
from may_cinema.core.characters import FilmMemory
from may_cinema.core.context import ContextTranslator
from may_cinema.core.subtitles import Cue, load_project


def test_context_resume_never_modifies_completed_dialogue():
    translator = object.__new__(ContextTranslator)
    calls, saved = [], []

    def batch(payload, ids):
        calls.append(ids)
        assert payload["previous_dialogue"][-1]["vietnamese"] == "Saved 3"
        return {i: {"text": "Continued", "emotion": "neutral"} for i in ids}

    translator.batch = batch
    cues = [Cue(i, i + 1, f"Saved {i}", f"Source {i}") for i in range(7)]
    translator.translate(
        cues,
        FilmMemory(),
        lambda *_: None,
        lambda: saved.append(translator.completed_cues),
        [],
        start_index=4,
    )
    assert calls == [[4, 5, 6]] and saved == [7]
    assert [c.text for c in cues[:4]] == [f"Saved {i}" for i in range(4)]


def test_resume_rejects_edited_checkpoint_and_invalid_offsets(tmp_path):
    project = tmp_path / "project.may.json"
    pipeline.save_subtitles(tmp_path, tmp_path / "film.mp4", 5, [Cue(0, 1, "Saved")])
    (tmp_path / "context-progress.json").write_text(
        json.dumps(
            {
                "completed": 1,
                "project_sha256": hashlib.sha256(project.read_bytes()).hexdigest(),
            }
        )
    )
    assert pipeline.resume_position(project) == 1
    for invalid in (-1, 2, True):
        with pytest.raises(ValueError):
            pipeline.resume_position(project, invalid)
    project.write_text(project.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(ValueError, match="checkpoint"):
        pipeline.resume_position(project)


def test_resumed_job_skips_recognition_keeps_original_and_export_settings(tmp_path, monkeypatch):
    old = tmp_path / "old"
    old.mkdir()
    source = tmp_path / "film.mp4"
    source.touch()
    pipeline.save_subtitles(old, source, 5, [Cue(0, 1, "Keep", "One"), Cue(2, 3, "Fast", "Two")])
    project = old / "project.may.json"
    original = project.read_bytes()
    monkeypatch.setattr(pipeline, "probe", lambda _: {"duration": 5, "has_video": True, "has_audio": True})
    monkeypatch.setattr(pipeline, "transcribe", lambda *_a, **_k: pytest.fail("must not transcribe again"))
    offsets = []

    def refine(cues, memory, workspace, source, duration, report, warnings, *, start_index):
        offsets.append(start_index)
        assert cues[0].text == "Keep"
        cues[1].text = "Continued"
        pipeline.save_subtitles(workspace, source, duration, cues, memory)

    monkeypatch.setattr(pipeline, "refine_context", refine)
    events = []
    pipeline.generate(
        {
            "source": str(source),
            "resume_project": str(project),
            "completed": 1,
            "output": str(tmp_path / "out"),
            "language": "auto",
            "context": True,
            "narration": False,
            "auto_export": False,
            "cleanup": {"subtitle_band": {"height": 19, "bottom": 4}},
        },
        lambda *_: None,
        events.append,
    )
    resumed = next(e["project"] for e in events if e["event"] == "subtitles")
    from pathlib import Path

    assert offsets == [1] and project.read_bytes() == original
    assert [c.text for c in load_project(Path(resumed))[2]] == ["Keep", "Continued"]
    settings = json.loads((Path(resumed).parent / "job-settings.json").read_text(encoding="utf-8"))
    assert settings["cleanup"]["subtitle_band"]["height"] == 19


def test_refinement_writes_exact_resumable_progress(tmp_path, monkeypatch):
    class FakeTranslator:
        def __init__(self, report):
            pass

        def translate(self, cues, memory, report, checkpoint, warnings, *, start_index):
            assert start_index == 1
            cues[1].text = "Continued"
            self.completed_cues = 2
            checkpoint()

        def close(self):
            pass

    monkeypatch.setattr(pipeline, "ContextTranslator", FakeTranslator)
    pipeline.refine_context(
        [Cue(0, 1, "Keep", "One"), Cue(2, 3, "Fast", "Two")],
        FilmMemory(),
        tmp_path,
        tmp_path / "film.mp4",
        5,
        lambda *_: None,
        [],
        start_index=1,
    )
    assert pipeline.resume_position(tmp_path / "project.may.json") == 2
