from __future__ import annotations

import bisect
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QFontDatabase, QIcon, QKeySequence
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .core.characters import EMOTIONS, FilmMemory
from .core.engines import data_dir, model_dir
from .core.media import default_cleanup
from .core.subtitles import (
    Cue,
    load_memory,
    load_project,
    parse_srt,
    parse_timestamp,
    timestamp,
    validate_cues,
)
from .core.voice import DEFAULT_VOICE
from .pipeline import create_workspace, save_subtitles

STYLE = """
QWidget { background: #111318; color: #e9e9f1; font-family: 'Segoe UI'; font-size: 13px; }
QMainWindow { background: #111318; }
QLabel#brand { font-size: 24px; font-weight: 700; color: #d5c6ff; }
QLabel#heading { font-size: 20px; font-weight: 600; }
QLabel#muted { color: #9297a8; }
QLabel#caption { background: #181b23; color: #fff2c9; font-size: 18px; padding: 12px; }
QLabel#pill { background: #24372f; color: #9fddb6; border-radius: 8px; padding: 6px 10px; }
QFrame#panel { background: #1a1d25; border: 1px solid #2c303c; border-radius: 12px; }
QFrame#panel QLabel, QFrame#panel QCheckBox { background: transparent; }
QPushButton { background: #262b37; border: 1px solid #383e4e; border-radius: 7px;
              padding: 9px 13px; font-weight: 500; }
QPushButton:hover { background: #363b4b; border-color: #a78bfa; }
QPushButton:disabled { color: #626879; background: #20242d; border-color: #2c303c; }
QPushButton#primary { background: #b9a0ff; color: #171121; border: 0; font-weight: 700; }
QPushButton#primary:hover { background: #cfbcff; }
QPushButton#primary:disabled { background: #464054; color: #878090; }
QComboBox { background: #242936; border: 1px solid #383e4e; border-radius: 6px; padding: 8px; }
QComboBox QAbstractItemView { background: #242936; selection-background-color: #53436e; }
QProgressBar { background: #262b37; border: 0; border-radius: 4px; height: 7px; }
QProgressBar::chunk { background: #b9a0ff; border-radius: 4px; }
QTableWidget { background: #161920; alternate-background-color: #1a1e27; gridline-color: #2b303c;
               border: 1px solid #303644; border-radius: 7px; selection-background-color: #44345f; }
QHeaderView::section { background: #242936; color: #a7adbd; border: 0; padding: 9px; }
QTableWidget QLineEdit { background: #302a40; padding: 4px; }
QSlider::groove:horizontal { height: 5px; background: #303644; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #b9a0ff; }
QSlider::handle:horizontal { background: #dfd3ff; width: 12px; margin: -4px 0; border-radius: 6px; }
QSplitter::handle { background: #222631; height: 5px; }
QScrollBar:vertical { background: #1a1d25; width: 7px; margin: 0; }
QScrollBar::handle:vertical { background: #464052; min-height: 28px; border-radius: 3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background: #302a40; color: white; border: 1px solid #73618e; }
"""


def label(text: str, name: str = "") -> QLabel:
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    widget.setWordWrap(True)
    return widget


def button(text: str, callback, primary: bool = False) -> QPushButton:
    widget = QPushButton(text)
    if primary:
        widget.setObjectName("primary")
    widget.clicked.connect(callback)
    return widget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinMaxButtonsHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setWindowTitle("Mây Cinema · Vietsub & thuyết minh")
        available = self.screen().availableGeometry()
        # Leave space for the native title bar, borders and taskbar on small displays.
        width = max(1, available.width() - 48)
        height = max(1, available.height() - 64)
        self.setMinimumSize(min(860, width), min(660, height))
        self.resize(min(1160, width), min(820, height))
        self.source: Path | None = None
        self.project: Path | None = None
        self.narration: Path | None = None
        self.duration = 0.0
        self.cues: list[Cue] = []
        self.memory = FilmMemory()
        self.starts: list[float] = []
        self.dirty = False
        self.process: QProcess | None = None
        self.request_file: Path | None = None
        self.buffer = b""
        self.saw_error = False
        self.saw_done = False
        self.cancelled = False
        self.close_after_job = False
        self.output_root = data_dir() / "outputs"
        self.cleanup = default_cleanup()
        self.series_root: Path | None = None
        self.douyin_scan = None
        self.douyin_cookies = ""
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.voice_player = QMediaPlayer(self)
        self.voice_audio = QAudioOutput(self)
        self.voice_player.setAudioOutput(self.voice_audio)
        self._build()
        self.player.positionChanged.connect(self._position)
        self.player.durationChanged.connect(self._duration)
        self.player.playbackStateChanged.connect(self._playback)
        self.player.errorOccurred.connect(lambda _, msg: self._status(f"Trình xem: {msg}", True))
        self.voice_player.errorOccurred.connect(lambda _, msg: self._status(f"Giọng đọc: {msg}", True))
        action = QAction(self)
        action.setShortcut(QKeySequence.StandardKey.Open)
        action.triggered.connect(self.open_video)
        self.addAction(action)
        self._refresh()

    def _build(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.addWidget(label("mây / cinema", "brand"))
        header.addStretch()
        header.addWidget(label("AI chạy trên máy", "pill"))
        self.open_button = button("Mở phim  ·  Ctrl+O", self.open_video)
        self.project_button = button("Mở dự án", self.open_project)
        self.character_button = button("Nhân vật · tùy chọn", self.edit_characters)
        self.editor_toggle = QPushButton("Xem phụ đề")
        self.editor_toggle.setCheckable(True)
        header.addWidget(self.editor_toggle)
        header.addWidget(self.open_button)
        layout.addLayout(header)
        self.file_label = label("Phim của bạn. Ngôn ngữ của bạn.", "heading")
        layout.addWidget(self.file_label)

        splitter = QSplitter(Qt.Orientation.Vertical)
        top = QWidget()
        top_layout = QHBoxLayout(top)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(16)
        viewer = QWidget()
        viewer_layout = QVBoxLayout(viewer)
        viewer_layout.setContentsMargins(0, 0, 0, 0)
        viewer_layout.setSpacing(0)
        self.video = QVideoWidget()
        self.video.setMinimumSize(320, 180)
        self.player.setVideoOutput(self.video)
        viewer_layout.addWidget(self.video, 1)
        self.caption = label("Mở một bộ phim để bắt đầu", "caption")
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.caption.setMinimumHeight(65)
        viewer_layout.addWidget(self.caption)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.sliderMoved.connect(self._seek)
        viewer_layout.addWidget(self.seek)
        controls = QHBoxLayout()
        self.play_button = button("Phát", self.toggle_play)
        controls.addWidget(self.play_button)
        self.clock = label("00:00 / 00:00", "muted")
        controls.addWidget(self.clock)
        controls.addStretch()
        self.preview_voice = QCheckBox("Nghe thuyết minh")
        self.preview_voice.toggled.connect(self._toggle_voice)
        controls.addWidget(self.preview_voice)
        viewer_layout.addLayout(controls)
        top_layout.addWidget(viewer, 1)

        panel = QFrame()
        panel.setObjectName("panel")
        settings = QVBoxLayout(panel)
        settings.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        settings.setContentsMargins(18, 18, 18, 18)
        settings.setSpacing(12)
        settings.addWidget(label("Dịch phim", "heading"))
        self.douyin_button = button("Tải bộ Douyin…", self.start_douyin)
        settings.addWidget(self.douyin_button)
        settings.addWidget(label("Dịch sang: Tiếng Việt", "muted"))
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.language = QComboBox()
        self.language.setMinimumHeight(36)
        for title, code in [
            ("Tự nhận diện", "auto"),
            ("Tiếng Anh", "en"),
            ("Tiếng Nhật", "ja"),
            ("Tiếng Trung", "zh"),
            ("Tiếng Hàn", "ko"),
            ("Tiếng Pháp", "fr"),
            ("Tiếng Tây Ban Nha", "es"),
            ("Tiếng Việt (giữ lời thoại)", "vi"),
        ]:
            self.language.addItem(title, code)
        form.addRow("Ngôn ngữ phim", self.language)
        self.model = QComboBox()
        self.model.setMinimumHeight(36)
        for title, value in [
            ("Small · nhận thoại kỹ hơn", "small"),
            ("Base · cân bằng", "base"),
            ("Tiny · thử nhanh", "tiny"),
        ]:
            self.model.addItem(title, value)
        self.translation_model = QComboBox()
        self.translation_model.setMinimumHeight(36)
        for title, value in [
            ("HY-MT1.5 1.8B · nhanh, sát nghĩa", "hy-mt-1.8b"),
            ("HY-MT1.5 7B · rất kỹ, nặng máy", "hy-mt-7b"),
            ("API Online · cực nhanh (cần key)", "api"),
        ]:
            self.translation_model.addItem(title, value)
        form.addRow("Model dịch", self.translation_model)
        self.translation_device = QComboBox()
        self.translation_device.setMinimumHeight(34)
        for title, value in [
            ("Tự động (ưu tiên GPU)", "auto"),
            ("GPU (CUDA / Vulkan)", "gpu"),
            ("CPU", "cpu"),
        ]:
            self.translation_device.addItem(title, value)
        self.api_config_button = button("Cấu hình API dịch…", self.edit_translation_api)
        settings.addLayout(form)
        settings.addWidget(self.api_config_button)
        self.make_voice = QCheckBox("Kèm thuyết minh")
        self.make_voice.setChecked(True)
        settings.addWidget(self.make_voice)
        settings.addWidget(label(f"Giọng đọc: {DEFAULT_VOICE} · một giọng xuyên suốt", "muted"))
        self.detect_speakers = QCheckBox("Tự phân biệt người nói")
        self.detect_speakers.setChecked(False)
        self.detect_speakers.setToolTip("Nhận người nói để hỗ trợ dịch; giọng thuyết minh vẫn là Ngọc Huyền.")
        self.context_mode = QCheckBox("Giữ thêm ngữ cảnh câu trước/sau")
        self.context_mode.setChecked(True)
        self.auto_export = QCheckBox("Tự xuất MP4 khi hoàn tất")
        self.auto_export.setChecked(True)
        settings.addWidget(label("App tự nhận thoại, dịch và ghép thành phim mới.", "muted"))
        self.destination = button("Chọn thư mục lưu…", self.choose_output)
        settings.addWidget(self.destination)
        self.output_label = label(str(self.output_root), "muted")
        self.output_label.setToolTip(str(self.output_root))
        settings.addWidget(self.output_label)
        settings.addWidget(label("Bitrate video", "muted"))
        self.bitrate = QComboBox()
        self.bitrate.addItem("Tự động · chất lượng cao", None)
        for rate in (2, 4, 6, 8, 12, 20):
            self.bitrate.addItem(f"{rate} Mbps", rate)
        self.bitrate.setToolTip("Bitrate mục tiêu của hình ảnh, chưa tính âm thanh. "
                                "Mức cao hơn tăng dung lượng, không nâng độ phân giải nguồn.")
        settings.addWidget(self.bitrate)
        self.cleanup_button = button("Blur chữ Trung / logo…", self.edit_cleanup)
        settings.addWidget(self.cleanup_button)
        self.cleanup_summary = label("Blur chữ gốc · Xóa logo góc trái · Logo MÂY SUB\nGiữ độ phân giải gốc · Chất lượng cao", "muted")
        settings.addWidget(self.cleanup_summary)
        self.advanced_toggle = QPushButton("Tùy chọn nâng cao")
        self.advanced_toggle.setCheckable(True)
        settings.addWidget(self.advanced_toggle)
        self.advanced = QWidget()
        advanced_layout = QVBoxLayout(self.advanced)
        advanced_layout.setContentsMargins(0, 4, 0, 4)
        advanced_layout.addWidget(label("Thiết bị model dịch", "muted"))
        advanced_layout.addWidget(self.translation_device)
        advanced_layout.addWidget(label("Model nhận thoại", "muted"))
        advanced_layout.addWidget(self.model)
        self.model_storage = button("Chuyển thư mục model…", self.choose_model_storage)
        self.model_storage.setToolTip(str(model_dir()))
        advanced_layout.addWidget(self.model_storage)
        for widget in (
            self.detect_speakers,
            self.context_mode,
            self.auto_export,
            self.character_button,
            self.project_button,
        ):
            advanced_layout.addWidget(widget)
        self.advanced.hide()
        self.advanced_toggle.toggled.connect(self.advanced.setVisible)
        settings.addWidget(self.advanced)
        settings.addStretch()
        self.start_button = button("Dịch && xuất phim tự động", self.start_generation, True)
        self.resume_button = button("Tiếp tục dịch đang dở", self.start_resume)
        self.resume_button.setVisible(False)
        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        settings_scroll.setFrameShape(QFrame.Shape.NoFrame)
        settings_scroll.setWidget(panel)
        settings_container = QWidget()
        settings_container.setFixedWidth(305)
        settings_outer = QVBoxLayout(settings_container)
        settings_outer.setContentsMargins(0, 0, 0, 0)
        settings_outer.addWidget(settings_scroll, 1)
        settings_outer.addWidget(self.resume_button)
        settings_outer.addWidget(self.start_button)
        top_layout.addWidget(settings_container)
        splitter.addWidget(top)

        bottom = QWidget()
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(0, 10, 0, 0)
        row = QHBoxLayout()
        self.count_label = label("Phụ đề  /  0 câu", "heading")
        row.addWidget(self.count_label)
        row.addStretch()
        self.import_button = button("Nhập SRT", self.import_srt)
        self.save_button = button("Lưu phụ đề", self.save_edits)
        self.dub_button = button("Tạo thuyết minh", self.start_dub)
        self.translate_button = button("Dịch lại theo hồ sơ", self.start_retranslate)
        for widget in (self.import_button, self.save_button, self.translate_button, self.dub_button):
            row.addWidget(widget)
        bottom_layout.addLayout(row)
        self.table = QTableWidget(0, 6)
        self.table.setMinimumHeight(150)
        self.table.setHorizontalHeaderLabels(
            ["Bắt đầu", "Kết thúc", "Thoại nguồn / bản tiếng Anh", "Vietsub", "Người nói", "Sắc thái"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(4, 130)
        self.table.setColumnWidth(5, 110)
        self.table.cellDoubleClicked.connect(lambda row, _: self._seek(int(self.cues[row].start * 1000)))
        self.table.itemChanged.connect(self._edited)
        bottom_layout.addWidget(self.table, 1)
        self.editor = bottom
        self.editor.hide()
        self.editor_toggle.toggled.connect(self.editor.setVisible)
        splitter.addWidget(bottom)
        splitter.setSizes([420, 220])
        layout.addWidget(splitter, 1)

        footer = QHBoxLayout()
        self.status = label("Chọn phim hoặc mở dự án đã lưu. Có thể nhập SRT để tạo giọng đọc ngay.", "muted")
        footer.addWidget(self.status, 1)
        self.cancel_button = button("Hủy xử lý", self.cancel_job)
        footer.addWidget(self.cancel_button)
        self.folder_button = button("Mở thư mục", self.open_folder)
        footer.addWidget(self.folder_button)
        layout.addLayout(footer)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        self.export_panel = QWidget()
        export_row = QHBoxLayout(self.export_panel)
        export_row.setContentsMargins(0, 0, 0, 0)
        self.burn = QCheckBox("Gắn phụ đề cứng vào hình")
        self.burn.setChecked(True)
        export_row.addWidget(self.burn)
        self.export_voice = QCheckBox("Kèm thuyết minh")
        self.export_voice.setChecked(True)
        export_row.addWidget(self.export_voice)
        export_row.addStretch()
        export_row.addWidget(label("Âm thanh gốc", "muted"))
        self.background_volume = QSlider(Qt.Orientation.Horizontal)
        self.background_volume.setRange(0, 100)
        self.background_volume.setValue(18)
        self.background_volume.setFixedWidth(100)
        self.background_volume.valueChanged.connect(
            lambda _: self._toggle_voice(self.preview_voice.isChecked())
        )
        export_row.addWidget(self.background_volume)
        self.export_button = button("Xuất video MP4", self.start_export, True)
        export_row.addWidget(self.export_button)
        layout.addWidget(self.export_panel)
        self.export_panel.hide()
        self.editor_toggle.toggled.connect(self.export_panel.setVisible)
        self.setCentralWidget(root)

    def _status(self, text: str, error: bool = False):
        self.status.setText(text)
        self.status.setStyleSheet("color: #ffadad;" if error else "color: #a6acbd;")

    def _refresh(self):
        busy = self.process is not None
        has_cues = bool(self.cues)
        for widget in (
            self.open_button,
            self.project_button,
            self.destination,
            self.language,
            self.model,
            self.translation_model,
            self.translation_device,
            self.api_config_button,
            self.make_voice,
            self.character_button,
            self.detect_speakers,
            self.context_mode,
            self.auto_export,
            self.douyin_button,
            self.bitrate,
            self.model_storage,
        ):
            widget.setEnabled(not busy)
        self.cleanup_button.setEnabled(not busy)
        self.start_button.setEnabled(self.source is not None and not busy)
        resume_info = self._available_resume_checkpoint() if not busy else None
        self.resume_button.setVisible(resume_info is not None)
        self.resume_button.setEnabled(resume_info is not None and not busy and not self.dirty)
        if resume_info is not None:
            done, total = resume_info
            self.resume_button.setText(f"Tiếp tục dịch (từ câu {done + 1}/{total})")
        self.import_button.setEnabled(self.source is not None and not busy)
        self.table.setEnabled(not busy)
        self.save_button.setEnabled(has_cues and not busy)
        self.dub_button.setEnabled(has_cues and not busy and (self.narration is None or self.dirty))
        self.translate_button.setEnabled(has_cues and not busy and all(c.source for c in self.cues))
        self.export_button.setEnabled(has_cues and not busy)
        self.cancel_button.setVisible(busy)
        self.cancel_button.setEnabled(busy)
        self.play_button.setEnabled(self.source is not None)
        self.preview_voice.setEnabled(self.narration is not None and not self.dirty)
        self.folder_button.setEnabled(self.project is not None or self.series_root is not None)
        self.count_label.setText(f"Phụ đề  /  {len(self.cues)} câu" + ("  ·  Chưa lưu" if self.dirty else ""))

    def _discard_edits(self) -> bool:
        if not self.dirty:
            return True
        return (
            QMessageBox.question(
                self,
                "Phụ đề chưa lưu",
                "Bỏ các chỉnh sửa chưa lưu để mở nội dung khác?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        )

    def _set_video(self, path: Path):
        self.series_root = None
        self.player.stop()
        self.voice_player.stop()
        self.source = path.resolve()
        self.file_label.setText(path.name)
        self.file_label.setToolTip(str(path))
        self.player.setSource(QUrl.fromLocalFile(str(self.source)))

    def open_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Mở phim", "", "Video (*.mp4 *.mkv *.mov *.avi *.webm *.m4v);;Tất cả (*)"
        )
        if not path or not self._discard_edits():
            return
        self.project, self.narration, self.duration = None, None, 0
        self.cues, self.starts, self.dirty = [], [], False
        self.memory = FilmMemory()
        self.preview_voice.setChecked(False)
        self.voice_player.setSource(QUrl())
        self.table.setRowCount(0)
        self.caption.setText("Chưa có phụ đề · Bấm Tạo bản dịch hoặc nhập SRT")
        self._set_video(Path(path))
        self._status("Đã mở phim. Chọn ngôn ngữ và bấm Tạo bản dịch.")
        self._refresh()

    def choose_output(self):
        path = QFileDialog.getExistingDirectory(self, "Thư mục lưu các dự án", str(self.output_root.parent))
        if path:
            self.output_root = Path(path)
            self.output_label.setText(path)
            self.output_label.setToolTip(path)

    def choose_model_storage(self):
        path = QFileDialog.getExistingDirectory(self, "Chọn nơi lưu model (app tạo thư mục models)",
                                                str(model_dir().parent))
        if path:
            self._start_job({"action": "move_models", "folder": path})

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Mở dự án Mây", str(self.output_root), "Mây (*.may.json)")
        if path and self._discard_edits():
            try:
                self._load_project(Path(path))
                self._status("Đã mở dự án. Nhấp đúp một dòng để tua đến câu đó.")
            except Exception as error:
                self._status(str(error), True)

    def _load_project(self, path: Path):
        source, duration, cues = load_project(path)
        if not source.is_file():
            raise ValueError("Không tìm thấy phim nguồn. Đưa phim về đường dẫn cũ rồi mở lại dự án.")
        self.project, self.duration, self.cues = path, duration, cues
        self.memory = load_memory(path)
        for cue in cues:
            self.memory.ensure(cue.speaker)
        self.dirty = False
        self._set_video(source)
        self._fill_table()
        narration = path.parent / "narration.wav"
        self._set_narration(narration if narration.exists() else None)
        self._refresh()

    def _fill_table(self):
        for cue in self.cues:
            self.memory.ensure(cue.speaker)
        self.table.blockSignals(True)
        try:
            self.table.setRowCount(len(self.cues))
            for row, cue in enumerate(self.cues):
                for col, value in enumerate([timestamp(cue.start), timestamp(cue.end), cue.source, cue.text]):
                    item = QTableWidgetItem(value)
                    item.setToolTip(value)
                    if col == 2:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.table.setItem(row, col, item)
                speakers = QComboBox()
                for key, person in self.memory.characters.items():
                    speakers.addItem(person.name or key, key)
                speakers.setCurrentIndex(speakers.findData(cue.speaker))
                speakers.setToolTip(
                    "Nhãn dự đoán theo giọng, không phải tên thật. Đoạn ngắn/thoại chồng có thể nhầm."
                )
                speakers.currentIndexChanged.connect(lambda _: self._edited(None))
                self.table.setCellWidget(row, 4, speakers)
                emotion = QComboBox()
                for key, title in EMOTIONS.items():
                    emotion.addItem(title, key)
                emotion.setCurrentIndex(emotion.findData(cue.emotion))
                emotion.currentIndexChanged.connect(lambda _: self._edited(None))
                self.table.setCellWidget(row, 5, emotion)
                self.table.setRowHeight(row, 46)
        finally:
            self.table.blockSignals(False)
        self.starts = [cue.start for cue in self.cues]

    def _edited(self, _):
        self.dirty = True
        self.preview_voice.setChecked(False)
        self.voice_player.stop()
        self._status("Phụ đề đã đổi. Lưu rồi tạo lại giọng đọc để khớp bản mới.")
        self._refresh()

    def _table_cues(self) -> list[Cue]:
        cues = [
            Cue(
                parse_timestamp(self.table.item(row, 0).text()),
                parse_timestamp(self.table.item(row, 1).text()),
                self.table.item(row, 3).text().strip(),
                self.table.item(row, 2).text(),
                self.table.cellWidget(row, 4).currentData(),
                self.table.cellWidget(row, 5).currentData(),
                self.cues[row].confidence,
            )
            for row in range(self.table.rowCount())
        ]
        validate_cues(cues)
        if any(c.end > self.duration + 0.5 for c in cues):
            raise ValueError("Có phụ đề vượt quá thời lượng phim.")
        return cues

    def save_edits(self) -> bool:
        try:
            cues = self._table_cues()
            if self.dirty or self.project is None:
                workspace = create_workspace(self.output_root, self.source)
                save_subtitles(workspace, self.source, self.duration, cues, self.memory)
                self.project = workspace / "project.may.json"
                self._set_narration(None)
            self.cues, self.dirty = cues, False
            self.starts = [cue.start for cue in cues]
            self._status(f"Đã lưu: {self.project.parent / 'vietsub.srt'}")
            self._refresh()
            return True
        except Exception as error:
            self._status(str(error), True)
            return False

    def import_srt(self):
        if self.duration <= 0:
            self._status("Đang đọc thời lượng phim. Hãy đợi trình xem tải xong.", True)
            return
        path, _ = QFileDialog.getOpenFileName(self, "Nhập phụ đề tiếng Việt", "", "SubRip (*.srt)")
        if not path or not self._discard_edits():
            return
        try:
            cues = parse_srt(Path(path).read_text(encoding="utf-8-sig"))
            if any(c.end > self.duration + 0.5 for c in cues):
                raise ValueError("Phụ đề dài hơn phim đã chọn. Hãy kiểm tra đúng file.")
            self.cues, self.dirty = cues, True
            self._fill_table()
            self.save_edits()
        except Exception as error:
            self._status(str(error), True)

    def _set_narration(self, path: Path | None):
        self.voice_player.stop()
        self.preview_voice.setChecked(False)
        self.narration = path
        self.voice_player.setSource(QUrl.fromLocalFile(str(path)) if path else QUrl())
        self._refresh()

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _playback(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText("Tạm dừng" if playing else "Phát")
        if self.preview_voice.isChecked() and self.narration:
            if playing:
                self.voice_player.setPosition(self.player.position())
                self.voice_player.play()
            else:
                self.voice_player.pause()

    def _toggle_voice(self, enabled: bool):
        self.audio.setVolume(self.background_volume.value() / 100 if enabled else 1)
        if enabled and self.narration:
            self.voice_player.setPosition(self.player.position())
            if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                self.voice_player.play()
        else:
            self.voice_player.pause()

    def _duration(self, milliseconds: int):
        self.seek.setRange(0, milliseconds)
        if milliseconds > 0:
            self.duration = milliseconds / 1000

    def _seek(self, milliseconds: int):
        self.player.setPosition(milliseconds)
        self.voice_player.setPosition(milliseconds)

    def _position(self, milliseconds: int):
        if not self.seek.isSliderDown():
            self.seek.setValue(milliseconds)
        self.clock.setText(timestamp(milliseconds / 1000)[:-4] + " / " + timestamp(self.duration)[:-4])
        index = bisect.bisect_right(self.starts, milliseconds / 1000) - 1
        text = self.cues[index].text if index >= 0 and milliseconds / 1000 < self.cues[index].end else ""
        self.caption.setText(text or ("" if self.cues else "Chưa có phụ đề"))
        if self.preview_voice.isChecked() and abs(self.voice_player.position() - milliseconds) > 250:
            self.voice_player.setPosition(milliseconds)

    def _ensure_translation_ready(self) -> bool:
        if self.translation_model.currentData() != "api":
            return True
        from .core.api_translator import api_is_configured

        if api_is_configured():
            return True
        self.edit_translation_api()
        return api_is_configured()

    def _available_resume_checkpoint(self) -> tuple[int, int] | None:
        if not self.project or not self.source or not self.cues:
            return None
        progress = self.project.parent / "context-progress.json"
        if not progress.is_file() or not self.project.is_file():
            return None
        try:
            import hashlib

            state = json.loads(progress.read_text(encoding="utf-8"))
            completed = state.get("completed")
            expected = state.get("project_sha256")
            if type(completed) is not int or not 0 <= completed < len(self.cues):
                return None
            actual = hashlib.sha256(self.project.read_bytes()).hexdigest()
            if expected != actual:
                return None
            return completed, len(self.cues)
        except Exception:
            return None

    def start_resume(self):
        info = self._available_resume_checkpoint()
        if not info or not self.source or not self.project or not self._ensure_translation_ready():
            return
        completed, _ = info
        self._start_job(
            {
                "action": "generate",
                "source": str(self.source),
                "output": str(self.output_root),
                "resume_project": str(self.project),
                "completed": completed,
                "model": self.model.currentData(),
                "translation_model": self.translation_model.currentData(),
                "translation_device": self.translation_device.currentData(),
                "language": self.language.currentData(),
                "narration": self.make_voice.isChecked(),
                "speakers": self.detect_speakers.isChecked(),
                "context": self.context_mode.isChecked(),
                "auto_export": self.auto_export.isChecked(),
                "burn": self.burn.isChecked(),
                "cleanup": self.cleanup,
                "original_volume": self.background_volume.value() / 100,
                "video_bitrate_mbps": self.bitrate.currentData(),
            }
        )

    def start_generation(self):
        if not self.source or not self._discard_edits() or not self._ensure_translation_ready():
            return
        self._start_job(
            {
                "action": "generate",
                "source": str(self.source),
                "output": str(self.output_root),
                "model": self.model.currentData(),
                "translation_model": self.translation_model.currentData(),
                "translation_device": self.translation_device.currentData(),
                "language": self.language.currentData(),
                "narration": self.make_voice.isChecked(),
                "speakers": self.detect_speakers.isChecked(),
                "context": self.context_mode.isChecked(),
                "auto_export": self.auto_export.isChecked(),
                "burn": self.burn.isChecked(),
                "cleanup": self.cleanup,
                "original_volume": self.background_volume.value() / 100,
                "video_bitrate_mbps": self.bitrate.currentData(),
                "memory": self.memory.to_dict(),
            }
        )

    def start_douyin(self):
        from PySide6.QtWidgets import QDialog

        from .douyin_dialog import DouyinDialog

        if self.process or not self._discard_edits():
            return
        dialog = DouyinDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.douyin_cookies = dialog.cookies.text()
        if dialog.queue:
            self._start_job({"action": "douyin_series", "queue": dialog.queue,
                             "cookiefile": self.douyin_cookies})
        else:
            self.douyin_scan = None
            self._start_job({"action": "douyin_scan", "links": dialog.links,
                             "cookiefile": self.douyin_cookies})

    def _review_douyin(self):
        from PySide6.QtWidgets import QDialog

        from .douyin_dialog import EpisodeDialog

        episodes, self.douyin_scan = self.douyin_scan, None
        if not episodes or self.process:
            return
        dialog = EpisodeDialog(episodes, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._start_job({
                "action": "douyin_series", "episodes": dialog.selected(),
                "output": str(self.output_root), "cookiefile": self.douyin_cookies,
                "settings": {"model": self.model.currentData(), "language": self.language.currentData(),
                             "translation_model": self.translation_model.currentData(),
                             "translation_device": self.translation_device.currentData(),
                             "narration": self.make_voice.isChecked(),
                             "speakers": self.detect_speakers.isChecked(), "context": self.context_mode.isChecked(),
                             "burn": self.burn.isChecked(), "cleanup": self.cleanup,
                             "video_bitrate_mbps": self.bitrate.currentData(),
                             "original_volume": self.background_volume.value() / 100},
            })

    def start_dub(self):
        if self.save_edits():
            self._start_job({
                "action": "dub",
                "project": str(self.project),
                "translation_model": self.translation_model.currentData(),
                "translation_device": self.translation_device.currentData(),
            })

    def edit_translation_api(self):
        from .api_dialog import TranslationApiDialog

        TranslationApiDialog(self).exec()

    def edit_cleanup(self):
        from PySide6.QtWidgets import QDialog

        from .cleanup_dialog import CleanupDialog

        self.player.pause()
        image = self.video.videoSink().videoFrame().toImage()
        dialog = CleanupDialog(self.cleanup, image, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.cleanup = dialog.value()
            if self.cleanup.get("subtitle_band"):
                self.burn.setChecked(True)
            enabled = []
            if self.cleanup.get("subtitle_band"):
                enabled.append("Blur chữ gốc" if self.cleanup["subtitle_band"].get("mode") == "blur" else "Che chữ gốc")
            if self.cleanup.get("branding"):
                enabled.append("Logo MÂY SUB")
            if self.cleanup.get("logos"):
                enabled.append("Xóa logo gốc")
            self.cleanup_summary.setText(" · ".join(enabled or ["Đã tắt blur và logo kênh"])
                                         + "\nGiữ độ phân giải gốc · Chất lượng cao")

    def start_retranslate(self):
        if self.save_edits() and self._ensure_translation_ready():
            self._start_job(
                {
                    "action": "retranslate",
                    "project": str(self.project),
                    "output": str(self.output_root),
                    "translation_model": self.translation_model.currentData(),
                    "translation_device": self.translation_device.currentData(),
                }
            )

    def edit_characters(self):
        from PySide6.QtWidgets import QDialog

        from .character_dialog import CharacterDialog

        for cue in self.cues:
            self.memory.ensure(cue.speaker)
        dialog = CharacterDialog(self.memory, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.memory = dialog.memory
            if self.cues:
                # Preserve edits currently in the table when changing profile metadata.
                self.cues = self._table_cues()
                self._fill_table()
                self._edited(None)

    def start_export(self):
        if not self.save_edits():
            return
        if self.export_voice.isChecked() and not self.narration:
            self._status("Chưa có giọng đọc. Bấm Tạo thuyết minh hoặc bỏ chọn Kèm thuyết minh.", True)
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Xuất video", str(self.project.parent / "phim-vietsub.mp4"), "MP4 (*.mp4)"
        )
        if not path:
            return
        target = Path(path).with_suffix(".mp4")
        if target.exists() or target.resolve() == self.source.resolve():
            self._status("Tên file đã tồn tại. Chọn tên khác để giữ bản cũ.", True)
            return
        self.player.pause()
        self._start_job(
            {
                "action": "export",
                "source": str(self.source),
                "subtitles": str(self.project.parent / "vietsub.srt"),
                "target": str(target),
                "narration": str(self.narration) if self.export_voice.isChecked() else None,
                "burn": self.burn.isChecked(),
                "cleanup": self.cleanup,
                "original_volume": self.background_volume.value() / 100,
                "video_bitrate_mbps": self.bitrate.currentData(),
            }
        )

    def _start_job(self, config: dict):
        if self.process is not None:
            return
        self.player.pause()
        descriptor, path = tempfile.mkstemp(prefix="may-job-", suffix=".json", dir=data_dir())
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            json.dump(config, file, ensure_ascii=False)
        self.request_file = Path(path)
        self.buffer, self.saw_error, self.saw_done, self.cancelled = b"", False, False, False
        self.progress.setValue(0)
        self.process = QProcess(self)
        executable = Path(sys.executable)
        if executable.stem.lower() == "pythonw":
            executable = executable.with_name("python.exe")
        self.process.setProgram(str(executable))
        self.process.setArguments(["-X", "utf8", "-u", "-m", "may_cinema.worker", path])
        self.process.readyReadStandardOutput.connect(self._read_worker)
        self.process.readyReadStandardError.connect(
            lambda: self.process and self.process.readAllStandardError()
        )
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._process_error)
        self.process.start()
        self._status("Đang chuẩn bị… Bạn có thể hủy bất kỳ lúc nào.")
        self._refresh()

    def _read_worker(self):
        if not self.process:
            return
        self.buffer += bytes(self.process.readAllStandardOutput())
        while b"\n" in self.buffer:
            line, self.buffer = self.buffer.split(b"\n", 1)
            try:
                event = json.loads(line)
            except (ValueError, UnicodeDecodeError):
                continue
            self._worker_event(event)

    def _worker_event(self, event: dict):
        kind = event.get("event")
        if kind == "progress":
            self._status(event["message"])
            self.progress.setValue(round(event["fraction"] * 1000))
        elif kind == "subtitles":
            self._load_project(Path(event["project"]))
        elif kind == "narration":
            self._set_narration(Path(event["path"]))
        elif kind == "exported":
            self._status(f"Đã xuất video: {event['path']}")
        elif kind == "models_moved":
            self.model_storage.setToolTip(event["path"])
            self._status(f"Đã chuyển model sang: {event['path']}. Tác vụ sau dùng thư mục mới.")
        elif kind == "douyin_list":
            self.douyin_scan = event["episodes"]
            self._status(f"Đọc được {len(self.douyin_scan)} video; đang chuẩn bị danh sách…")
        elif kind == "series_started":
            self.series_root = Path(event["path"])
            self._refresh()
        elif kind == "series_episode":
            if event["status"] == "failed":
                self._status(f"Tập {event['number']}/{event['total']} lỗi: {event['error']}", True)
        elif kind == "series_summary":
            self.series_root = Path(event["path"])
            self._status(f"Đã xuất {event['completed']}/{event['total']} tập · {event['failed']} tập lỗi",
                         bool(event["failed"]))
        elif kind == "error":
            self.saw_error = True
            self._status(event["message"], True)
        elif kind == "done":
            self.saw_done = True
            self.progress.setValue(1000)

    def _process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.saw_error = True
            self._status(
                "Không khởi động được tiến trình AI. Chạy lại desktop/start.ps1 để kiểm tra cài đặt.", True
            )
            self._finished(-1, QProcess.ExitStatus.CrashExit)

    def _finished(self, code, _):
        self._read_worker()
        process, self.process = self.process, None
        if process:
            process.deleteLater()
        if self.request_file:
            self.request_file.unlink(missing_ok=True)
            self.request_file = None
        if self.cancelled:
            self._status("Đã hủy. Phụ đề hoàn thành trước đó vẫn được giữ trong thư mục dự án.")
        elif not self.saw_error and (code != 0 or not self.saw_done):
            self._status(
                "Tiến trình AI dừng bất thường. Có thể thiếu RAM; thử model Tiny và đoạn phim ngắn.", True
            )
        self._refresh()
        if self.close_after_job:
            self.dirty = False
            self.close()
        elif code == 0 and self.saw_done and not self.saw_error and not self.cancelled and self.douyin_scan:
            QTimer.singleShot(0, self._review_douyin)

    def cancel_job(self):
        if not self.process:
            return
        self.cancelled = True
        self.cancel_button.setEnabled(False)
        self._status("Đang dừng tiến trình xử lý…")
        pid = self.process.processId()
        if os.name == "nt" and pid:
            # Only the exact owned worker and its FFmpeg children are terminated.
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    check=False,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    capture_output=True,
                    timeout=10,
                )
            except (OSError, subprocess.TimeoutExpired):
                if self.process:
                    self.process.kill()
        else:
            self.process.terminate()
            process = self.process
            QTimer.singleShot(3000, lambda: process.kill() if self.process is process else None)

    def open_folder(self):
        if self.series_root:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.series_root)))
        elif self.project:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.project.parent)))

    def closeEvent(self, event):
        if self.process:
            answer = QMessageBox.question(
                self,
                "Đang xử lý phim",
                "Hủy tác vụ đang chạy và đóng Mây Cinema?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.close_after_job = True
                self.cancel_job()
            event.ignore()
        elif self._discard_edits():
            self.player.stop()
            self.voice_player.stop()
            event.accept()
        else:
            event.ignore()


def configure_application(app: QApplication) -> None:
    # The Windows offscreen Qt platform does not enumerate system fonts.
    if os.name == "nt" and not QFontDatabase.families():
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / name))
    app.setApplicationName("Mây Cinema")
    app.setOrganizationName("MayCinema")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "assets" / "icon.svg")))


def run_app(resume_config: dict | None = None) -> int:
    app = QApplication(sys.argv)
    configure_application(app)
    window = MainWindow()
    window.show()
    frame = window.frameGeometry()
    frame.moveCenter(window.screen().availableGeometry().center())
    window.move(frame.topLeft())
    if resume_config:
        QTimer.singleShot(0, lambda: window._start_job(resume_config))
    return app.exec()
