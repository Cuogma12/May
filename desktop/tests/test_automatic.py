import json
from pathlib import Path

import pytest

from may_cinema import pipeline
from may_cinema.core.subtitles import Cue, load_memory


def test_default_job_automatically_refines_dubs_exports_and_reports(tmp_path, monkeypatch):
    source = tmp_path / "film.mp4"
    source.touch()
    calls, events = [], []
    monkeypatch.setattr(pipeline, "probe", lambda _: {"duration": 4, "has_video": True, "has_audio": True})

    def transcribe(source, workspace, model, language, report, memory, **kwargs):
        assert kwargs["speakers"] is False
        memory.ensure("speaker_1")
        memory.ensure("speaker_2")
        return [Cue(0, 1, "Một", "One"), Cue(2, 3, "Hai", "Two", speaker="speaker_2")]

    def refine(cues, memory, workspace, source, duration, report, warnings):
        calls.append("context")
        memory.scene_memory = "Two people talking"

    def assemble(cues, duration, target, narrator, report, warnings, **kwargs):
        calls.append("narration")
        assert kwargs["borrow_gaps"] is True
        target.write_bytes(b"fixture wav")

    def export(source, subtitles, target, narration, volume, burn, **kwargs):
        calls.append("export")
        assert narration.is_file() and subtitles.is_file()
        assert kwargs["cleanup"] == {"subtitle_band": {"height": 22, "bottom": 0}}
        assert kwargs["video_bitrate_mbps"] == 4
        target.write_bytes(b"fixture mp4")

    monkeypatch.setattr(pipeline, "transcribe", transcribe)
    monkeypatch.setattr(pipeline, "refine_context", refine)
    monkeypatch.setattr(pipeline, "SingleVoiceNarrator", lambda *_: object())
    monkeypatch.setattr(pipeline, "assemble_narration", assemble)
    monkeypatch.setattr("may_cinema.core.media.export_video", export)
    pipeline.generate(
        {
            "source": str(source),
            "output": str(tmp_path / "out"),
            "model": "base",
            "language": "en",
            "cleanup": {"subtitle_band": {"height": 22, "bottom": 0}},
            "video_bitrate_mbps": 4,
        },
        lambda *_: None,
        events.append,
    )
    workspace = Path(next(e["path"] for e in events if e["event"] == "workspace"))
    assert calls == ["context", "narration", "export"]
    assert (workspace / "phim-vietsub.mp4").exists()
    assert json.loads((workspace / "quality-report.json").read_text())["cue_count"] == 2
    assert any(e["event"] == "quality" for e in events)
    assert (
        json.loads((workspace / "narration-settings.json").read_text(encoding="utf-8"))["voice"]
        == "Ngọc Huyền"
    )


def test_voice_load_failure_keeps_subtitles_and_never_exports_another_voice(tmp_path, monkeypatch):
    source = tmp_path / "film.mp4"
    source.touch()
    monkeypatch.setattr(pipeline, "probe", lambda _: {"duration": 4, "has_video": True, "has_audio": True})
    monkeypatch.setattr(pipeline, "transcribe", lambda *args, **kwargs: [Cue(0, 1, "Xin chào", "Hello")])

    def fail(*_):
        raise RuntimeError("fixture Ngọc Huyền unavailable")

    monkeypatch.setattr(pipeline, "SingleVoiceNarrator", fail)
    events = []
    import pytest

    with pytest.raises(RuntimeError, match="Ngọc Huyền"):
        pipeline.generate(
            {
                "source": str(source),
                "output": str(tmp_path / "out"),
                "model": "base",
                "language": "vi",
                "context": False,
            },
            lambda *_: None,
            events.append,
        )
    project = Path(next(e["project"] for e in events if e["event"] == "subtitles"))
    assert project.is_file() and (project.parent / "vietsub.srt").is_file()
    assert not any(e["event"] in {"narration", "exported"} for e in events)


def test_dub_existing_project_uses_same_single_voice(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.touch()
    pipeline.save_subtitles(tmp_path, source, 4, [Cue(0, 1, "Một"), Cue(2, 3, "Hai", speaker="speaker_2")])
    sentinel = object()
    monkeypatch.setattr(pipeline, "SingleVoiceNarrator", lambda *_: sentinel)

    def assemble(cues, duration, target, narrator, *args, **kwargs):
        assert narrator is sentinel and len({c.speaker for c in cues}) == 2
        target.write_bytes(b"fixture")

    monkeypatch.setattr(pipeline, "assemble_narration", assemble)
    pipeline.dub_project({"project": str(tmp_path / "project.may.json")}, lambda *_: None, lambda _: None)
    assert json.loads((tmp_path / "narration-settings.json").read_text(encoding="utf-8"))["mode"] == "single"


def test_context_load_failure_keeps_draft_and_stops_before_publishing_translation(tmp_path, monkeypatch):
    memory = pipeline.FilmMemory()
    cues = [Cue(0, 1, "Bản dịch dự phòng", "Source")]

    def fail(_):
        raise RuntimeError("fixture unavailable")

    monkeypatch.setattr(pipeline, "ContextTranslator", fail)
    warnings = []
    with pytest.raises(RuntimeError, match="fixture unavailable"):
        pipeline.refine_context(cues, memory, tmp_path, tmp_path / "film.mp4", 2, lambda *_: None, warnings)
    assert cues[0].text == "Bản dịch dự phòng"
    assert (tmp_path / "translation-draft.srt").exists()
    assert not (tmp_path / "vietsub.srt").exists()
    assert pipeline.resume_position(tmp_path / "project.may.json") == 0
    assert load_memory(tmp_path / "project.may.json").to_dict() == memory.to_dict()


def test_cli_runs_unattended_without_importing_ui(tmp_path, monkeypatch):
    from may_cinema.__main__ import main

    configs = []
    monkeypatch.setattr("sys.argv", ["may-cinema", str(tmp_path / "film.mp4"), "--output", str(tmp_path)])
    monkeypatch.setattr(pipeline, "generate", lambda config, *args: configs.append(config))
    assert main() == 0
    assert configs[0]["context"] is True
    assert configs[0]["output"] == str(tmp_path)
