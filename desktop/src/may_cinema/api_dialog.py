"""Optional dialog to configure an OpenAI-compatible API key/model for fast translation."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .core.api_translator import API_PRESETS, load_api_config, save_api_config, test_api_connection


class TranslationApiDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cấu hình API dịch")
        self.setMinimumWidth(460)
        cfg = load_api_config()

        layout = QVBoxLayout(self)
        note = QLabel(
            "API key chỉ lưu cục bộ trên máy (translation-api.json), "
            "không lưu vào file dự án hay log. Có thể dùng Gemini, DeepSeek, OpenAI, Groq, OpenRouter hoặc Ollama."
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        form = QFormLayout()
        self.provider = QComboBox()
        for key, spec in API_PRESETS.items():
            self.provider.addItem(spec["label"], key)
        idx = self.provider.findData(cfg["provider"])
        self.provider.setCurrentIndex(max(0, idx))
        form.addRow("Nhà cung cấp", self.provider)

        self.base_url = QLineEdit(cfg["base_url"])
        self.base_url.setPlaceholderText("https://generativelanguage.googleapis.com/v1beta/openai")
        form.addRow("Base URL", self.base_url)

        self.model = QLineEdit(cfg["model"])
        self.model.setPlaceholderText("gemini-2.5-flash")
        form.addRow("Model", self.model)

        self.api_key = QLineEdit(cfg["api_key"])
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText("Để trống nếu dùng Ollama local hoặc biến MAY_TRANSLATE_API_KEY")
        form.addRow("API Key", self.api_key)

        layout.addLayout(form)

        row = QHBoxLayout()
        self.test_button = QPushButton("Kiểm tra kết nối")
        self.test_button.clicked.connect(self._test_connection)
        self.test_status = QLabel("")
        self.test_status.setWordWrap(True)
        row.addWidget(self.test_button)
        row.addWidget(self.test_status, 1)
        layout.addLayout(row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.provider.currentIndexChanged.connect(self._apply_preset)

    def _apply_preset(self):
        key = self.provider.currentData()
        spec = API_PRESETS.get(key)
        if spec:
            self.base_url.setText(spec["base_url"])
            self.model.setText(spec["model"])

    def _current_config(self) -> dict[str, str]:
        return {
            "provider": str(self.provider.currentData() or "gemini"),
            "base_url": self.base_url.text().strip(),
            "model": self.model.text().strip(),
            "api_key": self.api_key.text().strip(),
        }

    def _test_connection(self):
        self.test_button.setEnabled(False)
        self.test_status.setText("Đang kiểm tra…")
        try:
            reply = test_api_connection(self._current_config())
            self.test_status.setText(f"OK → “{reply}”")
        except Exception as error:
            self.test_status.setText(f"Lỗi: {error}")
        finally:
            self.test_button.setEnabled(True)

    def _save(self):
        try:
            save_api_config(self._current_config())
        except Exception as error:
            QMessageBox.warning(self, "Không lưu được cấu hình API", str(error))
            return
        self.accept()
