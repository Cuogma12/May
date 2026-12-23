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
    assert all(configs[0][key] for key in ["context", "narration", "auto_export"])
    assert configs[0]["speakers"] is False


def test_douyin_review_selection_and_order_and_empty_selection(window):
    from PySide6.QtCore import Qt

    from may_cinema.douyin_dialog import DouyinDialog, EpisodeDialog

    assert window.douyin_button.parent() is not window.advanced
    assert not window.douyin_button.isHidden()
    window.process = object()
    window._refresh()
    assert not window.douyin_button.isEnabled()
    window.process = None
    window._refresh()
    dialog = DouyinDialog(window)
    dialog.text.setPlainText('https://www.douyin.com/user/example')
    dialog.submit()
    assert 'tác giả' in dialog.error.text()
    episodes = [{'id': str(i), 'title': f'Tập {i}', 'url': f'https://www.douyin.com/video/{i}'}
                for i in (3, 1, 2)]
    review = EpisodeDialog(episodes, window)
    first = review.items.takeItem(0)
    review.items.insertItem(2, first)
    review.items.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert [e['id'] for e in review.selected()] == ['2', '3']
    for i in range(review.items.count()):
        review.items.item(i).setCheckState(Qt.CheckState.Unchecked)
    review.submit()
    assert 'ít nhất' in review.error.text()
    dialog.close()
    review.close()


def test_series_events_do_not_replace_current_project_and_partial_is_visible(window, tmp_path):
    window._worker_event({'event': 'series_started', 'path': str(tmp_path)})
    assert window.series_root == tmp_path and window.folder_button.isEnabled()
    window._worker_event({'event': 'series_summary', 'path': str(tmp_path),
                          'completed': 2, 'failed': 1, 'total': 3})
    assert '2/3' in window.status.text() and '1 tập lỗi' in window.status.text()
    assert window.project is None


def test_bitrate_and_blur_brand_defaults_reach_local_export_and_douyin(window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog, QFileDialog

    from may_cinema.douyin_dialog import EpisodeDialog

    assert window.cleanup["subtitle_band"]["mode"] == "blur"
    assert window.cleanup["branding"]["corner"] == "tr"
    assert window.cleanup["logo_mode"] == "delogo" and window.cleanup["logos"][0]["x"] < 1
    configs = []
    window._start_job = configs.append
    window.source = tmp_path / "source.mp4"
    window.bitrate.setCurrentIndex(window.bitrate.findData(6))
    window.start_generation()
    assert configs[-1]["video_bitrate_mbps"] == 6
    window.project = tmp_path / "project.may.json"
    window.narration = tmp_path / "voice.wav"
    window.save_edits = lambda: True
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(tmp_path / "out.mp4"), ""))
    window.start_export()
    assert configs[-1]["video_bitrate_mbps"] == 6
    window.douyin_scan = [{"id": "1", "title": "Tập 1", "url": "https://www.douyin.com/video/1"}]
    monkeypatch.setattr(EpisodeDialog, "exec", lambda _: QDialog.DialogCode.Accepted)
    window._review_douyin()
    assert configs[-1]["settings"]["video_bitrate_mbps"] == 6
    assert configs[-1]["settings"]["cleanup"]["branding"]


def test_cleanup_dialog_selects_logo_and_passes_options_to_generation(window, tmp_path):
    from PySide6.QtGui import QImage

    from may_cinema.cleanup_dialog import CleanupDialog

    dialog = CleanupDialog({}, QImage(), window)
    assert dialog.value() == {}
    dialog.band.setChecked(True)
    dialog.logo.setChecked(True)
    dialog.select_logo({"x": 80, "y": 5, "width": 15, "height": 10})
    window.cleanup = dialog.value()
    assert window.cleanup["logos"] == [{"x": 80, "y": 5, "width": 15, "height": 10}]
    assert window.cleanup["logo_mode"] == "delogo"
    configs = []
    window.source = tmp_path / "film.mp4"
    window._start_job = configs.append
    window.start_generation()
    assert configs[0]["cleanup"] == window.cleanup
    assert configs[0]["burn"]
    dialog.close()


def test_cleanup_preview_mouse_drag_selects_logo(app):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest

    from may_cinema.cleanup_dialog import CleanupDialog

    image = QImage(320, 180, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.blue)
    dialog = CleanupDialog({}, image)
    dialog.logo.setChecked(True)
    dialog.band.setChecked(True)
    dialog.show()
    app.processEvents()
    frame = dialog.preview.image_rect()
    start = QPoint(round(frame.left() + frame.width() * 0.75), round(frame.top() + frame.height() * 0.05))
    end = QPoint(round(frame.left() + frame.width() * 0.95), round(frame.top() + frame.height() * 0.2))
    QTest.mousePress(dialog.preview, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(dialog.preview, end)
    QTest.mouseRelease(dialog.preview, Qt.MouseButton.LeftButton, pos=end)
    app.processEvents()
    rect = dialog.value()["logos"][0]
    assert abs(rect["x"] - 75) < 1 and abs(rect["y"] - 5) < 1
    assert abs(rect["width"] - 20) < 1 and abs(rect["height"] - 15) < 1
    dialog.close()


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
