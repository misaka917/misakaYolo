MAIN_STYLE = """
/* ── 全局 ── */
QMainWindow, QWidget {
    background-color: #0f1119;
    color: #cdd6f4;
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 13px;
}

/* ── 侧边栏 ── */
#sidebar {
    background-color: #111318;
    border-right: 1px solid #1e2030;
    min-width: 200px;
    max-width: 200px;
}

#sidebar #logo {
    font-size: 18px;
    font-weight: bold;
    color: #89b4fa;
    padding: 20px 16px 8px 16px;
}

#sidebar #subtitle {
    font-size: 11px;
    color: #6c7086;
    padding: 0 16px 16px 16px;
}

#sidebar QPushButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #a6adc8;
    font-size: 13px;
    font-weight: 500;
    padding: 10px 16px;
    text-align: left;
    margin: 2px 8px;
}

#sidebar QPushButton:hover {
    background-color: #1e2030;
    color: #cdd6f4;
}

#sidebar QPushButton:checked, #sidebar QPushButton[active="true"] {
    background-color: #1e2030;
    color: #89b4fa;
}

#sidebar #nav-section {
    color: #6c7086;
    font-size: 10px;
    font-weight: 600;
    text-transform: uppercase;
    padding: 16px 16px 4px 16px;
    letter-spacing: 1px;
}

/* ── 内容区 ── */
#content {
    background-color: #0f1119;
}

#content QLabel#pageTitle {
    font-size: 22px;
    font-weight: 700;
    color: #cdd6f4;
    margin-bottom: 4px;
}

#content QLabel#pageDesc {
    font-size: 13px;
    color: #6c7086;
    margin-bottom: 16px;
}

/* ── 卡片 ── */
QFrame#card {
    background-color: #14161f;
    border: 1px solid #1e2030;
    border-radius: 10px;
    padding: 16px;
}

QFrame#card QLabel#cardTitle {
    font-size: 14px;
    font-weight: 600;
    color: #cdd6f4;
    margin-bottom: 8px;
}

/* ── 输入框 ── */
QLineEdit {
    background-color: #181a23;
    border: 1px solid #2e3040;
    border-radius: 6px;
    padding: 8px 12px;
    color: #cdd6f4;
    selection-background-color: #89b4fa;
    selection-color: #111318;
}

QLineEdit:focus {
    border-color: #89b4fa;
}

QLineEdit:disabled {
    background-color: #111318;
    color: #585b70;
}

/* ── 按钮 ── */
QPushButton {
    background-color: #1e2030;
    border: 1px solid #2e3040;
    border-radius: 6px;
    padding: 8px 18px;
    color: #cdd6f4;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #252738;
    border-color: #3e4058;
}

QPushButton:pressed {
    background-color: #1a1c28;
}

QPushButton#primaryBtn {
    background-color: #89b4fa;
    border: none;
    color: #111318;
    font-weight: 600;
}

QPushButton#primaryBtn:hover {
    background-color: #98c0fb;
}

QPushButton#primaryBtn:pressed {
    background-color: #7aa8f6;
}

QPushButton#primaryBtn:disabled {
    background-color: #2e3040;
    color: #585b70;
}

QPushButton#browseBtn {
    background-color: #181a23;
    border: 1px solid #2e3040;
    border-radius: 6px;
    padding: 8px 12px;
    color: #a6adc8;
}

QPushButton#browseBtn:hover {
    border-color: #89b4fa;
    color: #cdd6f4;
}

/* ── 标签页/分隔线 ── */
QTabWidget::pane {
    border: none;
    background-color: #0f1119;
}

QTabBar::tab {
    background-color: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    color: #6c7086;
    font-weight: 500;
    padding: 8px 16px;
    margin-right: 4px;
}

QTabBar::tab:selected {
    color: #89b4fa;
    border-bottom: 2px solid #89b4fa;
}

QTabBar::tab:hover {
    color: #cdd6f4;
}

/* ── 滚动条 ── */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #2e3040;
    border-radius: 4px;
    min-height: 40px;
}

QScrollBar::handle:vertical:hover {
    background-color: #3e4058;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}

/* ── 列表 ── */
QListWidget {
    background-color: #181a23;
    border: 1px solid #2e3040;
    border-radius: 6px;
    padding: 4px;
    outline: none;
}

QListWidget::item {
    padding: 6px 10px;
    border-radius: 4px;
    color: #cdd6f4;
}

QListWidget::item:hover {
    background-color: #1e2030;
}

QListWidget::item:selected {
    background-color: #252738;
    color: #89b4fa;
}

/* ── 提示/状态 ── */
QLabel#statValue {
    font-size: 24px;
    font-weight: 700;
    color: #89b4fa;
}

QLabel#statLabel {
    font-size: 11px;
    color: #6c7086;
    font-weight: 500;
}

QLabel#emptyHint {
    font-size: 14px;
    color: #585b70;
}

/* ── 进度条 ── */
QProgressBar {
    background-color: #181a23;
    border: 1px solid #2e3040;
    border-radius: 4px;
    height: 6px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #89b4fa;
    border-radius: 3px;
}

/* ── Tooltip ── */
QToolTip {
    background-color: #1e2030;
    border: 1px solid #2e3040;
    border-radius: 4px;
    color: #cdd6f4;
    padding: 4px 8px;
}
"""
