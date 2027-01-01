"""Transparent Point-and-Select Overlay for choosing screen region / objects 1 & 2."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class PointerSelectionOverlay(QWidget):
    """Fullscreen translucent overlay allowing user to drag-select a target region (Press Esc to cancel)."""

    region_selected = Signal(int, int, int, int, int)  # label_index, x, y, width, height

    def __init__(self, label_index: int = 1, parent=None) -> None:
        super().__init__(parent)
        self._label_index = label_index
        self._start: QPoint | None = None
        self._end: QPoint | None = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.showFullScreen()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(4, 12, 26, 95))
        p.setPen(QColor("#2ea8ff"))
        p.drawText(24, 42, f"Drag to select target #{self._label_index} (Press Esc to cancel)")
        if self._start and self._end:
            rect = QRect(self._start, self._end).normalized()
            p.setPen(QPen(QColor("#2ea8ff"), 3))
            p.setBrush(QColor(46, 168, 255, 40))
            p.drawRect(rect)
            p.drawText(rect.topLeft() + QPoint(6, -6), f"#{self._label_index}")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.position().toPoint()
            self._end = self._start
            self.update()

    def mouseMoveEvent(self, event) -> None:
        if self._start:
            self._end = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self._start and self._end:
            rect = QRect(self._start, self._end).normalized()
            if rect.width() >= 10 and rect.height() >= 10:
                self.region_selected.emit(self._label_index, rect.x(), rect.y(), rect.width(), rect.height())
        self.close()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
