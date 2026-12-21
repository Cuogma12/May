import os
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PySide6.QtWidgets import QApplication

from may_cinema.core.subtitles import Cue
from may_cinema.pipeline import save_subtitles
from may_cinema.ui import MainWindow


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path):
    window = MainWindow()
    window.output_root = tmp_path / "output"
    yield window
    window.dirty = False
    if window.process:
        window.cancel_job()
        deadline = time.monotonic() + 10
        while window.process and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.02)
    window.close()


def test_editor_saves_new_version_and_invalidates_old_voice(window, tmp_path):
    source = tmp_path / "film.mp4"
    source.touch()
    project = tmp_path / "old"
    project.mkdir()
    save_subtitles(project, source, 5, [Cue(0, 2, "Bản cũ", "Original")])
    (project / "narration.wav").touch()
    window._load_project(project / "project.may.json")
    assert window.narration is not None
    window.table.item(0, 3).setText("Bản mới")
    assert window.dirty and not window.preview_voice.isEnabled()
    assert window.save_edits()
    assert window.project.parent != project
    assert window.narration is None
    assert "Bản cũ" in (project / "vietsub.srt").read_text(encoding="utf-8")
    assert "Bản mới" in (window.project.parent / "vietsub.srt").read_text(encoding="utf-8")


def test_invalid_timing_keeps_edits_and_shows_error(window, tmp_path):
    window.source, window.duration = tmp_path / "film.mp4", 10
    window.cues = [Cue(0, 2, "a")]
    window._fill_table()
    window.table.item(0, 1).setText("00:00:00,000")
    assert not window.save_edits()
    assert window.dirty
    assert "kết thúc" in window.status.text()


def test_worker_failure_returns_ui_to_idle_without_hanging(window, app, tmp_path):
    window._start_job(
        {
            "action": "generate",
            "source": str(tmp_path / "missing.mp4"),
            "output": str(tmp_path),
            "model": "tiny",
            "language": "en",
        }
    )
    assert not window.open_button.isEnabled()
    deadline = time.monotonic() + 15
    while window.process is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    assert window.process is None
    assert window.saw_error and not window.saw_done
    assert "Không tìm thấy" in window.status.text()
    assert window.open_button.isEnabled()
    assert window.request_file is None


def test_cancel_owned_worker_restores_controls_and_cleans_request(window, app, tmp_path):
    window._start_job(
        {
            "action": "generate",
            "source": str(tmp_path / "missing.mp4"),
            "output": str(tmp_path),
            "model": "tiny",
            "language": "en",
        }
    )
    assert window.process.waitForStarted(3000)
    window.cancel_job()
    deadline = time.monotonic() + 10
    while window.process and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    assert window.process is None
    assert window.cancelled
    assert "Đã hủy" in window.status.text()
    assert window.open_button.isEnabled()
    assert window.request_file is None


def test_one_click_defaults_need_no_character_dialog_or_manual_review(window, tmp_path):
    assert window.advanced.isHidden() and window.editor.isHidden()
    configs = []
    window.source = tmp_path / "film.mp4"
    window._start_job = configs.append
    window.start_generation()
    assert len(configs) == 1
    assert all(configs[0][key] for key in ["speakers", "context", "narration", "auto_export"])


def test_speaker_and_emotion_edits_survive_project_versioning(window, tmp_path):
    from may_cinema.core.subtitles import load_memory, load_project

    window.source, window.duration = tmp_path / "film.mp4", 8
    window.memory.ensure("speaker_1")
    window.memory.ensure("speaker_2").name = "Lan"
    window.cues = [Cue(0, 3, "Xin chào", "Hello")]
    window._fill_table()
    combo = window.table.cellWidget(0, 4)
    combo.setCurrentIndex(combo.findData("speaker_2"))
    emotion = window.table.cellWidget(0, 5)
    emotion.setCurrentIndex(emotion.findData("sad"))
    assert window.save_edits()
    loaded = load_project(window.project)[2][0]
    assert loaded.speaker == "speaker_2" and loaded.emotion == "sad"
    assert load_memory(window.project).characters["speaker_2"].name == "Lan"
