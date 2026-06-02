from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QListWidget, QListWidgetItem,
    QFileDialog, QProgressBar, QScrollArea, QGridLayout,
    QSizePolicy,
)
from PySide6.QtCore import Qt, QThread, Signal
from features.model_inspector.logic import load_model_info, ModelInfo
from utils.app_state import AppState


class LoadModelWorker(QThread):
    finished = Signal(object)   # ModelInfo on success
    error = Signal(str)         # error message

    def __init__(self, pt_path: str):
        super().__init__()
        self.pt_path = pt_path

    def run(self):
        try:
            info = load_model_info(self.pt_path)
            self.finished.emit(info)
        except Exception as e:
            self.error.emit(str(e))


class ModelInspectorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self._info: ModelInfo | None = None

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(20)

        # ── 页面标题 ──
        title = QLabel("模型检测器")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        desc = QLabel("加载 YOLO 模型文件（.pt / .onnx），查看可检测的类别和模型信息")
        desc.setObjectName("pageDesc")
        layout.addWidget(desc)

        # ── 文件选择卡片 ──
        file_card = QFrame()
        file_card.setObjectName("card")
        file_layout = QHBoxLayout(file_card)
        file_layout.setContentsMargins(16, 16, 16, 16)
        file_layout.setSpacing(10)

        self._path_input = QLineEdit()
        self._path_input.setPlaceholderText("选择或输入模型文件路径 (.pt / .onnx)...")
        self._path_input.setMinimumHeight(36)
        file_layout.addWidget(self._path_input, 1)

        browse_btn = QPushButton("浏览")
        browse_btn.setObjectName("browseBtn")
        browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        browse_btn.clicked.connect(self._browse_file)
        file_layout.addWidget(browse_btn)

        self._load_btn = QPushButton("加载模型")
        self._load_btn.setObjectName("primaryBtn")
        self._load_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._load_btn.clicked.connect(self._load_model)
        self._load_btn.setEnabled(False)
        file_layout.addWidget(self._load_btn)

        layout.addWidget(file_card)

        # ── 加载进度条 ──
        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        self._progress.setFixedHeight(4)
        self._progress.setVisible(False)
        self._progress.setTextVisible(False)
        layout.addWidget(self._progress)

        # ── 信息区域 ──
        self._info_area = QWidget()
        self._info_area.setVisible(False)
        info_layout = QVBoxLayout(self._info_area)
        info_layout.setContentsMargins(0, 0, 0, 0)
        info_layout.setSpacing(16)

        # 统计卡片行
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)

        self._stat_task = self._make_stat_card("任务类型", "-")
        self._stat_classes = self._make_stat_card("可检测类别", "-")
        self._stat_model = self._make_stat_card("模型名称", "-")
        stats_row.addWidget(self._stat_task)
        stats_row.addWidget(self._stat_classes)
        stats_row.addWidget(self._stat_model)

        info_layout.addLayout(stats_row)

        # 类别列表卡片
        class_card = QFrame()
        class_card.setObjectName("card")
        class_layout = QVBoxLayout(class_card)
        class_layout.setContentsMargins(16, 16, 16, 16)
        class_layout.setSpacing(10)

        class_header = QHBoxLayout()
        class_title = QLabel("可检测类别")
        class_title.setObjectName("cardTitle")
        class_header.addWidget(class_title)

        class_header.addStretch()

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("搜索类别...")
        self._search_input.setFixedWidth(220)
        self._search_input.setMinimumHeight(30)
        self._search_input.textChanged.connect(self._filter_classes)
        class_header.addWidget(self._search_input)

        class_layout.addLayout(class_header)

        self._class_list = QListWidget()
        self._class_list.setMinimumHeight(200)
        self._class_list.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        class_layout.addWidget(self._class_list)

        info_layout.addWidget(class_card)

        layout.addWidget(self._info_area)
        layout.addStretch()

        scroll.setWidget(inner)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        # 监听输入变化启用加载按钮
        self._path_input.textChanged.connect(self._on_path_changed)

    def _make_stat_card(self, label: str, value: str) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        card.setMinimumSize(180, 80)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        val_label = QLabel(value)
        val_label.setObjectName("statValue")
        layout.addWidget(val_label)

        name_label = QLabel(label)
        name_label.setObjectName("statLabel")
        layout.addWidget(name_label)

        layout.addStretch()
        return card

    def _on_path_changed(self, text: str):
        self._load_btn.setEnabled(bool(text.strip()))

    def _browse_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 YOLO 模型文件",
            "", "YOLO 模型文件 (*.pt *.onnx);;PyTorch 模型 (*.pt);;ONNX 模型 (*.onnx);;所有文件 (*)"
        )
        if path:
            self._path_input.setText(path)

    def _load_model(self):
        pt_path = self._path_input.text().strip()
        if not pt_path:
            return

        self._load_btn.setEnabled(False)
        self._load_btn.setText("加载中...")
        self._progress.setVisible(True)
        self._info_area.setVisible(False)

        self._worker = LoadModelWorker(pt_path)
        self._worker.finished.connect(self._on_loaded)
        self._worker.error.connect(self._on_error)
        self._worker.finished.connect(lambda: self._worker.deleteLater())
        self._worker.error.connect(lambda: self._worker.deleteLater())
        self._worker.start()

    def _on_loaded(self, info: ModelInfo):
        self._info = info
        self._load_btn.setText("加载模型")
        self._load_btn.setEnabled(True)
        self._progress.setVisible(False)
        self._info_area.setVisible(True)

        # 更新统计卡片
        self._update_stat(self._stat_task, info.task or "检测")
        self._update_stat(self._stat_classes, str(info.num_classes))
        self._update_stat(self._stat_model, info.model_name or info.path)

        # 更新类别列表
        self._populate_class_list(info)

        # 同步到共享状态
        state = AppState()
        state.current_model_path = info.path
        state.current_model_names = info.class_names
        state.current_model_task = info.task

    def _on_error(self, msg: str):
        self._load_btn.setText("加载模型")
        self._load_btn.setEnabled(True)
        self._progress.setVisible(False)

        # Show error in list
        self._class_list.clear()
        item = QListWidgetItem(f"加载失败: {msg}")
        item.setForeground(Qt.GlobalColor("#f38ba8"))
        self._class_list.addItem(item)
        self._info_area.setVisible(True)

    def _update_stat(self, card: QFrame, value: str):
        val_label = card.findChild(QLabel, "statValue")
        if val_label:
            val_label.setText(value.upper() if value else "-")

    def _populate_class_list(self, info: ModelInfo):
        self._all_items: list[tuple[int, str]] = []
        self._class_list.clear()

        if not info.class_names:
            item = QListWidgetItem("无法读取类别信息")
            item.setForeground(Qt.GlobalColor("#6c7086"))
            self._class_list.addItem(item)
            return

        for cls_id in sorted(info.class_names.keys()):
            name = info.class_names[cls_id]
            text = f"  [{cls_id}]  {name}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, cls_id)
            self._class_list.addItem(item)
            self._all_items.append((cls_id, name))

    def _filter_classes(self, text: str):
        keyword = text.strip().lower()
        for i in range(self._class_list.count()):
            item = self._class_list.item(i)
            if not item:
                continue
            item_text = item.text().lower()
            item.setHidden(bool(keyword and keyword not in item_text))
