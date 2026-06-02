import cv2
import numpy as np
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QFileDialog, QProgressBar,
    QTabWidget, QSlider, QComboBox, QSizePolicy,
    QCheckBox, QScrollArea, QGridLayout, QSpinBox,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap

from utils.app_state import AppState
from features.detector.workers import (
    ImageDetectWorker, VideoDetectWorker, RegionDetectWorker,
)
from features.detector.aim_assist import AimAssistConfig
from features.detector.hotkey_input import HotkeyInput
from features.detector.region_selector import RegionSelector


CONF_MIN, CONF_MAX = 5, 100  # slider range mapped to 0.05-1.00


class DetectorWidget(QWidget):
    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        # ── 标题 ──
        title = QLabel("目标检测")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        desc = QLabel("基于 YOLO 模型对图片、视频或屏幕区域进行目标检测")
        desc.setObjectName("pageDesc")
        layout.addWidget(desc)

        # ── 模型选择栏 ──
        model_row = QHBoxLayout()
        model_row.setSpacing(10)

        model_label = QLabel("模型:")
        model_label.setFixedWidth(40)
        model_row.addWidget(model_label)

        self._model_path = QLineEdit()
        self._model_path.setPlaceholderText("选择模型文件 (.pt / .onnx)...")
        self._model_path.setMinimumHeight(34)
        state = AppState()
        if state.current_model_path:
            self._model_path.setText(state.current_model_path)
        model_row.addWidget(self._model_path, 1)

        browse_btn = QPushButton("浏览")
        browse_btn.setObjectName("browseBtn")
        browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        browse_btn.clicked.connect(self._browse_model)
        model_row.addWidget(browse_btn)

        layout.addLayout(model_row)

        # ── 参数栏 ──
        param_row = QHBoxLayout()
        param_row.setSpacing(20)

        # Confidence
        conf_layout = QHBoxLayout()
        conf_layout.setSpacing(6)
        conf_layout.addWidget(QLabel("置信度:"))
        self._conf_slider = QSlider(Qt.Orientation.Horizontal)
        self._conf_slider.setRange(CONF_MIN, CONF_MAX)
        self._conf_slider.setValue(25)
        self._conf_slider.setFixedWidth(120)
        conf_layout.addWidget(self._conf_slider)
        self._conf_label = QLabel("0.25")
        self._conf_label.setFixedWidth(32)
        conf_layout.addWidget(self._conf_label)
        self._conf_slider.valueChanged.connect(
            lambda v: self._conf_label.setText(f"{v / 100:.2f}")
        )
        param_row.addLayout(conf_layout)

        # Device
        device_layout = QHBoxLayout()
        device_layout.setSpacing(6)
        device_layout.addWidget(QLabel("设备:"))
        self._device_combo = QComboBox()
        self._device_combo.addItems(["cpu", "0"])
        self._device_combo.setCurrentIndex(0)  # 默认 CPU，避免无 CUDA 时报错
        self._device_combo.setFixedWidth(80)
        self._device_combo.setStyleSheet("""
            QComboBox {
                background-color: #181a23;
                border: 1px solid #2e3040;
                border-radius: 4px;
                padding: 4px 8px;
                color: #cdd6f4;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background-color: #181a23;
                border: 1px solid #2e3040;
                color: #cdd6f4;
                selection-background-color: #252738;
            }
        """)
        device_layout.addWidget(self._device_combo)
        param_row.addLayout(device_layout)

        # imgsz
        imgsz_layout = QHBoxLayout()
        imgsz_layout.setSpacing(4)
        imgsz_layout.addWidget(QLabel("分辨率:"))
        self._imgsz_combo = QComboBox()
        self._imgsz_combo.addItems(["320", "416", "640", "960"])
        self._imgsz_combo.setCurrentText("640")
        self._imgsz_combo.setFixedWidth(70)
        imgsz_layout.addWidget(self._imgsz_combo)
        param_row.addLayout(imgsz_layout)

        # half (FP16)
        self._half_cb = QCheckBox("FP16")
        self._half_cb.setToolTip("半精度推理 (GPU可用时约2x提速)")
        self._half_cb.setStyleSheet("color: #a6adc8;")
        param_row.addWidget(self._half_cb)

        # Output directory
        out_layout = QHBoxLayout()
        out_layout.setSpacing(6)
        out_layout.addWidget(QLabel("输出:"))
        self._output_dir = QLineEdit()
        self._output_dir.setPlaceholderText("选择输出目录...")
        self._output_dir.setMinimumHeight(34)
        self._output_dir.setFixedWidth(280)
        out_layout.addWidget(self._output_dir)
        out_browse = QPushButton("...")
        out_browse.setObjectName("browseBtn")
        out_browse.setFixedWidth(36)
        out_browse.clicked.connect(self._browse_output)
        out_layout.addWidget(out_browse)
        param_row.addLayout(out_layout)

        param_row.addStretch()
        layout.addLayout(param_row)

        # ── 类别筛选卡片 ──
        class_card = QFrame()
        class_card.setObjectName("card")
        class_card.setMaximumHeight(200)
        class_layout = QVBoxLayout(class_card)
        class_layout.setContentsMargins(16, 12, 16, 12)
        class_layout.setSpacing(8)

        class_header = QHBoxLayout()
        class_title = QLabel("检测类别")
        class_title.setObjectName("cardTitle")
        class_header.addWidget(class_title)

        self._class_count_label = QLabel("")
        self._class_count_label.setStyleSheet("color: #6c7086; font-size: 12px;")
        class_header.addWidget(self._class_count_label)

        class_header.addStretch()

        select_all_btn = QPushButton("全选")
        select_all_btn.setObjectName("browseBtn")
        select_all_btn.setFixedWidth(50)
        select_all_btn.clicked.connect(self._select_all_classes)
        class_header.addWidget(select_all_btn)

        deselect_all_btn = QPushButton("取消全选")
        deselect_all_btn.setObjectName("browseBtn")
        deselect_all_btn.setFixedWidth(70)
        deselect_all_btn.clicked.connect(self._deselect_all_classes)
        class_header.addWidget(deselect_all_btn)

        class_layout.addLayout(class_header)

        # Scrollable checkbox grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._class_grid_widget = QWidget()
        self._class_grid = QGridLayout(self._class_grid_widget)
        self._class_grid.setContentsMargins(0, 0, 0, 0)
        self._class_grid.setSpacing(4)
        scroll.setWidget(self._class_grid_widget)
        class_layout.addWidget(scroll)

        layout.addWidget(class_card)

        self._class_checkboxes: list[QCheckBox] = []
        self._populate_class_filter()

        # 模型路径变化时也刷新类别列表
        self._model_path.textChanged.connect(self._on_model_path_changed)

        # ── Tab 切换: 图片 / 视频 / 区域 ──
        self._tabs = QTabWidget()
        layout.addWidget(self._tabs, 1)

        self._tab_image = self._build_image_tab()
        self._tab_video = self._build_video_tab()
        self._tab_region = self._build_region_tab()

        self._tabs.addTab(self._tab_image, "图片检测")
        self._tabs.addTab(self._tab_video, "视频检测")
        self._tabs.addTab(self._tab_region, "区域检测")

        # ── 底部状态和进度 ──
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(12)

        self._status_label = QLabel("就绪")
        self._status_label.setStyleSheet("color: #6c7086;")
        bottom_row.addWidget(self._status_label, 1)

        # Progress bar (shared, shown for image/video only)
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setFixedHeight(6)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setFixedWidth(200)
        self._progress_bar.setVisible(False)
        bottom_row.addWidget(self._progress_bar)

        # FPS label (region mode only)
        self._fps_label = QLabel("")
        self._fps_label.setStyleSheet(
            "color: #89b4fa; font-size: 14px; font-weight: 600;"
        )
        self._fps_label.setVisible(False)
        bottom_row.addWidget(self._fps_label)

        layout.addLayout(bottom_row)

        self._current_worker = None

    def _sync_aim_config(self):
        self._aim_config.offset_x = self._aim_offset_x.value()
        self._aim_config.offset_y = self._aim_offset_y.value()
        self._aim_config.offset_range = self._aim_offset_range.value()
        self._aim_config.toggle_vk = self._aim_hotkey.vk
        if self._current_worker and hasattr(self._current_worker, "aim_config"):
            self._current_worker.aim_config = self._aim_config
            if hasattr(self._current_worker, "_toggle_detector"):
                self._current_worker._toggle_detector.set_vk(self._aim_config.toggle_vk)

    def _on_aim_assist_toggled(self, checked: bool):
        self._aim_config.enabled = checked
        self._sync_aim_config()
        if checked:
            self._aim_assist_btn.setText("关闭辅助瞄准")
            self._aim_assist_btn.setStyleSheet(
                "background-color: #45475a; color: #a6e3a1; border: 1px solid #a6e3a1;"
            )
            if not (self._current_worker and self._region_stop_btn.isVisible()):
                self._set_status("辅助瞄准已开启，请先开始区域检测")
        else:
            self._aim_assist_btn.setText("开启辅助瞄准")
            self._aim_assist_btn.setStyleSheet("")
            self._set_status("辅助瞄准已关闭")

    def _on_aim_assist_hotkey_toggled(self, enabled: bool):
        """热键切换时同步按钮状态。"""
        self._aim_assist_btn.blockSignals(True)
        self._aim_assist_btn.setChecked(enabled)
        self._aim_assist_btn.blockSignals(False)
        self._on_aim_assist_toggled(enabled)

    def _on_aim_hotkey_changed(self, vk: int):
        self._aim_config.toggle_vk = vk
        self._sync_aim_config()
        self._set_status(f"辅助瞄准热键已设为: {self._aim_hotkey.text()}")

    def showEvent(self, event):
        super().showEvent(event)
        self._populate_class_filter()

    # ── Tab: 图片检测 ──
    def _build_image_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(12)

        # Source selector
        src_row = QHBoxLayout()
        src_row.setSpacing(10)
        src_row.addWidget(QLabel("图片:"))
        self._img_path = QLineEdit()
        self._img_path.setPlaceholderText("选择图片文件...")
        self._img_path.setMinimumHeight(34)
        src_row.addWidget(self._img_path, 1)
        img_browse = QPushButton("浏览")
        img_browse.setObjectName("browseBtn")
        img_browse.clicked.connect(lambda: self._browse_file(
            self._img_path, "选择图片", "图片文件 (*.jpg *.jpeg *.png *.bmp);;所有文件 (*)"
        ))
        src_row.addWidget(img_browse)

        self._img_start_btn = QPushButton("开始检测")
        self._img_start_btn.setObjectName("primaryBtn")
        self._img_start_btn.clicked.connect(self._start_image_detect)
        src_row.addWidget(self._img_start_btn)

        self._img_auto_save = QCheckBox("自动保存")
        self._img_auto_save.setChecked(True)
        self._img_auto_save.setStyleSheet("color: #a6adc8;")
        src_row.addWidget(self._img_auto_save)

        layout.addLayout(src_row)

        # Preview
        self._img_preview = QLabel()
        self._img_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_preview.setMinimumSize(320, 240)
        self._img_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._img_preview.setStyleSheet(
            "background-color: #111318; border: 1px solid #1e2030; border-radius: 6px;"
        )
        self._img_preview.setText("预览区域")
        self._img_preview.setStyleSheet(
            "background-color: #111318; border: 1px solid #1e2030;"
            "border-radius: 6px; color: #585b70; font-size: 14px;"
        )
        layout.addWidget(self._img_preview, 1)

        return w

    # ── Tab: 视频检测 ──
    def _build_video_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(12)

        src_row = QHBoxLayout()
        src_row.setSpacing(10)
        src_row.addWidget(QLabel("视频:"))
        self._vid_path = QLineEdit()
        self._vid_path.setPlaceholderText("选择视频文件...")
        self._vid_path.setMinimumHeight(34)
        src_row.addWidget(self._vid_path, 1)
        vid_browse = QPushButton("浏览")
        vid_browse.setObjectName("browseBtn")
        vid_browse.clicked.connect(lambda: self._browse_file(
            self._vid_path, "选择视频", "视频文件 (*.mp4 *.avi *.mov *.mkv);;所有文件 (*)"
        ))
        src_row.addWidget(vid_browse)

        self._vid_start_btn = QPushButton("开始检测")
        self._vid_start_btn.setObjectName("primaryBtn")
        self._vid_start_btn.clicked.connect(self._start_video_detect)
        src_row.addWidget(self._vid_start_btn)

        self._vid_stop_btn = QPushButton("停止")
        self._vid_stop_btn.clicked.connect(self._stop_worker)
        self._vid_stop_btn.setVisible(False)
        src_row.addWidget(self._vid_stop_btn)

        self._vid_auto_save = QCheckBox("自动保存")
        self._vid_auto_save.setChecked(True)
        self._vid_auto_save.setStyleSheet("color: #a6adc8;")
        src_row.addWidget(self._vid_auto_save)

        layout.addLayout(src_row)

        self._vid_preview = QLabel()
        self._vid_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._vid_preview.setMinimumSize(320, 240)
        self._vid_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._vid_preview.setStyleSheet(
            "background-color: #111318; border: 1px solid #1e2030;"
            "border-radius: 6px; color: #585b70; font-size: 14px;"
        )
        self._vid_preview.setText("预览区域")
        layout.addWidget(self._vid_preview, 1)

        return w

    # ── Tab: 区域检测 ──
    def _build_region_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(12)

        # ── 显示器选择行 ──
        monitor_row = QHBoxLayout()
        monitor_row.setSpacing(10)
        monitor_row.addWidget(QLabel("显示器:"))

        self._monitor_combo = QComboBox()
        self._monitor_combo.setMinimumHeight(34)
        self._monitor_combo.setMinimumWidth(280)
        self._monitor_combo.setStyleSheet("""
            QComboBox {
                background-color: #181a23;
                border: 1px solid #2e3040;
                border-radius: 4px;
                padding: 4px 8px;
                color: #cdd6f4;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background-color: #181a23;
                border: 1px solid #2e3040;
                color: #cdd6f4;
                selection-background-color: #252738;
            }
        """)
        monitor_row.addWidget(self._monitor_combo, 1)

        refresh_mon_btn = QPushButton("刷新")
        refresh_mon_btn.setObjectName("browseBtn")
        refresh_mon_btn.clicked.connect(self._detect_monitors)
        monitor_row.addWidget(refresh_mon_btn)

        monitor_row.addStretch()
        layout.addLayout(monitor_row)

        # ── 区域选择行 ──
        src_row = QHBoxLayout()
        src_row.setSpacing(10)
        src_row.addWidget(QLabel("区域:"))

        self._region_label = QLabel("未选择")
        self._region_label.setStyleSheet(
            "color: #6c7086; background-color: #181a23; border: 1px solid #2e3040;"
            "border-radius: 4px; padding: 6px 12px;"
        )
        self._region_label.setMinimumHeight(34)
        src_row.addWidget(self._region_label, 1)

        self._select_region_btn = QPushButton("选择区域")
        self._select_region_btn.setObjectName("browseBtn")
        self._select_region_btn.clicked.connect(self._select_region)
        src_row.addWidget(self._select_region_btn)

        self._region_start_btn = QPushButton("开始检测")
        self._region_start_btn.setObjectName("primaryBtn")
        self._region_start_btn.clicked.connect(self._start_region_detect)
        self._region_start_btn.setEnabled(False)
        src_row.addWidget(self._region_start_btn)

        self._region_stop_btn = QPushButton("停止")
        self._region_stop_btn.clicked.connect(self._stop_worker)
        self._region_stop_btn.setVisible(False)
        src_row.addWidget(self._region_stop_btn)

        self._region_auto_save = QCheckBox("自动保存")
        self._region_auto_save.setChecked(True)
        self._region_auto_save.setStyleSheet("color: #a6adc8;")
        src_row.addWidget(self._region_auto_save)

        # detect interval
        interval_layout = QHBoxLayout()
        interval_layout.setSpacing(4)
        interval_layout.addWidget(QLabel("检测间隔:"))
        self._region_interval = QSpinBox()
        self._region_interval.setRange(1, 10)
        self._region_interval.setValue(1)
        self._region_interval.setToolTip("每N帧检测一次，其余帧只显示原始画面")
        self._region_interval.setFixedWidth(50)
        self._region_interval.setStyleSheet("""
            QSpinBox {
                background-color: #181a23; border: 1px solid #2e3040;
                border-radius: 4px; padding: 4px; color: #cdd6f4;
            }
        """)
        interval_layout.addWidget(self._region_interval)
        src_row.addLayout(interval_layout)

        layout.addLayout(src_row)

        # ── 辅助瞄准 ──
        aim_row = QHBoxLayout()
        aim_row.setSpacing(10)

        self._aim_assist_btn = QPushButton("开启辅助瞄准")
        self._aim_assist_btn.setCheckable(True)
        self._aim_assist_btn.setObjectName("browseBtn")
        self._aim_assist_btn.setToolTip(
            "区域检测运行时生效：按下鼠标左键时自动瞄准；"
            "可用热键开关（默认鼠标侧键4）"
        )
        self._aim_assist_btn.toggled.connect(self._on_aim_assist_toggled)
        aim_row.addWidget(self._aim_assist_btn)

        aim_row.addWidget(QLabel("热键:"))
        self._aim_hotkey = HotkeyInput()
        self._aim_hotkey.hotkey_changed.connect(self._on_aim_hotkey_changed)
        aim_row.addWidget(self._aim_hotkey)

        aim_row.addWidget(QLabel("偏移X:"))
        self._aim_offset_x = QSpinBox()
        self._aim_offset_x.setRange(-200, 200)
        self._aim_offset_x.setValue(0)
        self._aim_offset_x.setFixedWidth(60)
        self._aim_offset_x.setToolTip("固定水平偏移（像素）")
        self._aim_offset_x.valueChanged.connect(self._sync_aim_config)
        aim_row.addWidget(self._aim_offset_x)

        aim_row.addWidget(QLabel("偏移Y:"))
        self._aim_offset_y = QSpinBox()
        self._aim_offset_y.setRange(-200, 200)
        self._aim_offset_y.setValue(0)
        self._aim_offset_y.setFixedWidth(60)
        self._aim_offset_y.setToolTip("固定垂直偏移（像素）")
        self._aim_offset_y.valueChanged.connect(self._sync_aim_config)
        aim_row.addWidget(self._aim_offset_y)

        aim_row.addWidget(QLabel("范围偏移:"))
        self._aim_offset_range = QSpinBox()
        self._aim_offset_range.setRange(0, 100)
        self._aim_offset_range.setValue(0)
        self._aim_offset_range.setFixedWidth(60)
        self._aim_offset_range.setToolTip("随机偏移范围 ±N 像素，用于调试")
        self._aim_offset_range.valueChanged.connect(self._sync_aim_config)
        aim_row.addWidget(self._aim_offset_range)

        aim_row.addStretch()
        layout.addLayout(aim_row)

        self._aim_config = AimAssistConfig()

        self._region_preview = QLabel()
        self._region_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._region_preview.setMinimumSize(320, 240)
        self._region_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._region_preview.setStyleSheet(
            "background-color: #111318; border: 1px solid #1e2030;"
            "border-radius: 6px; color: #585b70; font-size: 14px;"
        )
        self._region_preview.setText("预览区域")
        layout.addWidget(self._region_preview, 1)

        # Detect monitors on init
        self._monitors: list[dict] = []
        self._selected_monitor: dict | None = None
        self._detect_monitors()

        return w

    @property
    def _conf(self) -> float:
        return self._conf_slider.value() / 100.0

    @property
    def _device(self) -> str:
        return self._device_combo.currentText()

    @property
    def _imgsz(self) -> int:
        return int(self._imgsz_combo.currentText())

    @property
    def _half(self) -> bool:
        return self._half_cb.isChecked()

    @property
    def _out_dir(self) -> str:
        d = self._output_dir.text().strip()
        return d if d else str(Path.cwd() / "output")

    def _browse_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 YOLO 模型", "",
            "YOLO 模型文件 (*.pt *.onnx);;PyTorch 模型 (*.pt);;ONNX 模型 (*.onnx);;所有文件 (*)"
        )
        if path:
            self._model_path.setText(path)

    def _on_model_path_changed(self, text: str):
        """When model path changes, try loading class names from the pt file."""
        if not text.strip():
            return
        # Load model info directly into AppState so checkboxes appear immediately
        from features.model_inspector.logic import load_model_info
        try:
            info = load_model_info(text.strip())
            state = AppState()
            state.current_model_path = info.path
            state.current_model_names = info.class_names
            state.current_model_task = info.task
            self._populate_class_filter()
        except Exception:
            pass  # Silently ignore if file is not a valid model yet

    def _browse_file(self, target: QLineEdit, title: str, filter_str: str):
        path, _ = QFileDialog.getOpenFileName(self, title, "", filter_str)
        if path:
            target.setText(path)

    def _browse_output(self):
        path = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if path:
            self._output_dir.setText(path)

    def _detect_monitors(self):
        """Detect available monitors using mss and populate the combo box."""
        try:
            import mss
            with mss.mss() as sct:
                self._monitors = list(sct.monitors)
        except Exception as e:
            self._set_status(f"检测显示器失败: {e}", error=True)
            self._monitors = []

        self._monitor_combo.clear()
        # monitors[0] is the combined virtual desktop — skip it
        for i, m in enumerate(self._monitors):
            if i == 0:
                continue
            label = f"显示器 {i}: {m['width']}x{m['height']} (左上角 X:{m['left']} Y:{m['top']})"
            self._monitor_combo.addItem(label, userData=i)

    def _get_selected_monitor(self) -> dict | None:
        idx = self._monitor_combo.currentData()
        if idx is not None and 0 <= idx < len(self._monitors):
            return self._monitors[idx]
        return None

    def _select_region(self):
        monitor = self._get_selected_monitor()
        if not monitor:
            self._set_status("请先选择显示器", error=True)
            return
        self._selected_monitor = monitor
        self._selector = RegionSelector(monitor)
        self._selector.region_selected.connect(self._on_region_selected)
        self._selector.show()

    def _on_region_selected(self, left: int, top: int, width: int, height: int):
        """Convert monitor-relative coordinates to absolute screen coordinates."""
        monitor = self._selected_monitor
        if monitor:
            abs_left = monitor["left"] + left
            abs_top = monitor["top"] + top
        else:
            abs_left, abs_top = left, top

        self._selected_region = (abs_left, abs_top, width, height)
        mon_name = f"显示器{self._monitor_combo.currentData()}"
        self._region_label.setText(
            f"[{mon_name}] X:{abs_left} Y:{abs_top}   {width}x{height}"
        )
        self._region_label.setStyleSheet(
            "color: #89b4fa; background-color: #181a23; border: 1px solid #89b4fa;"
            "border-radius: 4px; padding: 6px 12px;"
        )
        self._region_start_btn.setEnabled(True)

    # ── Class filter ──
    def _populate_class_filter(self):
        """Populate checkboxes from AppState model names."""
        state = AppState()
        names = state.current_model_names

        # Skip if no names or already populated from same model
        current_path = state.current_model_path
        if not names:
            return
        if current_path == getattr(self, "_last_class_model_path", None):
            return
        self._last_class_model_path = current_path

        # Clear existing
        for cb in self._class_checkboxes:
            cb.deleteLater()
        self._class_checkboxes.clear()

        cols = 5
        for idx, (cls_id, cls_name) in enumerate(sorted(names.items())):
            cb = QCheckBox(f" {cls_name}")
            cb.setChecked(True)
            cb.setStyleSheet("""
                QCheckBox {
                    color: #cdd6f4;
                    spacing: 4px;
                    padding: 2px 4px;
                }
                QCheckBox::indicator {
                    width: 14px; height: 14px;
                    border: 1px solid #3e4058;
                    border-radius: 3px;
                    background-color: #181a23;
                }
                QCheckBox::indicator:checked {
                    background-color: #89b4fa;
                    border-color: #89b4fa;
                }
            """)
            cb.setProperty("class_id", cls_id)
            cb.toggled.connect(lambda _checked: self._update_class_count())
            self._class_checkboxes.append(cb)
            row = idx // cols
            col = idx % cols
            self._class_grid.addWidget(cb, row, col)

        self._update_class_count()

    def _update_class_count(self):
        selected = sum(1 for cb in self._class_checkboxes if cb.isChecked())
        total = len(self._class_checkboxes)
        self._class_count_label.setText(f"已选 {selected}/{total}")

    def _select_all_classes(self):
        for cb in self._class_checkboxes:
            cb.setChecked(True)
        self._update_class_count()

    def _deselect_all_classes(self):
        for cb in self._class_checkboxes:
            cb.setChecked(False)
        self._update_class_count()

    def _get_selected_class_ids(self) -> list[int] | None:
        """Return selected class IDs. None means all classes (no filter)."""
        if not self._class_checkboxes:
            return None
        ids = [cb.property("class_id") for cb in self._class_checkboxes if cb.isChecked()]
        # If all are selected, return None to skip filtering (faster)
        if len(ids) == len(self._class_checkboxes):
            return None
        return ids

    # ── Image detection ──
    def _start_image_detect(self):
        model = self._model_path.text().strip()
        image = self._img_path.text().strip()
        if not model or not image:
            self._set_status("请先选择模型和图片", error=True)
            return

        self._populate_class_filter()
        self._img_start_btn.setEnabled(False)
        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)

        self._current_worker = ImageDetectWorker(
            model, image, self._out_dir, self._conf, self._device,
            classes=self._get_selected_class_ids(),
            auto_save=self._img_auto_save.isChecked(),
            imgsz=self._imgsz, half=self._half,
        )
        self._current_worker.progress.connect(self._progress_bar.setValue)
        self._current_worker.preview.connect(self._show_preview_image)
        self._current_worker.status.connect(self._set_status)
        self._current_worker.error.connect(self._on_worker_error)
        self._current_worker.finished.connect(self._on_image_done)
        self._current_worker.start()

    def _on_image_done(self, save_path: str):
        self._img_start_btn.setEnabled(True)
        self._progress_bar.setVisible(False)
        self._set_status(f"完成 - {save_path}" if save_path else "完成")

    # ── Video detection ──
    def _start_video_detect(self):
        model = self._model_path.text().strip()
        video = self._vid_path.text().strip()
        if not model or not video:
            self._set_status("请先选择模型和视频", error=True)
            return

        self._populate_class_filter()
        self._vid_start_btn.setVisible(False)
        self._vid_stop_btn.setVisible(True)
        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)

        self._current_worker = VideoDetectWorker(
            model, video, self._out_dir, self._conf, self._device,
            classes=self._get_selected_class_ids(),
            auto_save=self._vid_auto_save.isChecked(),
            imgsz=self._imgsz, half=self._half,
        )
        self._current_worker.progress.connect(self._progress_bar.setValue)
        self._current_worker.preview.connect(self._show_preview_video)
        self._current_worker.status.connect(self._set_status)
        self._current_worker.error.connect(self._on_worker_error)
        self._current_worker.finished.connect(self._on_video_done)
        self._current_worker.start()

    def _on_video_done(self, save_path: str):
        self._vid_start_btn.setVisible(True)
        self._vid_stop_btn.setVisible(False)
        self._progress_bar.setVisible(False)
        self._set_status(f"完成 - {save_path}" if save_path else "完成")

    # ── Region detection ──
    def _start_region_detect(self):
        model = self._model_path.text().strip()
        if not model:
            self._set_status("请先选择模型", error=True)
            return
        if not hasattr(self, "_selected_region"):
            self._set_status("请先选择屏幕区域", error=True)
            return

        self._populate_class_filter()
        self._sync_aim_config()
        self._region_start_btn.setVisible(False)
        self._region_stop_btn.setVisible(True)
        self._fps_label.setVisible(True)
        self._progress_bar.setVisible(False)

        state = AppState()
        self._current_worker = RegionDetectWorker(
            model, self._selected_region, self._out_dir, self._conf, self._device,
            classes=self._get_selected_class_ids(),
            auto_save=self._region_auto_save.isChecked(),
            imgsz=self._imgsz, half=self._half,
            detect_interval=self._region_interval.value(),
            class_names=state.current_model_names,
            aim_config=self._aim_config,
        )
        self._current_worker.preview.connect(self._show_preview_region)
        self._current_worker.fps_update.connect(self._on_fps_update)
        self._current_worker.aim_assist_toggled.connect(self._on_aim_assist_hotkey_toggled)
        self._current_worker.finished.connect(self._on_region_done)
        self._current_worker.status.connect(self._set_status)
        self._current_worker.error.connect(self._on_worker_error)
        self._current_worker.start()

    def _on_region_done(self):
        self._region_start_btn.setVisible(True)
        self._region_stop_btn.setVisible(False)
        self._fps_label.setVisible(False)

    def _on_fps_update(self, fps: float):
        self._fps_label.setText(f"FPS: {fps:.1f}")

    # ── Common ──
    def shutdown(self):
        """停止后台线程，关闭窗口前调用。"""
        worker = self._current_worker
        if worker is None:
            return
        if hasattr(worker, "stop"):
            worker.stop()
        if worker.isRunning():
            worker.wait(5000)
        self._current_worker = None

    def _stop_worker(self):
        if self._current_worker and hasattr(self._current_worker, "stop"):
            self._current_worker.stop()
            if self._current_worker.isRunning():
                self._current_worker.wait(5000)
            self._current_worker = None
            self._reset_buttons()

    def _on_worker_error(self, msg: str):
        self._set_status(f"错误: {msg}", error=True)
        self._reset_buttons()

    def _reset_buttons(self):
        self._img_start_btn.setEnabled(True)
        self._vid_start_btn.setVisible(True)
        self._vid_stop_btn.setVisible(False)
        self._region_start_btn.setVisible(True)
        self._region_stop_btn.setVisible(False)
        self._progress_bar.setVisible(False)
        self._fps_label.setVisible(False)

    def _set_status(self, msg: str, error: bool = False):
        color = "#f38ba8" if error else "#6c7086"
        self._status_label.setStyleSheet(f"color: {color};")
        self._status_label.setText(msg)

    def _ndarray_to_pixmap(self, img: np.ndarray, target_w: int, target_h: int) -> QPixmap:
        """Convert BGR numpy array to QPixmap, scaled to fit target size."""
        h, w = img.shape[:2]
        if target_w <= 0 or target_h <= 0:
            target_w, target_h = w, h

        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        qimg = QImage(rgb.data, w, h, bytes_per_line,
                      QImage.Format.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(qimg)

        scale = min(target_w / w, target_h / h)
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))
        return pixmap.scaled(new_w, new_h, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)

    def _show_preview(self, img: np.ndarray, label: QLabel):
        w = label.width() or label.minimumWidth()
        h = label.height() or label.minimumHeight()
        if w > 0 and h > 0:
            pixmap = self._ndarray_to_pixmap(img, w, h)
            label.setPixmap(pixmap)

    def _show_preview_image(self, img: np.ndarray):
        self._show_preview(img, self._img_preview)

    def _show_preview_video(self, img: np.ndarray):
        self._show_preview(img, self._vid_preview)

    def _show_preview_region(self, qimg: QImage):
        """Receive QImage directly from region worker (safe cross-thread)."""
        pixmap = QPixmap.fromImage(qimg)
        w = self._region_preview.width() or self._region_preview.minimumWidth()
        h = self._region_preview.height() or self._region_preview.minimumHeight()
        if w > 0 and h > 0:
            scaled = pixmap.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            self._region_preview.setPixmap(scaled)
            self._set_status(f"[LOG] preview shown: {pixmap.width()}x{pixmap.height()}")
