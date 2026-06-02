"""热键输入控件：点击后捕获键盘或鼠标按键。"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QLineEdit

from features.detector.aim_assist import DEFAULT_TOGGLE_VK, vk_to_name


_MOUSE_VK = {
    Qt.MouseButton.LeftButton: 0x01,
    Qt.MouseButton.RightButton: 0x02,
    Qt.MouseButton.MiddleButton: 0x04,
    Qt.MouseButton.XButton1: 0x05,
    Qt.MouseButton.XButton2: 0x06,
}


class HotkeyInput(QLineEdit):
    """只读输入框，点击后按下任意键/鼠标键完成绑定。"""

    hotkey_changed = Signal(int)

    def __init__(self, vk: int = DEFAULT_TOGGLE_VK, parent=None):
        super().__init__(parent)
        self._vk = vk
        self._capturing = False
        self.setReadOnly(True)
        self.setFixedWidth(110)
        self.setMinimumHeight(30)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setPlaceholderText("点击设置热键")
        self.setToolTip("点击此框，然后按下要绑定的键或鼠标键（Esc 取消）")
        self.setStyleSheet("""
            QLineEdit {
                background-color: #181a23;
                border: 1px solid #2e3040;
                border-radius: 4px;
                padding: 4px 8px;
                color: #cdd6f4;
            }
            QLineEdit:focus {
                border-color: #89b4fa;
            }
        """)
        self._refresh_text()

    @property
    def vk(self) -> int:
        return self._vk

    def set_vk(self, vk: int):
        if vk <= 0:
            return
        self._vk = vk
        self._capturing = False
        self._refresh_text()

    def _refresh_text(self):
        self.setText(vk_to_name(self._vk))

    def mousePressEvent(self, event: QMouseEvent):
        if self._capturing:
            vk = _MOUSE_VK.get(event.button())
            if vk:
                self._apply_vk(vk)
                event.accept()
                return
        if event.button() == Qt.MouseButton.LeftButton:
            self._start_capture()
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self._capturing:
            super().keyPressEvent(event)
            return

        if event.key() == Qt.Key.Key_Escape:
            self._capturing = False
            self._refresh_text()
            self.clearFocus()
            event.accept()
            return

        vk = event.nativeVirtualKey()
        if vk > 0:
            self._apply_vk(vk)
            event.accept()
            return

        super().keyPressEvent(event)

    def _start_capture(self):
        self._capturing = True
        self.setText("按下热键...")

    def _apply_vk(self, vk: int):
        self._vk = vk
        self._capturing = False
        self._refresh_text()
        self.clearFocus()
        self.hotkey_changed.emit(vk)
