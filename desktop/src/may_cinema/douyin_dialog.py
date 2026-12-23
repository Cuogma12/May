from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .core.douyin import parse_links


class DouyinDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tải bộ Douyin")
        self.resize(600, 450)
        self.links = []
        self.queue = ""
        layout = QVBoxLayout(self)
        hint = QLabel("Dán các link tập theo thứ tự, hoặc link tuyển tập nếu bộ tải hỗ trợ. "
                      "Một link video chỉ lấy tập đó, chưa tự tìm các tập cùng bộ. "
                      "Bạn sẽ được xem danh sách trước khi tải và dịch.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Dán link hoặc toàn bộ đoạn chia sẻ Douyin tại đây…")
        layout.addWidget(self.text)
        layout.addWidget(QLabel("Cookies (tùy chọn, file Netscape từ tài khoản của bạn)"))
        cookie_row = QHBoxLayout()
        self.cookies = QLineEdit()
        self.cookies.setReadOnly(True)
        cookie_row.addWidget(self.cookies, 1)
        choose = QPushButton("Chọn file…")
        choose.clicked.connect(self.choose_cookies)
        cookie_row.addWidget(choose)
        clear = QPushButton("Bỏ chọn")
        clear.clicked.connect(self.cookies.clear)
        cookie_row.addWidget(clear)
        layout.addLayout(cookie_row)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color: #ffadad")
        layout.addWidget(self.error)
        resume = QPushButton("Tiếp tục bộ đang dở…")
        resume.clicked.connect(self.resume_queue)
        layout.addWidget(resume)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Đọc danh sách tập")
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def choose_cookies(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn cookies Netscape", "", "Cookies (*.txt);;Tất cả (*)")
        if path:
            self.cookies.setText(path)

    def submit(self):
        try:
            self.links = parse_links(self.text.toPlainText())
            self.accept()
        except ValueError as error:
            self.error.setText(str(error))

    def resume_queue(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn hàng đợi đang dở", "", "Hàng đợi (hang-doi.json)")
        if path:
            self.queue = path
            self.accept()


class EpisodeDialog(QDialog):
    def __init__(self, episodes, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Chọn các tập cần tải và dịch")
        self.resize(650, 480)
        layout = QVBoxLayout(self)
        self.hint = QLabel(f"Đọc được {len(episodes)} video. Kiểm tra đủ tập; kéo để đổi thứ tự, bỏ tick để bỏ tập.")
        if len(episodes) == 1:
            self.hint.setText("Chỉ đọc được 1 video. Đây chưa phải xác nhận đủ bộ. "
                              "Quay lại để thêm link các tập khác, hoặc tải riêng video này.")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.items = QListWidget()
        self.items.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        for episode in episodes:
            item = QListWidgetItem(episode["title"])
            item.setToolTip(episode["url"])
            item.setData(Qt.ItemDataRole.UserRole, episode)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.items.addItem(item)
        layout.addWidget(self.items)
        self.error = QLabel()
        self.error.setStyleSheet("color: #ffadad")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Tải & dịch các tập đã chọn")
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected(self):
        return [self.items.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.items.count())
                if self.items.item(i).checkState() == Qt.CheckState.Checked]

    def submit(self):
        if self.selected():
            self.accept()
        else:
            self.error.setText("Chọn ít nhất một tập.")
