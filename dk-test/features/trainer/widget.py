import importlib
import os
import subprocess
import sys
import urllib.request
import urllib.error
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QFileDialog, QProgressBar,
    QListWidget, QListWidgetItem, QSpinBox, QComboBox,
    QSizePolicy, QScrollArea, QTextEdit, QMessageBox,
    QCheckBox,
)
from PySide6.QtCore import Qt, QThread, QTimer

from utils.app_state import AppState, is_frozen
from features.trainer.worker import (
    FrameExtractWorker, TrainWorker, build_dataset_yaml, count_annotations,
    import_labelstudio_export, HttpFileServer, _LsPushWorker,
)


class TrainerWidget(QWidget):
    def __init__(self):
        super().__init__()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        # ── 标题 ──
        title = QLabel("模型训练")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        desc = QLabel("从视频抽帧 → 标注数据 → 训练 YOLO 模型")
        desc.setObjectName("pageDesc")
        layout.addWidget(desc)

        # ═══════════════════════════════════════════
        # 全局设置: 工作目录
        # ═══════════════════════════════════════════
        work_dir_card = self._make_step_card("工作目录")
        wd_layout = QVBoxLayout(work_dir_card)
        wd_layout.setContentsMargins(16, 12, 16, 16)
        wd_layout.setSpacing(10)

        wd_desc = QLabel(
            "设置图片工作目录。完成抽帧后自动填入，也可以手动指定已有图片目录。"
        )
        wd_desc.setWordWrap(True)
        wd_desc.setStyleSheet("color: #a6adc8; font-size: 12px;")
        wd_layout.addWidget(wd_desc)

        wd_row = QHBoxLayout()
        self._work_dir = QLineEdit()
        self._work_dir.setPlaceholderText("选择图片工作目录（已有图片或抽帧输出目录）...")
        self._work_dir.setMinimumHeight(34)
        # Restore from saved state if available
        state = AppState()
        if state.work_dir:
            self._work_dir.setText(state.work_dir)
        self._work_dir.textChanged.connect(
            lambda t: self._on_work_dir_changed(t)
        )
        wd_row.addWidget(self._work_dir, 1)
        wd_browse_btn = QPushButton("浏览...")
        wd_browse_btn.setObjectName("browseBtn")
        wd_browse_btn.setFixedWidth(80)
        wd_browse_btn.clicked.connect(lambda: self._browse_dir(self._work_dir))
        wd_row.addWidget(wd_browse_btn)
        wd_layout.addLayout(wd_row)

        layout.addWidget(work_dir_card)

        # ═══════════════════════════════════════════
        # Step 1: 视频抽帧
        # ═══════════════════════════════════════════
        self._step1 = self._make_step_card("Step 1: 视频抽帧")
        s1 = QVBoxLayout(self._step1)
        s1.setContentsMargins(16, 12, 16, 16)
        s1.setSpacing(10)

        # Video list
        vid_row = QHBoxLayout()
        self._video_list = QListWidget()
        self._video_list.setMinimumHeight(80)
        self._video_list.setMaximumHeight(140)
        vid_row.addWidget(self._video_list, 1)

        vid_btns = QVBoxLayout()
        add_vid_btn = QPushButton("添加视频")
        add_vid_btn.setObjectName("browseBtn")
        add_vid_btn.clicked.connect(self._add_videos)
        vid_btns.addWidget(add_vid_btn)
        remove_vid_btn = QPushButton("移除选中")
        remove_vid_btn.setObjectName("browseBtn")
        remove_vid_btn.clicked.connect(self._remove_video)
        vid_btns.addWidget(remove_vid_btn)
        vid_btns.addStretch()
        vid_row.addLayout(vid_btns)
        s1.addLayout(vid_row)

        # Extract params
        ext_row = QHBoxLayout()
        ext_row.setSpacing(16)

        ext_row.addWidget(QLabel("间隔:"))
        self._ext_interval = QSpinBox()
        self._ext_interval.setRange(1, 9999)
        self._ext_interval.setValue(30)
        self._ext_interval.setFixedWidth(80)
        self._ext_interval.setStyleSheet(
            "QSpinBox { background:#181a23; border:1px solid #2e3040; "
            "border-radius:4px; padding:4px; color:#cdd6f4; }"
        )
        ext_row.addWidget(self._ext_interval)

        self._ext_mode = QComboBox()
        self._ext_mode.addItems(["帧", "秒"])
        self._ext_mode.setFixedWidth(60)
        ext_row.addWidget(self._ext_mode)

        ext_row.addWidget(QLabel("输出:"))
        self._ext_out = QLineEdit()
        self._ext_out.setPlaceholderText("抽帧图片保存目录...")
        self._ext_out.setMinimumHeight(34)
        ext_row.addWidget(self._ext_out, 1)
        ext_browse = QPushButton("...")
        ext_browse.setObjectName("browseBtn")
        ext_browse.setFixedWidth(36)
        ext_browse.clicked.connect(lambda: self._browse_dir(self._ext_out))
        ext_row.addWidget(ext_browse)

        self._ext_btn = QPushButton("开始抽帧")
        self._ext_btn.setObjectName("primaryBtn")
        self._ext_btn.clicked.connect(self._start_extract)
        ext_row.addWidget(self._ext_btn)

        s1.addLayout(ext_row)

        # Extract progress
        self._ext_progress = QProgressBar()
        self._ext_progress.setRange(0, 100)
        self._ext_progress.setFixedHeight(6)
        self._ext_progress.setTextVisible(False)
        self._ext_progress.setVisible(False)
        s1.addWidget(self._ext_progress)

        layout.addWidget(self._step1)

        # ═══════════════════════════════════════════
        # Step 2: 数据标注
        # ═══════════════════════════════════════════
        self._step2 = self._make_step_card("Step 2: 数据标注")
        s2 = QVBoxLayout(self._step2)
        s2.setContentsMargins(16, 12, 16, 16)
        s2.setSpacing(10)

        # Class names
        cls_row = QHBoxLayout()
        cls_row.addWidget(QLabel("类别名称:"))
        cls_row.addWidget(QLabel("(逗号分隔, 如: person,car,dog)"))
        self._class_names = QLineEdit()
        self._class_names.setPlaceholderText("person, car, dog, ...")
        self._class_names.setMinimumHeight(34)
        cls_row.addWidget(self._class_names, 1)
        s2.addLayout(cls_row)

        # Tool selector row
        tool_sel_row = QHBoxLayout()
        tool_sel_row.addWidget(QLabel("标注工具:"))
        self._anno_tool_combo = QComboBox()
        self._anno_tool_combo.addItems(["Label Studio", "LabelImg"])
        self._anno_tool_combo.setCurrentText("Label Studio")
        self._anno_tool_combo.setMinimumHeight(30)
        self._anno_tool_combo.setFixedWidth(180)
        self._anno_tool_combo.currentTextChanged.connect(self._on_anno_tool_changed)
        tool_sel_row.addWidget(self._anno_tool_combo)
        tool_sel_row.addStretch()
        s2.addLayout(tool_sel_row)

        # ── Label Studio buttons ──
        self._ls_widget = QWidget()
        ls_row = QHBoxLayout(self._ls_widget)
        ls_row.setContentsMargins(0, 0, 0, 0)
        ls_row.setSpacing(10)

        self._ls_start_btn = QPushButton("启动 Label Studio")
        self._ls_start_btn.setObjectName("primaryBtn")
        self._ls_start_btn.clicked.connect(self._launch_labelstudio)
        ls_row.addWidget(self._ls_start_btn)

        self._ls_open_btn = QPushButton("打开网页")
        self._ls_open_btn.setObjectName("browseBtn")
        self._ls_open_btn.clicked.connect(lambda: os.startfile("http://localhost:8080"))
        ls_row.addWidget(self._ls_open_btn)

        self._ls_import_btn = QPushButton("导入 LS 导出")
        self._ls_import_btn.setObjectName("browseBtn")
        self._ls_import_btn.clicked.connect(self._import_labelstudio_export)
        ls_row.addWidget(self._ls_import_btn)

        ls_row.addStretch()
        s2.addWidget(self._ls_widget)

        # ── Label Studio advanced: image server + SDK push ──
        self._ls_advanced_widget = QWidget()
        ls_adv = QVBoxLayout(self._ls_advanced_widget)
        ls_adv.setContentsMargins(0, 8, 0, 0)
        ls_adv.setSpacing(8)

        # Row 1: API token
        api_row = QHBoxLayout()
        api_row.addWidget(QLabel("API Token:"))
        self._ls_api_token = QLineEdit()
        self._ls_api_token.setPlaceholderText("从 Label Studio > Account > API Token 获取")
        self._ls_api_token.setMinimumHeight(30)
        api_row.addWidget(self._ls_api_token, 1)
        ls_adv.addLayout(api_row)

        # Row 2: File server
        fs_row = QHBoxLayout()
        self._ls_start_server_btn = QPushButton("启动图片服务")
        self._ls_start_server_btn.setObjectName("primaryBtn")
        self._ls_start_server_btn.clicked.connect(self._start_image_server)
        fs_row.addWidget(self._ls_start_server_btn)

        self._ls_server_status = QLabel("图片服务: 未启动")
        self._ls_server_status.setStyleSheet("color: #6c7086;")
        fs_row.addWidget(self._ls_server_status)
        fs_row.addStretch()
        ls_adv.addLayout(fs_row)

        # Row 3: Push images
        push_row = QHBoxLayout()
        self._ls_push_btn = QPushButton("推送图片到 Label Studio")
        self._ls_push_btn.setObjectName("browseBtn")
        self._ls_push_btn.clicked.connect(self._push_images_to_labelstudio)
        self._ls_push_btn.setEnabled(False)
        push_row.addWidget(self._ls_push_btn)

        self._ls_pb_progress = QProgressBar()
        self._ls_pb_progress.setRange(0, 100)
        self._ls_pb_progress.setFixedHeight(6)
        self._ls_pb_progress.setTextVisible(False)
        self._ls_pb_progress.setVisible(False)
        push_row.addWidget(self._ls_pb_progress, 1)
        ls_adv.addLayout(push_row)

        s2.addWidget(self._ls_advanced_widget)

        # ── LabelImg buttons ──
        self._li_widget = QWidget()
        li_row = QHBoxLayout(self._li_widget)
        li_row.setContentsMargins(0, 0, 0, 0)
        li_row.setSpacing(10)

        self._li_start_btn = QPushButton("打开 LabelImg")
        self._li_start_btn.setObjectName("primaryBtn")
        self._li_start_btn.clicked.connect(self._launch_labelimg)
        li_row.addWidget(self._li_start_btn)

        open_dir_btn = QPushButton("打开图片目录")
        open_dir_btn.setObjectName("browseBtn")
        open_dir_btn.clicked.connect(self._open_frames_dir)
        li_row.addWidget(open_dir_btn)
        li_row.addStretch()
        s2.addWidget(self._li_widget)

        # Annotation status
        anno_row = QHBoxLayout()
        self._anno_status = QLabel("已标注: - / -")
        self._anno_status.setStyleSheet("color: #a6adc8;")
        anno_row.addWidget(self._anno_status)
        anno_row.addStretch()

        refresh_btn = QPushButton("刷新标注统计")
        refresh_btn.setObjectName("browseBtn")
        refresh_btn.clicked.connect(self._refresh_annotation_count)
        anno_row.addWidget(refresh_btn)
        s2.addLayout(anno_row)

        # Dynamic hint
        self._anno_hint = self._make_hint("")
        s2.addWidget(self._anno_hint)

        # Initial state
        self._on_anno_tool_changed("Label Studio")

        layout.addWidget(self._step2)

        # ═══════════════════════════════════════════
        # Step 3: 模型训练
        # ═══════════════════════════════════════════
        self._step3 = self._make_step_card("Step 3: 模型训练")
        s3 = QVBoxLayout(self._step3)
        s3.setContentsMargins(16, 12, 16, 16)
        s3.setSpacing(10)

        # Base model
        base_row = QHBoxLayout()
        base_row.addWidget(QLabel("基础模型:"))
        self._base_model = QLineEdit()
        self._base_model.setPlaceholderText("yolo26n.pt 或其他预训练权重...")
        self._base_model.setMinimumHeight(34)
        state = AppState()
        if state.current_model_path:
            self._base_model.setText(state.current_model_path)
        base_row.addWidget(self._base_model, 1)
        base_browse = QPushButton("浏览")
        base_browse.setObjectName("browseBtn")
        base_browse.clicked.connect(self._browse_base_model)
        base_row.addWidget(base_browse)
        s3.addLayout(base_row)

        # Training hyperparams
        hp_row = QHBoxLayout()
        hp_row.setSpacing(16)

        hp_row.addWidget(QLabel("Epochs:"))
        self._epochs = QSpinBox()
        self._epochs.setRange(1, 10000)
        self._epochs.setValue(100)
        self._epochs.setFixedWidth(80)
        hp_row.addWidget(self._epochs)

        hp_row.addWidget(QLabel("Batch:"))
        self._batch = QSpinBox()
        self._batch.setRange(1, 512)
        self._batch.setValue(16)
        self._batch.setFixedWidth(70)
        hp_row.addWidget(self._batch)

        hp_row.addWidget(QLabel("imgsz:"))
        self._train_imgsz = QComboBox()
        self._train_imgsz.addItems(["320", "416", "640", "960"])
        self._train_imgsz.setCurrentText("640")
        self._train_imgsz.setFixedWidth(80)
        hp_row.addWidget(self._train_imgsz)

        hp_row.addWidget(QLabel("设备:"))
        self._train_device = QComboBox()
        self._train_device.addItems(["cpu", "0"])
        self._train_device.setCurrentIndex(0)
        self._train_device.setFixedWidth(80)
        hp_row.addWidget(self._train_device)

        hp_row.addStretch()
        s3.addLayout(hp_row)

        # Action row
        act_row = QHBoxLayout()

        self._build_yaml_btn = QPushButton("构建数据集")
        self._build_yaml_btn.setObjectName("browseBtn")
        self._build_yaml_btn.clicked.connect(self._build_dataset)
        act_row.addWidget(self._build_yaml_btn)

        self._train_btn = QPushButton("开始训练")
        self._train_btn.setObjectName("primaryBtn")
        self._train_btn.clicked.connect(self._start_training)
        self._train_btn.setEnabled(False)
        act_row.addWidget(self._train_btn)

        doc_btn = QPushButton("查看文档")
        doc_btn.setObjectName("browseBtn")
        doc_btn.clicked.connect(self._show_docs)
        act_row.addWidget(doc_btn)

        act_row.addStretch()
        s3.addLayout(act_row)

        # Training progress
        self._train_progress = QProgressBar()
        self._train_progress.setRange(0, 100)
        self._train_progress.setFixedHeight(6)
        self._train_progress.setTextVisible(False)
        self._train_progress.setVisible(False)
        s3.addWidget(self._train_progress)

        layout.addWidget(self._step3)
        layout.addStretch()

        scroll.setWidget(inner)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        # ── 底部状态 ──
        self._status_label = QLabel("就绪")
        self._status_label.setStyleSheet("color: #6c7086; padding: 8px 32px;")
        layout.addWidget(self._status_label)

        self._current_worker: QThread | None = None
        self._data_yaml_path: str = ""
        self._ls_process: subprocess.Popen | None = None
        self._ls_check_timer: QTimer | None = None
        self._ls_retries: int = 0
        self._http_server: HttpFileServer | None = None
        self._server_port: int = 0
        self._refresh_annotation_count()

    def _make_step_card(self, title: str) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        return card

    def _make_hint(self, text: str) -> QLabel:
        hint = QLabel(text)
        hint.setStyleSheet(
            "color: #6c7086; font-size: 12px; background:#181a23; "
            "border-radius:4px; padding:8px 12px;"
        )
        hint.setWordWrap(True)
        return hint

    # ── Venv detection ──
    def _get_venv_python(self) -> str:
        """
        Return the venv Python interpreter path if we are inside a venv,
        otherwise return sys.executable. This ensures label_studio and other
        pip-installed tools are found regardless of how the app was launched.

        In frozen (PyInstaller) mode, sys.executable IS the app itself,
        so we look for a system Python as fallback.
        """
        # If running in a venv, sys.executable is already the venv python
        exe = Path(sys.executable)
        venv_cfg = exe.parent.parent / "pyvenv.cfg"
        if venv_cfg.exists():
            return sys.executable

        # In frozen mode, look for a system Python or bundled python
        if is_frozen():
            # Try common Python install locations
            for candidate in [
                Path("C:/Python310/python.exe"),
                Path("C:/Program Files/Python310/python.exe"),
                Path.home() / "AppData/Local/Programs/Python/Python310/python.exe",
                Path.home() / "AppData/Local/Programs/Python/Python311/python.exe",
                Path.home() / "AppData/Local/Programs/Python/Python312/python.exe",
            ]:
                if candidate.exists():
                    return str(candidate)
            # Last resort: try 'python' on PATH
            return "python"

        # Walk up from the app directory looking for .venv/Scripts/python.exe
        root = Path(__file__).resolve().parent.parent.parent.parent  # -> yolov26/
        for candidate in [
            root / ".venv" / "Scripts" / "python.exe",
            root / "venv" / "Scripts" / "python.exe",
            root / ".venv" / "bin" / "python",
            root / "venv" / "bin" / "python",
        ]:
            if candidate.exists():
                return str(candidate)

        # Fallback to whatever Python we are running under
        return sys.executable

    # ── Work directory ──
    def _get_work_dir(self) -> str:
        """
        Return the effective working directory.
        Priority: 1) manually-set work_dir, 2) frame extraction output dir.
        """
        manual = self._work_dir.text().strip()
        if manual:
            return manual
        return self._ext_out.text().strip()

    def _on_work_dir_changed(self, path: str):
        """Persist work_dir to AppState and refresh annotation count."""
        AppState().work_dir = path
        self._refresh_annotation_count()

    # ── Step 1 helpers ──
    def _add_videos(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择视频文件", "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv *.webm);;所有文件 (*)"
        )
        for p in paths:
            if not self._find_video_item(p):
                item = QListWidgetItem(p)
                item.setToolTip(p)
                self._video_list.addItem(item)

    def _find_video_item(self, path: str):
        for i in range(self._video_list.count()):
            if self._video_list.item(i).text() == path:
                return self._video_list.item(i)
        return None

    def _remove_video(self):
        for item in self._video_list.selectedItems():
            row = self._video_list.row(item)
            self._video_list.takeItem(row)

    def _start_extract(self):
        videos = [self._video_list.item(i).text()
                  for i in range(self._video_list.count())]
        if not videos:
            self._set_status("请先添加视频文件", error=True)
            return

        out_dir = self._ext_out.text().strip()
        if not out_dir:
            self._set_status("请选择抽帧输出目录", error=True)
            return

        self._ext_btn.setEnabled(False)
        self._ext_progress.setVisible(True)
        self._ext_progress.setValue(0)

        by_frame = (self._ext_mode.currentText() == "帧")
        self._current_worker = FrameExtractWorker(
            videos, out_dir, self._ext_interval.value(), by_frame
        )
        self._current_worker.progress.connect(self._ext_progress.setValue)
        self._current_worker.status.connect(self._set_status)
        self._current_worker.error.connect(self._on_worker_error)
        self._current_worker.finished.connect(self._on_extract_done)
        self._current_worker.start()

    def _on_extract_done(self, out_dir: str):
        self._ext_btn.setEnabled(True)
        self._ext_progress.setVisible(False)
        # Auto-populate work directory from extraction output
        self._work_dir.setText(out_dir)
        self._set_status(f"抽帧完成 — {out_dir}")
        self._refresh_annotation_count()

    # ── Step 2 helpers ──
    def _refresh_annotation_count(self):
        out_dir = self._get_work_dir()
        if out_dir:
            annotated, total = count_annotations(out_dir)
            self._anno_status.setText(f"已标注: {annotated} / {total} 张")
        else:
            self._anno_status.setText("已标注: - / -")

    def _check_labelimg_installed(self) -> bool:
        """Check if labelImg is importable."""
        try:
            importlib.import_module("labelImg")
            return True
        except ImportError:
            pass
        # Also check via pip list
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "show", "labelImg"],
                capture_output=True, text=True
            )
            return result.returncode == 0
        except Exception:
            return False

    def _install_labelimg(self) -> bool:
        """Install labelImg via pip. Returns True on success."""
        try:
            self._set_status("正在安装 LabelImg...")
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "labelImg"],
                capture_output=True, text=True, timeout=120
            )
            if result.returncode == 0:
                self._set_status("LabelImg 安装成功")
                return True
            else:
                self._set_status(f"LabelImg 安装失败: {result.stderr}", error=True)
                return False
        except subprocess.TimeoutExpired:
            self._set_status("LabelImg 安装超时", error=True)
            return False
        except Exception as e:
            self._set_status(f"LabelImg 安装异常: {e}", error=True)
            return False

    def _launch_labelimg(self):
        frames_dir = self._get_work_dir()
        if not frames_dir or not Path(frames_dir).exists():
            self._set_status("请先设置工作目录（抽帧输出或已有图片目录）", error=True)
            return

        # In frozen mode, warn that LabelImg needs system Python
        if is_frozen():
            QMessageBox.information(
                self, "提示",
                "当前运行的是打包版本，LabelImg 需要系统安装 Python。\n\n"
                "请安装 Python 3.10+ 并运行:\n"
                "  pip install labelImg\n"
                "  labelImg\n\n"
                f"然后手动打开图片目录:\n{frames_dir}"
            )
            return

        # Write predefined_classes.txt for LabelImg
        classes_text = self._class_names.text().strip()
        if classes_text:
            cls_file = Path(frames_dir) / "predefined_classes.txt"
            names = [n.strip() for n in classes_text.split(",") if n.strip()]
            with open(cls_file, "w", encoding="utf-8") as f:
                f.write("\n".join(names))

        # Check / install labelImg
        if not self._check_labelimg_installed():
            reply = QMessageBox.question(
                self, "LabelImg 未安装",
                "检测到 LabelImg 未安装，是否现在安装?\n\n"
                "安装命令: pip install labelImg",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                if not self._install_labelimg():
                    QMessageBox.warning(
                        self, "安装失败",
                        "LabelImg 安装失败，请手动安装:\n"
                        "  pip install labelImg\n\n"
                        "或使用其他 YOLO 格式标注工具。"
                    )
                    return
            else:
                QMessageBox.information(
                    self, "提示",
                    "请手动安装 LabelImg:\n"
                    "  pip install labelImg\n\n"
                    "或使用其他 YOLO 格式标注工具打开图片目录。"
                )
                return

        # Launch labelImg — try multiple methods
        args = [frames_dir]
        if classes_text:
            args.append(str(Path(frames_dir) / "predefined_classes.txt"))

        launched = False
        errors = []

        # Method 1: console_scripts entry point (Scripts/labelImg.exe on Windows)
        try:
            labelimg_exe = Path(sys.executable).parent / "labelImg.exe"
            if labelimg_exe.exists():
                subprocess.Popen([str(labelimg_exe)] + args, cwd=frames_dir)
                launched = True
            else:
                subprocess.Popen(["labelImg"] + args, cwd=frames_dir, shell=True)
                launched = True
        except Exception as e:
            errors.append(f"labelImg cmd: {e}")

        # Method 2: python -c invoking the main function directly
        if not launched:
            try:
                launch_code = (
                    "from labelImg.labelImg import main;"
                    f"main({[str(a) for a in args]})"
                )
                subprocess.Popen(
                    [sys.executable, "-c", launch_code], cwd=frames_dir
                )
                launched = True
            except Exception as e:
                errors.append(f"labelImg main(): {e}")

        # Method 3: run the labelImg.py script directly
        if not launched:
            try:
                import labelImg
                pkg_dir = Path(labelImg.__path__[0])
                script = pkg_dir / "labelImg.py"
                if script.exists():
                    subprocess.Popen(
                        [sys.executable, str(script)] + args, cwd=frames_dir
                    )
                    launched = True
            except Exception as e:
                errors.append(f"labelImg script: {e}")

        if launched:
            self._set_status("LabelImg 已启动")
        else:
            self._set_status("启动 LabelImg 失败", error=True)
            QMessageBox.warning(
                self, "启动失败",
                f"无法启动 LabelImg:\n" + "\n".join(errors) +
                f"\n\n请尝试在命令行中手动启动:\n"
                f"  labelImg {frames_dir}"
            )

    def _open_frames_dir(self):
        out_dir = self._get_work_dir()
        if out_dir and Path(out_dir).exists():
            os.startfile(out_dir)
        else:
            self._set_status("请先设置工作目录", error=True)

    def _on_anno_tool_changed(self, tool: str):
        """Show/hide tool-specific UI based on selection."""
        if tool == "Label Studio":
            self._ls_widget.setVisible(True)
            self._li_widget.setVisible(False)
            self._anno_hint.setText(
                "Label Studio 使用流程:\n"
                "方法 A (推荐 - 自动导入):\n"
                "1. 点击「启动 Label Studio」→ 自动打开浏览器\n"
                "2. 注册账号，点击右上角头像 → Account 复制 API Token\n"
                "3. 粘贴 Token，点击「启动图片服务」→「推送图片到 LS」\n"
                "4. 在 LS 中打开「YOLO 标注项目」开始标注\n\n"
                "方法 B (手动上传):\n"
                "1. 启动 LS → 创建项目 → Import 上传图片\n"
                "2. Settings > Labeling Interface > Code 粘贴:\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "<View>\n"
                '  <Image name="image" value="$image"/>\n'
                '  <RectangleLabels name="label" toName="image">\n'
                '    <Label value="__CLASS_NAMES__" background="#FF0000"/>\n'
                "  </RectangleLabels>\n"
                "</View>\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                "标注完成后: 项目 → Export → YOLO 格式 → 下载 zip\n"
                "回到本工具点击「导入 LS 导出」选择该 zip"
            )
        else:
            self._ls_widget.setVisible(False)
            self._li_widget.setVisible(True)
            self._anno_hint.setText(
                "LabelImg 使用流程:\n"
                "1. 点击「打开 LabelImg」, 自动安装并启动\n"
                "2. 在工具中打开图片目录进行框选标注\n"
                "3. 标注自动保存为同名 .txt (YOLO 格式)\n"
                "4. 标注完成后点击「刷新标注统计」确认"
            )

    # ── Label Studio ──
    def _check_labelstudio_installed(self) -> bool:
        try:
            importlib.import_module("label_studio")
            return True
        except ImportError:
            pass
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "show", "label-studio"],
                capture_output=True, text=True
            )
            return result.returncode == 0
        except Exception:
            return False

    def _install_labelstudio(self) -> bool:
        try:
            self._set_status("正在安装 Label Studio (可能需要几分钟)...")
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "label-studio"],
                capture_output=True, text=True, timeout=300
            )
            if result.returncode == 0:
                self._set_status("Label Studio 安装成功")
                return True
            else:
                self._set_status(f"安装失败: {result.stderr[:200]}", error=True)
                return False
        except subprocess.TimeoutExpired:
            self._set_status("安装超时，请手动 pip install label-studio", error=True)
            return False

    def _launch_labelstudio(self):
        work_dir = self._get_work_dir()
        if not work_dir or not Path(work_dir).exists():
            self._set_status("请先设置工作目录（抽帧输出或已有图片目录）", error=True)
            return

        # In frozen mode, we need a system Python to run label-studio
        if is_frozen():
            python_exe = self._get_venv_python()
            if python_exe == "python" or not Path(python_exe).exists():
                QMessageBox.warning(
                    self, "需要 Python 环境",
                    "当前运行的是打包版本，启动 Label Studio 需要系统安装 Python。\n\n"
                    "请安装 Python 3.10+ 并确保 python 在 PATH 中。\n"
                    "安装后运行:\n"
                    "  pip install label-studio\n"
                    "  label-studio start\n\n"
                    "然后手动访问 http://localhost:8080"
                )
                return
            # Try to check if label-studio is available on system python
            try:
                result = subprocess.run(
                    [python_exe, "-m", "pip", "show", "label-studio"],
                    capture_output=True, text=True, timeout=10
                )
                if result.returncode != 0:
                    reply = QMessageBox.question(
                        self, "Label Studio 未安装",
                        "系统 Python 中未检测到 Label Studio，是否安装?\n\n"
                        f"将运行: {python_exe} -m pip install label-studio\n\n"
                        "注意: 安装包较大 (~200MB)，可能需要几分钟。",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                    )
                    if reply == QMessageBox.StandardButton.Yes:
                        self._set_status("正在安装 Label Studio...")
                        install_result = subprocess.run(
                            [python_exe, "-m", "pip", "install", "label-studio"],
                            capture_output=True, text=True, timeout=300
                        )
                        if install_result.returncode != 0:
                            self._set_status("安装失败", error=True)
                            QMessageBox.warning(self, "安装失败",
                                f"Label Studio 安装失败:\n{install_result.stderr[:300]}")
                            return
                    else:
                        return
            except Exception:
                pass  # Fall through and try to launch anyway
        else:
            if not self._check_labelstudio_installed():
                reply = QMessageBox.question(
                    self, "Label Studio 未安装",
                    "检测到 Label Studio 未安装，是否现在安装?\n\n"
                    "pip install label-studio\n\n"
                    "注意: 安装包较大 (~200MB)，可能需要几分钟。",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    if not self._install_labelstudio():
                        return
                else:
                    QMessageBox.information(
                        self, "手动安装",
                        "请手动安装:\n  pip install label-studio\n\n"
                        "然后运行:\n  label-studio start"
                    )
                    return

        # Stop any existing process
        if self._ls_process and self._ls_process.poll() is None:
            self._ls_process.terminate()
            self._ls_process = None

        # Use venv Python to ensure label-studio is found
        python_exe = self._get_venv_python()

        # Launch label-studio server with stderr capture for debugging
        try:
            self._ls_process = subprocess.Popen(
                [python_exe, "-m", "label_studio", "start"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            self._set_status("Label Studio 启动中... (检查端口 8080)")

            # Poll for readiness in a background QTimer
            self._ls_retries = 0
            if self._ls_check_timer:
                self._ls_check_timer.stop()
            self._ls_check_timer = QTimer(self)
            self._ls_check_timer.timeout.connect(self._check_ls_ready)
            self._ls_check_timer.start(1000)  # every 1 second
        except Exception as e:
            self._set_status(f"启动 Label Studio 失败: {e}", error=True)

    def _check_ls_ready(self):
        """Poll http://localhost:8080 to verify Label Studio is running."""
        self._ls_retries += 1
        try:
            resp = urllib.request.urlopen("http://localhost:8080/", timeout=1.5)
            resp.read()
            # Success — server is responding
            if self._ls_check_timer:
                self._ls_check_timer.stop()
            self._set_status("Label Studio 已启动")
            QTimer.singleShot(500, lambda: os.startfile("http://localhost:8080"))
        except (urllib.error.URLError, ConnectionError, OSError, TimeoutError):
            if self._ls_retries >= 12:  # ~12 seconds total
                if self._ls_check_timer:
                    self._ls_check_timer.stop()
                stderr_output = ""
                if self._ls_process and self._ls_process.stderr:
                    try:
                        stderr_output = self._ls_process.stderr.read().decode(
                            "utf-8", errors="replace"
                        )[:800]
                    except Exception:
                        stderr_output = "(无法读取错误输出)"
                # Check if process exited early
                exit_code = None
                if self._ls_process:
                    exit_code = self._ls_process.poll()
                self._set_status("Label Studio 启动超时", error=True)
                QMessageBox.warning(
                    self, "启动超时",
                    f"Label Studio 未能在 {self._ls_retries} 秒内启动。\n\n"
                    f"可能的原因:\n"
                    f"1. 端口 8080 已被占用\n"
                    f"2. 安装损坏\n"
                    f"3. 首次启动需要下载额外依赖\n\n"
                    f"进程退出码: {exit_code if exit_code is not None else '仍在运行'}\n"
                    f"Python 路径: {self._get_venv_python()}\n\n"
                    f"错误输出:\n{stderr_output}\n\n"
                    f"请尝试在命令行手动启动检查:\n"
                    f"  label-studio start"
                )

    def _import_labelstudio_export(self):
        """Import a Label Studio YOLO-format export zip and extract to frames dir."""
        frames_dir = self._get_work_dir()
        if not frames_dir:
            self._set_status("请先设置工作目录", error=True)
            return

        zip_path, _ = QFileDialog.getOpenFileName(
            self, "选择 Label Studio YOLO 导出文件",
            "", "ZIP 文件 (*.zip);;所有文件 (*)"
        )
        if not zip_path:
            return

        try:
            count = import_labelstudio_export(zip_path, frames_dir)
            self._refresh_annotation_count()
            annotated, total = count_annotations(frames_dir) if Path(frames_dir).exists() else (0, 0)
            QMessageBox.information(
                self, "导入成功",
                f"已从 Label Studio 导出导入 {count} 个标注文件。\n"
                f"当前标注: {annotated} / {total} 张"
            )
            self._set_status(f"导入 {count} 个标注文件")
        except Exception as e:
            self._set_status(f"导入失败: {e}", error=True)
            QMessageBox.warning(self, "导入失败", str(e))

    # ── Image HTTP Server ──
    def _start_image_server(self):
        """Start the HTTP file server serving the working directory."""
        work_dir = self._get_work_dir()
        if not work_dir or not Path(work_dir).exists():
            self._set_status("请先设置工作目录", error=True)
            return

        # Stop existing server if any
        if self._http_server and self._http_server.isRunning():
            self._set_status("图片服务已在运行中", error=True)
            return

        self._http_server = HttpFileServer(work_dir, port=0)
        self._http_server.server_ready.connect(self._on_server_ready)
        self._http_server.server_error.connect(
            lambda msg: self._set_status(f"图片服务错误: {msg}", error=True)
        )
        self._http_server.server_stopped.connect(
            lambda: self._ls_server_status.setText("图片服务: 未启动")
        )
        self._http_server.start()
        self._ls_server_status.setText("图片服务: 启动中...")
        self._ls_start_server_btn.setEnabled(False)
        self._set_status("正在启动图片 HTTP 服务...")

    def _on_server_ready(self, port: int):
        """Called when the HTTP file server is listening."""
        self._server_port = port
        self._ls_server_status.setText(f"图片服务: http://localhost:{port} ✓")
        self._ls_push_btn.setEnabled(True)
        self._ls_start_server_btn.setEnabled(True)
        self._set_status(f"图片服务已启动 → http://localhost:{port}")
        # Update hint to show the server URL
        self._anno_hint.setText(
            f"图片服务已启动: http://localhost:{port}\n"
            f"1. 在 Label Studio 中注册账号，获取 API Token (右上角头像 → Account)\n"
            f"2. 将 Token 粘贴到上方输入框\n"
            f"3. 点击「推送图片到 Label Studio」自动导入所有图片"
        )

    def _push_images_to_labelstudio(self):
        """
        Use label_studio_sdk to create/update a Label Studio project
        with all images in the working directory pointed at the local HTTP server.
        """
        work_dir = self._get_work_dir()
        if not work_dir or not Path(work_dir).exists():
            self._set_status("请先设置工作目录", error=True)
            return

        port = self._server_port
        if not port:
            self._set_status("请先启动图片服务", error=True)
            return

        api_token = self._ls_api_token.text().strip()
        if not api_token:
            QMessageBox.information(
                self, "需要 API Token",
                "请先在 Label Studio 网页中:\n"
                "1. 登录你的账号\n"
                "2. 点击右上角头像 → Account & Settings\n"
                "3. 复制 API Token\n"
                "4. 粘贴到本工具的 API Token 输入框中"
            )
            return

        # Gather image files
        img_dir = Path(work_dir)
        image_extensions = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
        image_files = sorted(
            f for f in img_dir.iterdir()
            if f.suffix.lower() in image_extensions and f.is_file()
        )
        if not image_files:
            self._set_status(f"工作目录中没有图片文件: {work_dir}", error=True)
            return

        self._ls_push_btn.setEnabled(False)
        self._ls_pb_progress.setVisible(True)
        self._ls_pb_progress.setValue(0)
        self._set_status(f"正在推送 {len(image_files)} 张图片到 Label Studio...")

        # Run SDK logic in a background thread to avoid blocking the UI
        self._current_worker = _LsPushWorker(
            api_token=api_token,
            server_port=port,
            image_files=[str(f) for f in image_files],
            class_names=self._class_names.text().strip(),
        )
        self._current_worker.progress.connect(self._ls_pb_progress.setValue)
        self._current_worker.status.connect(self._set_status)
        self._current_worker.error.connect(self._on_worker_error)
        self._current_worker.finished.connect(self._on_ls_push_done)
        self._current_worker.start()

    def _on_ls_push_done(self, count: int):
        self._ls_push_btn.setEnabled(True)
        self._ls_pb_progress.setVisible(False)
        QMessageBox.information(
            self, "推送完成",
            f"已向 Label Studio 推送 {count} 张图片。\n"
            f"请在 Label Studio 网页中打开「YOLO 标注项目」进行标注。\n\n"
            f"标注完成后: 项目 → Export → YOLO 格式 → 下载 zip\n"
            f"回到本工具点击「导入 LS 导出」"
        )
        self._set_status(f"已推送 {count} 张图片到 Label Studio")

    # ── Step 3 helpers ──
    def _browse_base_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择基础模型", "", "PyTorch 模型文件 (*.pt);;所有文件 (*)"
        )
        if path:
            self._base_model.setText(path)

    def _build_dataset(self):
        frames_dir = self._get_work_dir()
        if not frames_dir or not Path(frames_dir).exists():
            self._set_status("工作目录不存在，请先设置（抽帧输出或已有图片目录）", error=True)
            return

        raw = self._class_names.text().strip()
        if not raw:
            self._set_status("请先填写类别名称", error=True)
            return
        class_names = [n.strip() for n in raw.split(",") if n.strip()]
        if not class_names:
            self._set_status("请填写至少一个类别名称", error=True)
            return

        try:
            yaml_path = build_dataset_yaml(frames_dir, class_names)
            self._data_yaml_path = yaml_path
            self._train_btn.setEnabled(True)
            self._set_status(f"数据集构建完成 — {yaml_path}")
            QMessageBox.information(
                self, "数据集就绪",
                f"数据集已构建:\n{yaml_path}\n\n"
                f"类别({len(class_names)}): {', '.join(class_names)}\n"
                f"现在可以开始训练。"
            )
        except ValueError as e:
            self._set_status(str(e), error=True)
            QMessageBox.warning(self, "数据集构建失败", str(e))

    def _start_training(self):
        if not self._data_yaml_path:
            self._set_status("请先构建数据集", error=True)
            return

        base = self._base_model.text().strip() or "yolo26n.pt"
        self._train_btn.setEnabled(False)
        self._build_yaml_btn.setEnabled(False)
        self._train_progress.setVisible(True)
        self._train_progress.setValue(0)

        project = str(Path(self._get_work_dir()) / "runs")
        self._current_worker = TrainWorker(
            data_yaml=self._data_yaml_path,
            base_model=base,
            epochs=self._epochs.value(),
            batch=self._batch.value(),
            imgsz=int(self._train_imgsz.currentText()),
            device=self._train_device.currentText(),
            project_dir=project,
        )
        self._current_worker.status.connect(self._set_status)
        self._current_worker.error.connect(self._on_worker_error)
        self._current_worker.finished.connect(self._on_train_done)
        self._current_worker.start()

    def _on_train_done(self, best_path: str):
        self._train_btn.setEnabled(True)
        self._build_yaml_btn.setEnabled(True)
        self._train_progress.setVisible(False)
        if best_path:
            self._set_status(f"训练完成 — {best_path}")
            QMessageBox.information(self, "训练完成", f"模型已保存至:\n{best_path}")
        else:
            self._set_status("训练完成")

    # ── Docs ──
    def _show_docs(self):
        doc_path = Path(__file__).parent / "docs.md"
        if doc_path.exists():
            os.startfile(str(doc_path))
        else:
            QMessageBox.information(self, "文档", self._get_docs_text())

    def _get_docs_text(self) -> str:
        return """模型训练使用说明
═══════════════

工作流程:  Step 1 → Step 2 → Step 3

Step 1 - 视频抽帧
  添加视频文件，设置抽帧间隔。
  例如: 间隔=30帧 = 每30帧一张。

Step 2 - 数据标注 (两种工具可选)
  【Label Studio】(推荐-Web界面)
    1. 点击「启动 Label Studio」, 自动安装并启动本地服务
    2. 浏览器打开 http://localhost:8080
    3. 注册账号 → 创建项目 → 导入图片目录
    4. Settings → Labeling Interface → Code
       粘贴以下模板:
       ┌────────────────────────────────────┐
       │ <View>                             │
       │   <Image name="image"              │
       │          value="$image"/>          │
       │   <RectangleLabels name="label"    │
       │       toName="image">              │
       │     <Label value="person"/>        │
       │     <Label value="car"/>           │
       │   </RectangleLabels>               │
       │ </View>                            │
       └────────────────────────────────────┘
    5. 开始框选标注
    6. 项目 → Export → YOLO 格式 → 下载 zip
    7. 回到本工具「导入 LS 导出」选择 zip

  【LabelImg】(桌面应用)
    1. 点击「打开 LabelImg」自动安装启动
    2. 打开图片目录进行框选标注
    3. .txt 自动保存在同名图片旁

Step 3 - 模型训练
  点击「构建数据集」→ 扫描标注 → 生成 data.yaml
  选择基础模型 → 设置参数 → 开始训练。

YOLO 格式: class_id cx cy w h (归一化 0~1)
数据集: dataset/images/... dataset/labels/... data.yaml"""

    # ── Common ──
    def _browse_dir(self, target: QLineEdit):
        path = QFileDialog.getExistingDirectory(self, "选择目录")
        if path:
            target.setText(path)

    def _on_worker_error(self, msg: str):
        self._set_status(f"错误: {msg}", error=True)
        self._ext_btn.setEnabled(True)
        self._train_btn.setEnabled(True)
        self._build_yaml_btn.setEnabled(True)
        self._ls_push_btn.setEnabled(True)
        self._ls_start_server_btn.setEnabled(True)
        self._ls_pb_progress.setVisible(False)

    def _set_status(self, msg: str, error: bool = False):
        color = "#f38ba8" if error else "#6c7086"
        self._status_label.setStyleSheet(
            f"color: {color}; padding: 8px 32px;"
        )
        self._status_label.setText(msg)
