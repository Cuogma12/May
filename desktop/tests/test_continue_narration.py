from may_cinema import pipeline
from may_cinema.core.subtitles import Cue


def test_continue_narration_uses_saved_subtitles_and_exports_without_translation(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.touch()
    pipeline.save_subtitles(tmp_path, source, 4, [Cue(0, 1, "Đã dịch", "Source")])
    project = tmp_path / "project.may.json"
    saved = project.read_bytes()
    monkeypatch.setattr(pipeline, "SingleVoiceNarrator", lambda *_: object())

    def forbidden(*_a, **_k):
        raise AssertionError("Must not translate again")

    monkeypatch.setattr(pipeline, "transcribe", forbidden)
    monkeypatch.setattr(pipeline, "refine_context", forbidden)
    monkeypatch.setattr(
        pipeline, "assemble_narration", lambda cues, duration, target, *a, **k: target.write_bytes(b"fixture")
    )
    exports = []

    def export(source, subtitles, target, narration, volume, burn, **kwargs):
        assert subtitles.is_file() and narration.is_file()
        exports.append((volume, burn, kwargs["cleanup"]))
        target.write_bytes(b"fixture")

    monkeypatch.setattr("may_cinema.core.media.export_video", export)
    events = []
    pipeline.dub_project(
        {
            "project": str(project),
            "auto_export": True,
            "original_volume": 0.18,
            "burn": True,
            "cleanup": {"subtitle_band": {"height": 12}},
        },
        lambda *_: None,
        events.append,
    )
    assert project.read_bytes() == saved
    assert exports == [(0.18, True, {"subtitle_band": {"height": 12}})]
    assert [e["event"] for e in events] == ["subtitles", "narration", "exported"]
