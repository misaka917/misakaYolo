#!/usr/bin/env python3
"""
屏幕画面捕获 + YOLO 目标检测 — PySide6 GUI
设计风格: 蔚蓝档案 (Blue Archive) 主题

功能:
  - 根据进程名捕获指定窗口画面
  - 加载 YOLO 模型后可查看/勾选可识别对象类别
  - 仅检测勾选的类别
  - 实时预览 / 保存视频 双模式
"""

import sys
import time
import os
from pathlib import Path

# ---------- PySide6 ----------
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QComboBox, QSpinBox, QDoubleSpinBox,
    QRadioButton, QButtonGroup, QGroupBox, QFileDialog,
    QSlider, QProgressBar, QTextEdit, QFrame, QSizePolicy, QGridLayout,
    QMessageBox, QCheckBox, QScrollArea, QSpacerItem, QSizeGrip,
)
from PySide6.QtCore import (
    Qt, QThread, Signal, QTimer, QRect, QPropertyAnimation, QEasingCurve,
    QSize, QMetaObject, QMutex, QWaitCondition,
)
from PySide6.QtGui import (
    QFont, QFontDatabase, QColor, QPalette, QIcon, QPixmap, QImage,
    QPainter, QLinearGradient, QBrush, QPen, QFontMetrics, QCursor, QAction,
)

# ---------- 依赖检查 ----------
for mod, pkg in [("mss", "mss"), ("win32gui", "pywin32"),
                 ("psutil", "psutil"), ("cv2", "opencv-python"),
                 ("ultralytics", "ultralytics"), ("numpy", "numpy")]:
    try:
        __import__(mod)
    except ImportError:
        print(f"缺少依赖: {pkg}，请运行 pip install {pkg}")
        sys.exit(1)


# ============================================================
#  蔚蓝档案 主题 QSS
# ============================================================

BLUE_ARCHIVE_QSS = r"""
/* ===== 全局 ===== */
* {
    font-family: "Microsoft YaHei", "Segoe UI", "Noto Sans SC", sans-serif;
}

QMainWindow {
    background-color: #EEF2F7;
}

/* ===== 分组框 / 卡片 ===== */
QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #D8E3F0;
    border-radius: 12px;
    margin-top: 18px;
    padding: 18px 14px 12px 14px;
    font-weight: bold;
    font-size: 13px;
    color: #3A5070;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    top: 2px;
    padding: 0 8px;
    color: #4A7CC9;
    font-size: 13px;
}

/* ===== 输入框 ===== */
QLineEdit {
    background-color: #F7FAFE;
    border: 1.5px solid #D0DDF0;
    border-radius: 8px;
    padding: 8px 12px;
    color: #2C3E50;
    font-size: 13px;
    selection-background-color: #B8D4FF;
}

QLineEdit:focus {
    border-color: #5B8DEE;
    background-color: #FFFFFF;
}

/* ===== 下拉框 ===== */
QComboBox {
    background-color: #F7FAFE;
    border: 1.5px solid #D0DDF0;
    border-radius: 8px;
    padding: 8px 12px;
    color: #2C3E50;
}

QComboBox:hover { border-color: #5B8DEE; }
QComboBox:focus { border-color: #5B8DEE; }

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #D0DDF0;
    border-top-right-radius: 8px;
    border-bottom-right-radius: 8px;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #D0DDF0;
    border-radius: 6px;
    padding: 4px;
    selection-background-color: #E8F0FD;
    selection-color: #2C3E50;
    outline: none;
}

/* ===== 按钮 ===== */
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #6DA8F2, stop:1 #4A7CC9);
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: bold;
    font-size: 13px;
}

QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #7EB8FF, stop:1 #5B8DEE);
}

QPushButton:pressed {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #3D6CB4, stop:1 #2E5A9E);
}

QPushButton:disabled {
    background: #C8D6E5;
    color: #95AABE;
}

/* 开始按钮 */
QPushButton#btnStart {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #FF7B98, stop:1 #E85D7A);
    font-size: 15px;
    padding: 10px 24px;
    border-radius: 10px;
    min-width: 100px;
}

QPushButton#btnStart:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #FF8FA8, stop:1 #F06D8A);
}

/* 停止按钮 */
QPushButton#btnStop {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #95AABE, stop:1 #7088A0);
    font-size: 15px;
    padding: 10px 24px;
    border-radius: 10px;
    min-width: 100px;
}

QPushButton#btnStop:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #A5B8CE, stop:1 #8098B0);
}

/* 小按钮 */
QPushButton[class="smallBtn"] {
    padding: 6px 12px;
    font-size: 12px;
}

/* ===== 滑块 ===== */
QSlider::groove:horizontal {
    background: #E0E8F2;
    border-radius: 4px;
    height: 6px;
}

QSlider::handle:horizontal {
    background: #5B8DEE;
    width: 16px;
    margin: -6px 0;
    border-radius: 8px;
    border: 2px solid #FFFFFF;
}

QSlider::handle:horizontal:hover { background: #4A7CC9; }

QSlider::sub-page:horizontal {
    background: #B8D4FF;
    border-radius: 4px;
}

/* ===== 数值输入框 ===== */
QSpinBox, QDoubleSpinBox {
    background-color: #F7FAFE;
    border: 1.5px solid #D0DDF0;
    border-radius: 8px;
    padding: 7px 10px;
    color: #2C3E50;
}

QSpinBox:focus, QDoubleSpinBox:focus { border-color: #5B8DEE; }

/* ===== 日志区域 ===== */
QTextEdit {
    background-color: #F7FAFE;
    border: 1.5px solid #D0DDF0;
    border-radius: 10px;
    padding: 10px;
    color: #3A5070;
    font-family: "Consolas", "Microsoft YaHei", monospace;
    font-size: 12px;
}

/* ===== 进度条 ===== */
QProgressBar {
    background-color: #E0E8F2;
    border: none;
    border-radius: 6px;
    height: 8px;
    text-align: center;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4A7CC9, stop:1 #6DA8F2);
    border-radius: 6px;
}

/* ===== 提示标签 ===== */
QLabel#hintLabel {
    color: #8098B0;
    font-size: 11px;
    padding-left: 2px;
}

/* ===== 标题 ===== */
QLabel#titleLabel {
    font-size: 18px;
    font-weight: bold;
    color: #3A5070;
}

/* ===== 副标题 ===== */
QLabel#subtitleLabel {
    font-size: 12px;
    color: #8098B0;
}

/* ===== 分隔线 ===== */
QFrame#divider {
    background-color: #D8E3F0;
    max-height: 1px;
    border: none;
}

/* ===== 预览区域 ===== */
QLabel#previewLabel {
    background-color: #F0F4FA;
    border: 2px dashed #D0DDF0;
    border-radius: 12px;
    color: #95AABE;
    font-size: 14px;
}

/* ===== 滚动条 ===== */
QScrollBar:vertical {
    background: #EEF2F7;
    width: 8px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #C0D0E0;
    border-radius: 4px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover { background: #A0B8D0; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

/* ===== 复选框 ===== */
QCheckBox {
    color: #3A5070;
    spacing: 6px;
}

QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border-radius: 4px;
    border: 1.5px solid #D0DDF0;
    background-color: #F7FAFE;
}

QCheckBox::indicator:checked {
    background-color: #5B8DEE;
    border-color: #5B8DEE;
}

/* ===== 滚动区域 ===== */
QScrollArea {
    border: none;
    background: transparent;
}

QScrollArea > QWidget > QWidget {
    background: transparent;
}
"""


# ============================================================
#  捕获工作线程 (可安全中断)
# ============================================================

class CaptureWorker(QThread):
    status_signal = Signal(str)
    progress_signal = Signal(int)
    frame_signal = Signal(QImage)
    finished_signal = Signal(dict)

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self._running = False

    def run(self):
        import mss
        import cv2
        import numpy as np
        from ultralytics import YOLO

        self._running = True
        cfg = self.config

        try:
            self.status_signal.emit("加载模型中...")
            model = YOLO(cfg["model_path"])
        except Exception as e:
            self.status_signal.emit(f"模型加载失败: {e}")
            self.finished_signal.emit({"frames": 0, "duration": 0, "fps": 0})
            return

        sct = mss.mss()
        monitor = cfg["monitor"]
        fps = cfg["fps"]
        frame_interval = 1.0 / fps
        duration = cfg["duration"]
        output_mode = cfg["output_mode"]
        class_ids = cfg.get("class_ids", None)  # None = 全部检测

        writer = None
        start_time = None
        frame_count = 0

        self.status_signal.emit("捕获中...")

        try:
            while self._running:
                t0 = time.perf_counter()

                # 截图
                img = sct.grab(monitor)
                frame = np.array(img)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

                if start_time is None:
                    start_time = time.perf_counter()
                    if output_mode == "video":
                        h, w = frame.shape[:2]
                        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                        writer = cv2.VideoWriter(
                            cfg["output_path"], fourcc, fps, (w, h))
                        if not writer.isOpened():
                            self.status_signal.emit("错误: 无法创建视频文件")
                            break

                # 推理 (class_ids=None 检测全部, 否则只检测勾选的类别)
                results = model(frame, conf=cfg["conf"],
                                device=cfg["device"], verbose=False,
                                classes=class_ids)
                annotated = results[0].plot()

                frame_count += 1
                elapsed = time.perf_counter() - start_time

                # 每 3 帧发送一次预览
                if frame_count % 3 == 0:
                    rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb.shape
                    bytes_per_line = ch * w
                    qimg = QImage(rgb.data, w, h, bytes_per_line,
                                  QImage.Format.Format_RGB888).copy()
                    self.frame_signal.emit(qimg)

                if writer is not None:
                    writer.write(annotated)

                if frame_count % 10 == 0:
                    info = (f"帧数: {frame_count} | "
                            f"{elapsed:.1f}s | "
                            f"FPS: {frame_count / elapsed:.1f}" if elapsed > 0
                            else f"帧数: {frame_count}")
                    self.status_signal.emit(info)

                if duration > 0 and elapsed >= duration:
                    break

                # 帧率控制 — 可中断的 sleep
                loop_elapsed = time.perf_counter() - t0
                remaining = frame_interval - loop_elapsed
                if remaining > 0:
                    # 每 10ms 醒来检查一次 _running 标志
                    deadline = time.perf_counter() + remaining
                    while self._running and time.perf_counter() < deadline:
                        time.sleep(min(0.01, deadline - time.perf_counter()))

        except Exception as e:
            self.status_signal.emit(f"运行时错误: {e}")
        finally:
            sct.close()
            if writer is not None:
                writer.release()
            total = time.perf_counter() - start_time if start_time else 0
            fps_avg = frame_count / total if total > 0 else 0
            self.finished_signal.emit({
                "frames": frame_count,
                "duration": total,
                "fps": fps_avg,
            })

    def stop(self):
        self._running = False


# ============================================================
#  主窗口
# ============================================================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Blue Archive · YOLO 屏幕检测")
        self.setMinimumSize(540, 600)
        self.resize(580, 720)
        self.setStyleSheet(BLUE_ARCHIVE_QSS)

        self._worker: CaptureWorker | None = None
        self._model_names: dict[int, str] = {}  # {cls_id: cls_name}
        self._class_checkboxes: list[QCheckBox] = []

        self._build_ui()
        self._log("就绪 — 请配置参数后点击「开始捕获」", "#4A7CC9")

    # ============================================================
    #  UI 构建
    # ============================================================

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        # 顶层垂直布局
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        # ---- 顶部标题 ----
        header = self._build_header()
        root.addLayout(header)

        # ---- 可滚动的主内容区 ----
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)

        content_layout.addWidget(self._build_params_card())
        content_layout.addWidget(self._build_class_filter_card())
        content_layout.addWidget(self._build_output_card())

        # 控制按钮行
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(12)

        self.btn_start = QPushButton("▶  开始捕获")
        self.btn_start.setObjectName("btnStart")
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.clicked.connect(self._on_start)
        self.btn_start.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        ctrl_row.addWidget(self.btn_start)

        self.btn_stop = QPushButton("■  停止")
        self.btn_stop.setObjectName("btnStop")
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_stop.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        ctrl_row.addWidget(self.btn_stop)

        content_layout.addLayout(ctrl_row)

        # 进度条
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        content_layout.addWidget(self.progress)

        # 预览区域
        preview_card = QGroupBox("实时预览")
        preview_card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        preview_lay = QVBoxLayout(preview_card)
        self.preview_label = QLabel("准备就绪 — 请启动捕获")
        self.preview_label.setObjectName("previewLabel")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumHeight(140)
        self.preview_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview_label.setScaledContents(False)
        preview_lay.addWidget(self.preview_label)
        content_layout.addWidget(preview_card, 1)

        # 日志
        log_card = QGroupBox("运行日志")
        log_lay = QVBoxLayout(log_card)
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setMaximumHeight(90)
        self.log_area.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        log_lay.addWidget(self.log_area)
        content_layout.addWidget(log_card)

        content_layout.addStretch()
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(0)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Blue Archive · YOLO 屏幕检测")
        title.setObjectName("titleLabel")
        sub = QLabel("Screen Capture + Object Detection")
        sub.setObjectName("subtitleLabel")
        title_col.addWidget(title)
        title_col.addWidget(sub)
        header.addLayout(title_col)
        header.addStretch()

        ver = QLabel("v2.0")
        ver.setStyleSheet("font-size:11px; color:#A0B8D0; padding-top:2px;")
        header.addWidget(ver)

        return header

    def _build_params_card(self) -> QGroupBox:
        card = QGroupBox("检测参数")
        card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        grid = QGridLayout(card)
        grid.setSpacing(8)
        grid.setContentsMargins(10, 20, 10, 10)

        # 进程名
        grid.addWidget(QLabel("目标进程:"), 0, 0)
        row0 = QHBoxLayout()
        row0.setSpacing(6)
        self.input_process = QLineEdit("chrome.exe")
        self.input_process.setPlaceholderText("如 chrome.exe, notepad.exe")
        self.input_process.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row0.addWidget(self.input_process)
        btn_list = QPushButton("查找窗口")
        btn_list.setProperty("class", "smallBtn")
        btn_list.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_list.clicked.connect(self._on_list_windows)
        btn_list.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        row0.addWidget(btn_list)
        grid.addLayout(row0, 0, 1)

        # 窗口选择
        grid.addWidget(QLabel("捕获窗口:"), 1, 0)
        self.combo_window = QComboBox()
        self.combo_window.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        grid.addWidget(self.combo_window, 1, 1)

        # 模型路径
        grid.addWidget(QLabel("模型文件:"), 2, 0)
        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.input_model = QLineEdit("yolo26n.pt")
        self.input_model.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.input_model.editingFinished.connect(self._on_model_changed)
        row2.addWidget(self.input_model)
        btn_browse = QPushButton("浏览")
        btn_browse.setProperty("class", "smallBtn")
        btn_browse.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_browse.clicked.connect(self._on_browse_model)
        btn_browse.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        row2.addWidget(btn_browse)
        grid.addLayout(row2, 2, 1)

        # 推理设备
        grid.addWidget(QLabel("推理设备:"), 3, 0)
        self.combo_device = QComboBox()
        self.combo_device.addItems(["0 (GPU)", "cpu", "0", "1", "2"])
        self.combo_device.setCurrentIndex(0)
        self.combo_device.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        grid.addWidget(self.combo_device, 3, 1)

        # 置信度
        grid.addWidget(QLabel("置信度:"), 4, 0)
        row4 = QHBoxLayout()
        row4.setSpacing(8)
        self.slider_conf = QSlider(Qt.Orientation.Horizontal)
        self.slider_conf.setRange(5, 100)
        self.slider_conf.setValue(25)
        self.slider_conf.valueChanged.connect(self._on_conf_slider)
        self.slider_conf.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row4.addWidget(self.slider_conf)
        self.label_conf_val = QLabel("0.25")
        self.label_conf_val.setMinimumWidth(36)
        self.label_conf_val.setStyleSheet("font-weight:bold; color:#4A7CC9;")
        row4.addWidget(self.label_conf_val)
        grid.addLayout(row4, 4, 1)

        # 帧率
        grid.addWidget(QLabel("捕获帧率:"), 5, 0)
        self.spin_fps = QSpinBox()
        self.spin_fps.setRange(1, 60)
        self.spin_fps.setValue(30)
        self.spin_fps.setSuffix(" fps")
        self.spin_fps.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        grid.addWidget(self.spin_fps, 5, 1)

        return card

    def _build_class_filter_card(self) -> QGroupBox:
        """可识别对象过滤卡片"""
        card = QGroupBox("可识别对象筛选")
        card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 20, 10, 10)
        layout.setSpacing(6)

        # 操作按钮行
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_load_classes = QPushButton("加载模型类别")
        self.btn_load_classes.setProperty("class", "smallBtn")
        self.btn_load_classes.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_load_classes.clicked.connect(self._on_load_classes)
        btn_row.addWidget(self.btn_load_classes)

        self.btn_select_all = QPushButton("全选")
        self.btn_select_all.setProperty("class", "smallBtn")
        self.btn_select_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_select_all.clicked.connect(self._on_select_all)
        self.btn_select_all.setEnabled(False)
        btn_row.addWidget(self.btn_select_all)

        self.btn_deselect_all = QPushButton("取消全选")
        self.btn_deselect_all.setProperty("class", "smallBtn")
        self.btn_deselect_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_deselect_all.clicked.connect(self._on_deselect_all)
        self.btn_deselect_all.setEnabled(False)
        btn_row.addWidget(self.btn_deselect_all)

        btn_row.addStretch()
        self.label_class_count = QLabel("")
        self.label_class_count.setObjectName("hintLabel")
        btn_row.addWidget(self.label_class_count)

        layout.addLayout(btn_row)

        # 可滚动的 checkbox 区域
        self.class_scroll = QScrollArea()
        self.class_scroll.setWidgetResizable(True)
        self.class_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.class_scroll.setMaximumHeight(130)
        self.class_scroll.setStyleSheet(
            "QScrollArea { background: #F7FAFE; border-radius: 8px; border: 1px solid #E0E8F2; }")

        self.class_container = QWidget()
        self.class_container.setStyleSheet("background: transparent;")
        self.class_flow = QHBoxLayout()  # 流式布局用 QGridLayout 也行，先用 VBox 套 HBox 做手动换行
        # 改用网格布局以充分利用空间
        self.class_grid = QGridLayout(self.class_container)
        self.class_grid.setContentsMargins(8, 8, 8, 8)
        self.class_grid.setSpacing(4)

        self.class_scroll.setWidget(self.class_container)
        layout.addWidget(self.class_scroll)

        return card

    def _build_output_card(self) -> QGroupBox:
        card = QGroupBox("输出设置")
        card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        grid = QGridLayout(card)
        grid.setSpacing(8)
        grid.setContentsMargins(10, 20, 10, 10)

        # 输出模式
        grid.addWidget(QLabel("输出模式:"), 0, 0)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(12)
        self.radio_realtime = QRadioButton("实时显示")
        self.radio_video = QRadioButton("保存视频")
        self.radio_realtime.setChecked(True)
        self.radio_realtime.toggled.connect(self._on_mode_toggle)
        mode_row.addWidget(self.radio_realtime)
        mode_row.addWidget(self.radio_video)
        mode_row.addStretch()
        grid.addLayout(mode_row, 0, 1)

        # 视频输出路径
        grid.addWidget(QLabel("视频路径:"), 1, 0)
        row1 = QHBoxLayout()
        row1.setSpacing(6)
        self.input_output_path = QLineEdit("output.mp4")
        self.input_output_path.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row1.addWidget(self.input_output_path)
        btn_save = QPushButton("另存为")
        btn_save.setProperty("class", "smallBtn")
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.clicked.connect(self._on_browse_output)
        btn_save.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        row1.addWidget(btn_save)
        grid.addLayout(row1, 1, 1)

        # 录制时长
        grid.addWidget(QLabel("录制时长:"), 2, 0)
        dur_row = QHBoxLayout()
        dur_row.setSpacing(6)
        self.spin_duration = QSpinBox()
        self.spin_duration.setRange(0, 3600)
        self.spin_duration.setValue(0)
        self.spin_duration.setSpecialValueText("不限")
        self.spin_duration.setSuffix(" 秒")
        self.spin_duration.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        dur_row.addWidget(self.spin_duration)
        hint = QLabel("0 = 不限")
        hint.setObjectName("hintLabel")
        dur_row.addWidget(hint)
        dur_row.addStretch()
        grid.addLayout(dur_row, 2, 1)

        return card

    # ============================================================
    #  日志 / UI 辅助
    # ============================================================

    def _log(self, msg: str, color: str = "#3A5070"):
        self.log_area.append(
            f'<span style="color:{color};">{msg}</span>')

    def _enable_inputs(self, enabled: bool):
        widgets = [
            self.input_process, self.combo_window, self.input_model,
            self.combo_device, self.slider_conf, self.spin_fps,
            self.spin_duration, self.input_output_path,
            self.radio_realtime, self.radio_video,
            self.btn_load_classes, self.btn_select_all, self.btn_deselect_all,
        ]
        for w in widgets:
            w.setEnabled(enabled)
        self.btn_start.setEnabled(enabled)
        self.btn_stop.setEnabled(not enabled)

    # ============================================================
    #  模型类别加载
    # ============================================================

    def _on_model_changed(self):
        """模型路径变动时提示用户重新加载类别"""
        path = self.input_model.text().strip()
        if path and Path(path).exists():
            self._log(f"模型已选: {path}，点击「加载模型类别」获取可识别对象", "#8098B0")

    def _on_load_classes(self):
        """加载模型并提取类别名称"""
        from ultralytics import YOLO

        model_path = self.input_model.text().strip()
        if not model_path or not Path(model_path).exists():
            QMessageBox.warning(self, "错误", f"模型文件不存在:\n{model_path}")
            return

        try:
            self.btn_load_classes.setEnabled(False)
            self.btn_load_classes.setText("加载中...")
            QApplication.processEvents()

            model = YOLO(model_path)
            self._model_names = dict(model.names)  # {int: str}

            self._build_class_checkboxes()
            self._log(f"已加载 {len(self._model_names)} 个可识别对象", "#4ECDC4")

        except Exception as e:
            self._log(f"加载失败: {e}", "#E85D7A")
        finally:
            self.btn_load_classes.setText("加载模型类别")
            self.btn_load_classes.setEnabled(True)

    def _build_class_checkboxes(self):
        """根据 _model_names 动态创建 checkbox 网格"""
        # 清空旧控件
        for cb in self._class_checkboxes:
            cb.deleteLater()
        self._class_checkboxes.clear()

        # 移除旧布局中的所有子项
        while self.class_grid.count():
            item = self.class_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._model_names:
            placeholder = QLabel("点击「加载模型类别」查看可识别对象")
            placeholder.setObjectName("hintLabel")
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.class_grid.addWidget(placeholder, 0, 0, 1, 1)
            self.btn_select_all.setEnabled(False)
            self.btn_deselect_all.setEnabled(False)
            self.label_class_count.setText("")
            return

        # 按类别 ID 排序
        items = sorted(self._model_names.items(), key=lambda x: x[0])
        # 每行列数根据容器宽度动态放
        cols = 4

        for i, (cls_id, cls_name) in enumerate(items):
            cb = QCheckBox(f"{cls_name}")
            cb.setChecked(True)  # 默认全选
            cb.setToolTip(f"ID:{cls_id} — {cls_name}")
            cb.setProperty("class_id", cls_id)
            cb.setStyleSheet("font-size:12px;")
            cb.toggled.connect(self._update_class_count_label)
            row, col = divmod(i, cols)
            self.class_grid.addWidget(cb, row, col)
            self._class_checkboxes.append(cb)

        self.btn_select_all.setEnabled(True)
        self.btn_deselect_all.setEnabled(True)
        self._update_class_count_label()

    def _get_selected_class_ids(self) -> list[int] | None:
        """返回勾选的类别 ID 列表。全部勾选则返回 None (表示不过滤)。"""
        if not self._class_checkboxes:
            return None
        selected = []
        all_checked = True
        for cb in self._class_checkboxes:
            if cb.isChecked():
                selected.append(cb.property("class_id"))
            else:
                all_checked = False
        # 如果全部勾选, 返回 None 让 YOLO 不过滤 (更快)
        if all_checked:
            return None
        return selected

    def _on_select_all(self):
        for cb in self._class_checkboxes:
            cb.setChecked(True)
        self._update_class_count_label()

    def _on_deselect_all(self):
        for cb in self._class_checkboxes:
            cb.setChecked(False)
        self._update_class_count_label()

    def _update_class_count_label(self):
        if not self._class_checkboxes:
            return
        total = len(self._class_checkboxes)
        checked = sum(1 for cb in self._class_checkboxes if cb.isChecked())
        self.label_class_count.setText(f"已选 {checked}/{total} 类")

    # ============================================================
    #  事件处理
    # ============================================================

    def _on_conf_slider(self, value: int):
        self.label_conf_val.setText(f"{value / 100:.2f}")

    def _on_mode_toggle(self):
        is_video = self.radio_video.isChecked()
        self.input_output_path.setEnabled(is_video)
        self.spin_duration.setEnabled(is_video)

    def _on_browse_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 YOLO 模型", "",
            "PyTorch 模型 (*.pt);;所有文件 (*)")
        if path:
            self.input_model.setText(path)
            self._log(f"已选择模型: {path}", "#8098B0")

    def _on_browse_output(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "保存视频", "output.mp4",
            "MP4 视频 (*.mp4);;所有文件 (*)")
        if path:
            self.input_output_path.setText(path)

    def _on_list_windows(self):
        import win32gui
        import win32process
        import psutil

        process_name = self.input_process.text().strip()
        if not process_name:
            QMessageBox.warning(self, "提示", "请先输入进程名")
            return

        self.combo_window.clear()
        name_lower = process_name.lower()

        def enum_callback(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd):
                return
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                proc = psutil.Process(pid)
                if name_lower not in proc.name().lower():
                    return
                title = win32gui.GetWindowText(hwnd)
                rect = win32gui.GetWindowRect(hwnd)
                w, h = rect[2] - rect[0], rect[3] - rect[1]
                if w > 0 and h > 0:
                    label = f"{title or '(无标题)'} — {w}x{h} (PID:{pid})"
                    monitor = {"left": rect[0], "top": rect[1],
                               "width": w, "height": h}
                    self.combo_window.addItem(label, monitor)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        win32gui.EnumWindows(enum_callback, None)

        count = self.combo_window.count()
        if count == 0:
            self._log(f"未找到 '{process_name}' 的可见窗口", "#E85D7A")
        else:
            self._log(f"找到 {count} 个窗口", "#4ECDC4")
            if count > 1:
                best_idx = 0
                best_area = 0
                for i in range(count):
                    m = self.combo_window.itemData(i)
                    area = m["width"] * m["height"]
                    if area > best_area:
                        best_area = area
                        best_idx = i
                self.combo_window.setCurrentIndex(best_idx)

    # ============================================================
    #  启动 / 停止
    # ============================================================

    def _get_config(self) -> dict | None:
        process = self.input_process.text().strip()
        if not process:
            QMessageBox.warning(self, "参数缺失", "请输入目标进程名")
            return None

        model_path = self.input_model.text().strip()
        if not model_path or not Path(model_path).exists():
            QMessageBox.warning(self, "参数缺失",
                                f"模型文件不存在:\n{model_path}")
            return None

        window_data = self.combo_window.currentData()
        if window_data is None:
            QMessageBox.warning(self, "参数缺失",
                                "请先点击「查找窗口」选择捕获对象")
            return None

        device_text = self.combo_device.currentText().split()[0]
        output_mode = "video" if self.radio_video.isChecked() else "realtime"

        return {
            "process": process,
            "monitor": window_data,
            "model_path": model_path,
            "device": device_text,
            "conf": self.slider_conf.value() / 100.0,
            "fps": self.spin_fps.value(),
            "duration": self.spin_duration.value(),
            "output_mode": output_mode,
            "output_path": self.input_output_path.text().strip() or "output.mp4",
            "class_ids": self._get_selected_class_ids(),
        }

    def _on_start(self):
        config = self._get_config()
        if config is None:
            return

        self._enable_inputs(False)
        self.progress.setVisible(True)
        self.progress.setValue(0)

        self._log("── 开始捕获 ──", "#4A7CC9")
        self._log(f"进程: {config['process']} | 模型: {Path(config['model_path']).name}")
        m = config["monitor"]
        self._log(f"区域: {m['width']}x{m['height']} | "
                  f"模式: {config['output_mode']} | FPS: {config['fps']}")
        if config["class_ids"] is not None:
            self._log(f"过滤类别: {len(config['class_ids'])} 类", "#8098B0")

        self._worker = CaptureWorker(config)
        self._worker.status_signal.connect(self._on_status)
        self._worker.frame_signal.connect(self._on_frame)
        self._worker.finished_signal.connect(self._on_finished)
        self._worker.start()

    def _on_stop(self):
        if self._worker is not None and self._worker.isRunning():
            self._worker.stop()
            self._log("正在停止...", "#E85D7A")
            # 等待线程结束 (最多 3 秒)
            if not self._worker.wait(3000):
                self._log("警告: 线程未能及时响应，强制终止", "#E85D7A")
                self._worker.terminate()
                self._worker.wait(1000)

    def _on_status(self, text: str):
        self._log(text, "#5B8DEE")

    def _on_frame(self, qimg: QImage):
        label_size = self.preview_label.size()
        if label_size.width() < 10 or label_size.height() < 10:
            return
        pixmap = QPixmap.fromImage(qimg)
        scaled = pixmap.scaled(
            label_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.preview_label.setPixmap(scaled)

    def _on_finished(self, stats: dict):
        self._enable_inputs(True)
        self.progress.setVisible(False)

        if stats["frames"] > 0:
            self._log("── 捕获完成 ──", "#4ECDC4")
            self._log(f"总帧数: {stats['frames']} | "
                      f"时长: {stats['duration']:.1f}s | "
                      f"平均 FPS: {stats['fps']:.1f}")
            if self.radio_video.isChecked():
                self._log(f"视频已保存: {self.input_output_path.text()}", "#4A7CC9")
        else:
            self._log("捕获已停止", "#95AABE")

        self._worker = None

    # ============================================================
    #  关闭窗口时安全停止线程
    # ============================================================

    def closeEvent(self, event):
        if self._worker is not None and self._worker.isRunning():
            self._worker.stop()
            self._worker.wait(3000)
            if self._worker.isRunning():
                self._worker.terminate()
                self._worker.wait(1000)
            self._worker = None
        event.accept()


# ============================================================
#  入口
# ============================================================

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Blue Archive YOLO Detector")
    app.setFont(QFont("Microsoft YaHei", 10))

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
