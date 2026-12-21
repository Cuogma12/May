import json
from pathlib import Path

from may_cinema import pipeline
from may_cinema.core.subtitles import Cue, load_memory


def test_default_job_automatically_refines_dubs_exports_and_reports(tmp_path, monkeypatch):
    source = tmp_path / "film.mp4"
    source.touch()
    calls, events = [], []
    monkeypatch.setattr(pipeline, "probe", lambda _: {"duration": 4, "has_video": True, "has_audio": True})

    def transcribe(source, workspace, model, language, report, memory, **kwargs):
        assert kwargs["speakers"]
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

    def export(source, subtitles, target, narration, volume, burn):
        calls.append("export")
        assert narration.is_file() and subtitles.is_file()
        target.write_bytes(b"fixture mp4")

    monkeypatch.setattr(pipeline, "transcribe", transcribe)
    monkeypatch.setattr(pipeline, "refine_context", refine)
    monkeypatch.setattr(pipeline, "CharacterNarrator", lambda *_: object())
    monkeypatch.setattr(pipeline, "assemble_narration", assemble)
    monkeypatch.setattr("may_cinema.core.media.export_video", export)
    pipeline.generate(
        {"source": str(source), "output": str(tmp_path / "out"), "model": "base", "language": "en"},
        lambda *_: None,
        events.append,
    )
    workspace = Path(next(e["path"] for e in events if e["event"] == "workspace"))
    assert calls == ["context", "narration", "export"]
    assert (workspace / "phim-vietsub.mp4").exists()
    assert json.loads((workspace / "quality-report.json").read_text())["cue_count"] == 2
    assert any(e["event"] == "quality" for e in events)


def test_context_load_failure_keeps_subtitles_and_saves_reason(tmp_path, monkeypatch):
    memory = pipeline.FilmMemory()
    cues = [Cue(0, 1, "Bản dịch dự phòng", "Source")]

    def fail(_):
        raise RuntimeError("fixture unavailable")

    monkeypatch.setattr(pipeline, "ContextTranslator", fail)
    warnings = []
    pipeline.refine_context(cues, memory, tmp_path, tmp_path / "film.mp4", 2, lambda *_: None, warnings)
    assert cues[0].text == "Bản dịch dự phòng"
    assert "fixture unavailable" in warnings[0]
    assert (tmp_path / "vietsub.srt").exists()
    assert load_memory(tmp_path / "project.may.json").to_dict() == memory.to_dict()


def test_cli_runs_unattended_without_importing_ui(tmp_path, monkeypatch):
    from may_cinema.__main__ import main

    configs = []
    monkeypatch.setattr("sys.argv", ["may-cinema", str(tmp_path / "film.mp4"), "--output", str(tmp_path)])
    monkeypatch.setattr(pipeline, "generate", lambda config, *args: configs.append(config))
    assert main() == 0
    assert configs[0]["context"] is True
    assert configs[0]["output"] == str(tmp_path)
