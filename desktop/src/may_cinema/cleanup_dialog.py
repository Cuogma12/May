from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .core.media import branding_asset


class MaskPreview(QWidget):
    selected = Signal(dict)

    def __init__(self, image: QImage, parent=None):
        super().__init__(parent)
        self.image = image
        self.cleanup = {}
        self.select_logo = False
        self.drag_start = None
        self.drag_end = None
        self.setMinimumSize(440, 210)

    def image_rect(self):
        ratio = self.image.width() / self.image.height() if not self.image.isNull() else 16 / 9
        width = min(self.width(), self.height() * ratio)
        height = width / ratio
        return QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#111318"))
        frame = self.image_rect()
        if not self.image.isNull():
            painter.drawImage(frame, self.image)
        else:
            painter.setPen(QColor("#9297a8"))
            painter.drawText(frame, Qt.AlignmentFlag.AlignCenter, "Phát rồi tạm dừng phim để xem khung hình thật")

        def region(x, y, width, height):
            return QRectF(
                frame.left() + frame.width() * x / 100,
                frame.top() + frame.height() * y / 100,
                frame.width() * width / 100,
                frame.height() * height / 100,
            )

        band = self.cleanup.get("subtitle_band")
        if band:
            box = region(0, 100 - band["bottom"] - band["height"], 100, band["height"])
            if band.get("mode") == "blur" and not self.image.isNull():
                y = round(self.image.height() * (100 - band["bottom"] - band["height"]) / 100)
                h = max(1, round(self.image.height() * band["height"] / 100))
                crop = self.image.copy(0, y, self.image.width(), h)
                small = crop.scaled(max(1, crop.width() // 24), max(1, crop.height() // 24),
                                    Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                painter.drawImage(box, small)
            else:
                painter.fillRect(box, QColor("black"))
        for logo in self.cleanup.get("logos", []):
            rect = region(*(logo[k] for k in ("x", "y", "width", "height")))
            if self.cleanup.get("logo_mode") == "delogo":
                painter.fillRect(rect, QColor(185, 160, 255, 70))
                painter.setPen(QPen(QColor("#b9a0ff"), 2))
                painter.drawRect(rect)
            else:
                painter.fillRect(rect, QColor("black"))
        if band:
            painter.setPen(QColor("white"))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, "Phụ đề tiếng Việt (minh họa)")
        brand = self.cleanup.get("branding")
        if brand:
            logo_image = QImage(str(branding_asset()))
            if not logo_image.isNull():
                width = brand["width"]
                height = width * frame.width() / frame.height() * logo_image.height() / logo_image.width()
                corner, margin = brand["corner"], brand["margin"]
                x = 100 - margin - width if corner.endswith("r") else margin
                y = 100 - margin - height if corner.startswith("b") else margin
                painter.drawImage(region(x, y, width, height), logo_image)
        if self.drag_start is not None and self.drag_end is not None:
            painter.setPen(QPen(QColor("#b9a0ff"), 2))
            painter.drawRect(QRectF(self.drag_start, self.drag_end).normalized())

    def mousePressEvent(self, event):
        if self.select_logo and event.button() == Qt.MouseButton.LeftButton:
            if self.image_rect().contains(event.position()):
                self.drag_start = self.drag_end = event.position()
                self.update()

    def mouseMoveEvent(self, event):
        if self.drag_start is not None:
            frame = self.image_rect()
            self.drag_end = QPointF(
                max(frame.left(), min(frame.right(), event.position().x())),
                max(frame.top(), min(frame.bottom(), event.position().y())),
            )
            self.update()

    def mouseReleaseEvent(self, event):
        if self.drag_start is not None and event.button() == Qt.MouseButton.LeftButton:
            self.mouseMoveEvent(event)
            box = QRectF(self.drag_start, self.drag_end).normalized()
            frame = self.image_rect()
            self.drag_start = self.drag_end = None
            if box.width() >= 3 and box.height() >= 3:
                self.selected.emit({
                    "x": (box.left() - frame.left()) / frame.width() * 100,
                    "y": (box.top() - frame.top()) / frame.height() * 100,
                    "width": box.width() / frame.width() * 100,
                    "height": box.height() / frame.height() * 100,
                })
            self.update()


class CleanupDialog(QDialog):
    def __init__(self, cleanup: dict, image: QImage, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Che chữ gốc và xóa logo")
        outer = QVBoxLayout(self)
        note = QLabel(
            "Xóa logo cố định ở bất kỳ góc nào bằng cách khoanh vùng nhỉnh hơn logo. "
            "Hòa nền có thể còn vệt trên cảnh nhiều chi tiết. Hình dưới minh họa vị trí; "
            "kết quả áp dụng khi xuất MP4, không sửa phim gốc."
        )
        note.setWordWrap(True)
        outer.addWidget(note)
        self.preview = MaskPreview(image)
        outer.addWidget(self.preview)
        controls = QWidget()
        layout = QVBoxLayout(controls)
        band = cleanup.get("subtitle_band") or {"height": 12, "bottom": 5, "mode": "blur"}
        self.band = QGroupBox("Che chữ Trung và đặt vietsub lên vùng che")
        self.band.setCheckable(True)
        self.band.setChecked(bool(cleanup.get("subtitle_band")))
        form = QFormLayout(self.band)
        self.band_height = self.percent(band["height"], 2, 45)
        self.band_bottom = self.percent(band["bottom"], 0, 55)
        form.addRow("Chiều cao vùng che", self.band_height)
        form.addRow("Cách đáy phim", self.band_bottom)
        self.band_mode = QComboBox()
        self.band_mode.addItem("Làm mờ (blur)", "blur")
        self.band_mode.addItem("Che nền đen", "black")
        self.band_mode.setCurrentIndex(max(0, self.band_mode.findData(band.get("mode", "black"))))
        form.addRow("Cách che chữ", self.band_mode)
        layout.addWidget(self.band)
        self.branding = QGroupBox("Gắn logo MÂY SUB")
        self.branding.setCheckable(True)
        self.branding.setChecked(bool(cleanup.get("branding")))
        branding = cleanup.get("branding") or {"width": 16, "corner": "tr", "margin": 2}
        form = QFormLayout(self.branding)
        self.brand_corner = QComboBox()
        for title, corner in (("Trên phải", "tr"), ("Trên trái", "tl"), ("Dưới phải", "br"), ("Dưới trái", "bl")):
            self.brand_corner.addItem(title, corner)
        self.brand_corner.setCurrentIndex(max(0, self.brand_corner.findData(branding["corner"])))
        self.brand_width = self.percent(branding["width"], 4, 40)
        self.brand_margin = self.percent(branding["margin"], 0, 15)
        form.addRow("Vị trí", self.brand_corner)
        form.addRow("Chiều rộng logo", self.brand_width)
        form.addRow("Cách mép", self.brand_margin)
        layout.addWidget(self.branding)
        self.logo = QGroupBox("Xóa logo · kéo khoanh vùng trên hình xem trước")
        self.logo.setCheckable(True)
        self.logo.setChecked(bool(cleanup.get("logos")))
        form = QFormLayout(self.logo)
        self.logo_mode = QComboBox()
        self.logo_mode.addItem("Hòa nền xung quanh", "delogo")
        self.logo_mode.addItem("Che bằng màu đen", "black")
        self.logo_mode.setCurrentIndex(max(0, self.logo_mode.findData(cleanup.get("logo_mode", "delogo"))))
        form.addRow("Cách xóa", self.logo_mode)
        self.corner = QComboBox()
        for title, corner in (("Tự khoanh vùng", "custom"), ("Trên trái", "tl"), ("Trên phải", "tr"),
                              ("Dưới trái", "bl"), ("Dưới phải", "br")):
            self.corner.addItem(title, corner)
        form.addRow("Chọn nhanh góc", self.corner)
        rect = next(iter(cleanup.get("logos", [])), {"x": 80, "y": 3, "width": 18, "height": 12})
        self.fields = {}
        for key, title in (("x", "Từ mép trái"), ("y", "Từ mép trên"), ("width", "Chiều rộng"), ("height", "Chiều cao")):
            field = self.percent(rect[key], 0 if key in ("x", "y") else 0.1, 100)
            self.fields[key] = field
            form.addRow(title, field)
        layout.addWidget(self.logo)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(controls)
        scroll.setMinimumHeight(160)
        outer.addWidget(scroll, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)
        self.resize(650, min(780, self.screen().availableGeometry().height() - 60))
        self.band.toggled.connect(self.refresh)
        self.logo.toggled.connect(self.refresh)
        self.logo_mode.currentIndexChanged.connect(self.refresh)
        self.band_mode.currentIndexChanged.connect(self.refresh)
        self.branding.toggled.connect(self.refresh)
        self.brand_corner.currentIndexChanged.connect(self.refresh)
        self.corner.activated.connect(self.select_corner)
        for field in (self.band_height, self.band_bottom, self.brand_width, self.brand_margin, *self.fields.values()):
            field.valueChanged.connect(self.refresh)
        self.preview.selected.connect(self.select_logo)
        self.refresh()

    @staticmethod
    def percent(value, minimum, maximum):
        field = QDoubleSpinBox()
        field.setRange(minimum, maximum)
        field.setDecimals(2)
        field.setSuffix(" %")
        field.setValue(value)
        return field

    def select_logo(self, rect):
        # Set coordinates together before constraining widths and heights.
        for key, field in self.fields.items():
            field.blockSignals(True)
            field.setMaximum(100)
            field.setValue(rect[key])
            field.blockSignals(False)
        self.refresh()

    def select_corner(self):
        corner = self.corner.currentData()
        if corner == "custom":
            return
        width, height = min(98, self.fields["width"].value()), min(98, self.fields["height"].value())
        self.select_logo({
            "x": 1 if corner.endswith("l") else 99 - width,
            "y": 1 if corner.startswith("t") else 99 - height,
            "width": width, "height": height,
        })

    def value(self):
        result = {}
        if self.band.isChecked():
            result["subtitle_band"] = {"height": self.band_height.value(), "bottom": self.band_bottom.value(),
                                       "mode": self.band_mode.currentData()}
        if self.branding.isChecked():
            result["branding"] = {"width": self.brand_width.value(), "corner": self.brand_corner.currentData(),
                                  "margin": self.brand_margin.value()}
        if self.logo.isChecked():
            result["logo_mode"] = self.logo_mode.currentData()
            result["logos"] = [{key: field.value() for key, field in self.fields.items()}]
        return result

    def refresh(self):
        self.band_bottom.setMaximum(100 - self.band_height.value())
        self.fields["x"].setMaximum(99.9)
        self.fields["y"].setMaximum(99.9)
        self.fields["width"].setMaximum(round(100 - self.fields["x"].value(), 2))
        self.fields["height"].setMaximum(round(100 - self.fields["y"].value(), 2))
        self.preview.cleanup = self.value()
        self.preview.select_logo = self.logo.isChecked()
        self.preview.update()
