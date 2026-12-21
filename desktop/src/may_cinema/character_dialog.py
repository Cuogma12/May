from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
)

from .core.characters import VOICES, FilmMemory, glossary_from_text


class CharacterDialog(QDialog):
    """Optional overrides; automatic processing never opens this dialog."""

    def __init__(self, memory: FilmMemory, parent=None):
        super().__init__(parent)
        self.memory = FilmMemory.from_dict(memory.to_dict())
        self.setWindowTitle("Hồ sơ phim & nhân vật · tùy chọn")
        self.resize(800, 540)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Có thể để trống: chế độ tự động dùng nhãn Nhân vật 1, 2… và giọng riêng."))
        tabs = QTabWidget()
        self.people = QTableWidget(len(self.memory.characters), 4)
        self.people.setHorizontalHeaderLabels(["Mã", "Tên hiển thị", "Giọng tiếng Việt", "Xưng hô / ghi chú"])
        self.people.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row, person in enumerate(self.memory.characters.values()):
            for col, value in ((0, person.id), (1, person.name), (3, person.notes)):
                item = QTableWidgetItem(value)
                if col == 0:
                    from PySide6.QtCore import Qt

                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.people.setItem(row, col, item)
            voices = QComboBox()
            for key, title in VOICES.items():
                voices.addItem(title, key)
            voices.setCurrentIndex(voices.findData(person.voice))
            self.people.setCellWidget(row, 2, voices)
            self.people.setRowHeight(row, 42)
        tabs.addTab(self.people, "Nhân vật")
        self.synopsis = QPlainTextEdit(memory.synopsis)
        self.synopsis.setPlaceholderText("Bối cảnh phim (không bắt buộc)")
        tabs.addTab(self.synopsis, "Bối cảnh")
        self.relationships = QPlainTextEdit(memory.relationships)
        self.relationships.setPlaceholderText("Ví dụ: speaker_1 là anh của speaker_2; xưng anh/em.")
        tabs.addTab(self.relationships, "Quan hệ / xưng hô")
        self.glossary = QPlainTextEdit("\n".join(f"{k} = {v}" for k, v in memory.glossary.items()))
        self.glossary.setPlaceholderText("Mỗi dòng: tên gốc = tên tiếng Việt")
        tabs.addTab(self.glossary, "Tên riêng / thuật ngữ")
        story = QPlainTextEdit(memory.scene_memory)
        story.setReadOnly(True)
        tabs.addTab(story, "Ngữ cảnh AI đang nhớ")
        layout.addWidget(tabs)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _save(self):
        try:
            self.memory.synopsis = self.synopsis.toPlainText().strip()
            self.memory.relationships = self.relationships.toPlainText().strip()
            self.memory.glossary = glossary_from_text(self.glossary.toPlainText())
            for row in range(self.people.rowCount()):
                person = self.memory.characters[self.people.item(row, 0).text()]
                person.name = self.people.item(row, 1).text().strip()
                person.voice = self.people.cellWidget(row, 2).currentData()
                person.notes = self.people.item(row, 3).text().strip()
            self.memory.validate()
            self.accept()
        except ValueError as error:
            QMessageBox.warning(self, "Kiểm tra hồ sơ", str(error))
