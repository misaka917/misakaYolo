from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QStackedWidget, QFrame, QButtonGroup,
)
from PySide6.QtCore import Qt
from ui.styles import MAIN_STYLE


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YOLO Tools")
        self.resize(1100, 720)
        self.setMinimumSize(900, 560)
        self.setStyleSheet(MAIN_STYLE)

        self._feature_widgets: dict[str, QWidget] = {}
        self._nav_buttons: list[QPushButton] = []
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)

        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ── 侧边栏 ──
        sidebar = self._build_sidebar()
        root_layout.addWidget(sidebar)

        # ── 分隔线 ──
        # Content area
        self._stack = QStackedWidget()
        self._stack.setObjectName("content")
        root_layout.addWidget(self._stack, 1)

        # ── 默认占位页 ──
        self._placeholder = self._build_placeholder()
        self._stack.addWidget(self._placeholder)

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        logo = QLabel("YOLO Tools")
        logo.setObjectName("logo")
        layout.addWidget(logo)

        subtitle = QLabel("模型工具集")
        subtitle.setObjectName("subtitle")
        layout.addWidget(subtitle)

        # 功能导航区
        nav_label = QLabel("功能")
        nav_label.setObjectName("nav-section")
        layout.addWidget(nav_label)

        layout.addSpacing(4)

        # 功能按钮容器
        self._nav_container = QVBoxLayout()
        self._nav_container.setContentsMargins(0, 0, 0, 0)
        self._nav_container.setSpacing(0)
        layout.addLayout(self._nav_container)

        layout.addStretch()

        # 底部版本号
        version = QLabel("v0.1.0")
        version.setObjectName("subtitle")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version)
        layout.addSpacing(12)

        return sidebar

    def _build_placeholder(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        hint = QLabel("请从左侧导航选择一个功能")
        hint.setObjectName("emptyHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)

        return page

    def register_feature(self, name: str, title: str, widget: QWidget):
        """注册一个功能模块到侧边栏和内容区。"""
        self._feature_widgets[name] = widget

        btn = QPushButton(f"  {title}")
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._nav_group.addButton(btn)

        def on_clicked(checked, n=name):
            if checked:
                self._show_feature(n)

        btn.clicked.connect(on_clicked)

        idx = self._nav_container.count()
        self._nav_container.insertWidget(idx, btn)
        self._nav_buttons.append(btn)

        self._stack.addWidget(widget)

    def _show_feature(self, name: str):
        widget = self._feature_widgets.get(name)
        if widget:
            self._stack.setCurrentWidget(widget)

    def switch_to_feature(self, name: str):
        """程序化切换到指定功能。"""
        for btn in self._nav_buttons:
            text = btn.text().strip()
            # 用注册时的 name 匹配 title
        for i, (n, w) in enumerate(self._feature_widgets.items()):
            if n == name and i < len(self._nav_buttons):
                self._nav_buttons[i].setChecked(True)
                self._show_feature(name)
                return

    def closeEvent(self, event):
        for widget in self._feature_widgets.values():
            if hasattr(widget, "shutdown"):
                widget.shutdown()
        super().closeEvent(event)
