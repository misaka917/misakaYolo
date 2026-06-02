import mss
import numpy as np
from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QRect, QPoint, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QImage, QPixmap


class RegionSelector(QWidget):
    """Overlay on a specific monitor for selecting a screen region by dragging.

    Coordinates returned are *relative* to the monitor's top-left corner.
    """

    region_selected = Signal(int, int, int, int)  # left, top, width, height (relative)

    def __init__(self, monitor: dict):
        """
        Args:
            monitor: mss monitor dict e.g. {'left': 0, 'top': 0, 'width': 1920, 'height': 1080}
        """
        super().__init__()
        self._monitor = monitor
        self._start = QPoint()
        self._end = QPoint()
        self._selecting = False
        self._bg_pixmap: QPixmap | None = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setCursor(Qt.CursorShape.CrossCursor)

        # Position on the specific monitor
        self.setGeometry(
            monitor["left"], monitor["top"],
            monitor["width"], monitor["height"]
        )

        self._capture_monitor()

    def _capture_monitor(self):
        try:
            with mss.mss() as sct:
                shot = sct.grab(self._monitor)
                img = np.array(shot)[:, :, :3].copy()  # BGRA -> BGR, make contiguous
                # BGR -> RGB for QImage
                img = img[:, :, ::-1].copy()
                h, w, ch = img.shape
                qimg = QImage(img.tobytes(), w, h, w * ch, QImage.Format.Format_RGB888)
                self._bg_pixmap = QPixmap.fromImage(qimg)
        except Exception as e:
            self._bg_pixmap = None
            print(f"[RegionSelector] capture failed: {e}")

    def paintEvent(self, event):
        painter = QPainter(self)

        if self._bg_pixmap:
            painter.drawPixmap(self.rect(), self._bg_pixmap)
        else:
            painter.fillRect(self.rect(), QColor(30, 30, 30))

        # Semi-transparent overlay
        overlay = QColor(0, 0, 0, 120)
        painter.fillRect(self.rect(), overlay)

        if not self._start.isNull() and not self._end.isNull():
            x = min(self._start.x(), self._end.x())
            y = min(self._start.y(), self._end.y())
            w = abs(self._end.x() - self._start.x())
            h = abs(self._end.y() - self._start.y())
            sel_rect = QRect(x, y, w, h)

            # Clear overlay inside selection
            if self._bg_pixmap:
                painter.drawPixmap(sel_rect, self._bg_pixmap, sel_rect)
            else:
                painter.fillRect(sel_rect, Qt.GlobalColor.transparent)

            # Selection border
            pen = QPen(QColor("#89b4fa"), 2)
            painter.setPen(pen)
            painter.drawRect(sel_rect)

            # Size label
            label = f"{w} x {h}"
            font = QFont("Segoe UI", 11, QFont.Weight.Bold)
            painter.setFont(font)
            painter.setPen(QColor("#cdd6f4"))
            bg = QColor("#111318")
            bg.setAlpha(200)
            label_x = x + 4
            label_y = y - 28 if y > 30 else y + h + 6
            tw = painter.fontMetrics().horizontalAdvance(label) + 12
            label_rect = QRect(label_x, label_y, tw, 24)
            painter.fillRect(label_rect, bg)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, label)

        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.pos()
            self._end = event.pos()
            self._selecting = True

    def mouseMoveEvent(self, event):
        if self._selecting:
            self._end = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._selecting:
            self._selecting = False
            self._end = event.pos()

            x = min(self._start.x(), self._end.x())
            y = min(self._start.y(), self._end.y())
            w = abs(self._end.x() - self._start.x())
            h = abs(self._end.y() - self._start.y())

            if w >= 10 and h >= 10:
                # Emit coordinates relative to this monitor
                self.region_selected.emit(x, y, w, h)
                self.close()
            else:
                self._start = QPoint()
                self._end = QPoint()
                self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._start = QPoint()
            self._end = QPoint()
            self.close()
