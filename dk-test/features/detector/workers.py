import time
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal, QMutex, QWaitCondition
from PySide6.QtGui import QImage
from ultralytics import YOLO

from features.detector.aim_assist import (
    AimAssistConfig, HotkeyDetector, LeftClickDetector, try_aim_assist,
)


class ImageDetectWorker(QThread):
    """Detect objects in a single image."""
    progress = Signal(int)         # 0-100
    preview = Signal(np.ndarray)   # annotated BGR frame
    finished = Signal(str)         # saved file path (empty if auto_save=False)
    error = Signal(str)
    status = Signal(str)

    def __init__(self, model_path: str, image_path: str, output_dir: str,
                 conf: float = 0.25, device: str = "cpu",
                 classes: list[int] | None = None, auto_save: bool = True,
                 imgsz: int = 640, half: bool = False):
        super().__init__()
        self.model_path = model_path
        self.image_path = image_path
        self.output_dir = output_dir
        self.conf = conf
        self.device = device
        self.classes = classes
        self.auto_save = auto_save
        self.imgsz = imgsz
        self.half = half

    def run(self):
        try:
            self.status.emit("正在加载模型...")
            self.progress.emit(5)
            model = YOLO(self.model_path)

            self.status.emit("正在读取图片...")
            self.progress.emit(15)
            img = cv2.imread(self.image_path)
            if img is None:
                self.error.emit("无法读取图片文件")
                return

            self.status.emit("正在推理...")
            self.progress.emit(40)
            results = model(img, conf=self.conf, device=self.device, verbose=False,
                            classes=self.classes, imgsz=self.imgsz, half=self.half)
            annotated = results[0].plot()

            self.progress.emit(75)
            self.preview.emit(annotated)

            save_path = ""
            if self.auto_save:
                self.status.emit("正在保存...")
                out_path = Path(self.output_dir) / "image"
                out_path.mkdir(parents=True, exist_ok=True)
                save_path = str(out_path / f"detect_{Path(self.image_path).stem}.jpg")
                cv2.imwrite(save_path, annotated)

            self.progress.emit(100)
            self.finished.emit(save_path)
            self.status.emit(f"完成 - 已保存至 {save_path}" if save_path else "完成")
        except Exception as e:
            self.error.emit(str(e))


class VideoDetectWorker(QThread):
    """Detect objects in a video file, frame by frame."""
    progress = Signal(int)         # 0-100
    preview = Signal(np.ndarray)   # annotated BGR frame
    finished = Signal(str)         # saved file path (empty if auto_save=False)
    error = Signal(str)
    status = Signal(str)

    def __init__(self, model_path: str, video_path: str, output_dir: str,
                 conf: float = 0.25, device: str = "cpu",
                 classes: list[int] | None = None, auto_save: bool = True,
                 imgsz: int = 640, half: bool = False):
        super().__init__()
        self.model_path = model_path
        self.video_path = video_path
        self.output_dir = output_dir
        self.conf = conf
        self.device = device
        self.classes = classes
        self.auto_save = auto_save
        self.imgsz = imgsz
        self.half = half
        self._paused = False
        self._stopped = False
        self._mutex = QMutex()
        self._cond = QWaitCondition()

    def stop(self):
        self._stopped = True
        self._resume()

    def pause(self):
        self._paused = True

    def resume(self):
        self._resume()

    def _resume(self):
        self._mutex.lock()
        self._paused = False
        self._cond.wakeAll()
        self._mutex.unlock()

    def run(self):
        try:
            self.status.emit("正在加载模型...")
            self.progress.emit(2)
            model = YOLO(self.model_path)

            self.status.emit("正在打开视频...")
            cap = cv2.VideoCapture(self.video_path)
            if not cap.isOpened():
                self.error.emit("无法打开视频文件")
                return

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps_in = cap.get(cv2.CAP_PROP_FPS) or 30.0
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            writer = None
            save_path = ""
            if self.auto_save:
                out_path = Path(self.output_dir) / "video"
                out_path.mkdir(parents=True, exist_ok=True)
                save_path = str(out_path / f"detect_{Path(self.video_path).stem}.mp4")
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                writer = cv2.VideoWriter(save_path, fourcc, fps_in, (width, height))

            frame_idx = 0
            while not self._stopped:
                self._mutex.lock()
                while self._paused and not self._stopped:
                    self._cond.wait(self._mutex)
                self._mutex.unlock()

                if self._stopped:
                    break

                ret, frame = cap.read()
                if not ret:
                    break

                results = model(frame, conf=self.conf, device=self.device, verbose=False,
                                classes=self.classes, imgsz=self.imgsz, half=self.half)
                annotated = results[0].plot()
                if writer is not None:
                    writer.write(annotated)

                frame_idx += 1
                if total_frames > 0:
                    pct = int(frame_idx / total_frames * 90) + 8
                    self.progress.emit(min(pct, 98))
                    self.status.emit(f"处理中... {frame_idx}/{total_frames}")

                if frame_idx % 3 == 0:
                    self.preview.emit(annotated)

            cap.release()
            if writer is not None:
                writer.release()

            if self._stopped:
                self.status.emit("已停止")
                return

            self.progress.emit(100)
            self.finished.emit(save_path)
            self.status.emit(f"完成 - 已保存至 {save_path}" if save_path else "完成")
        except Exception as e:
            self.error.emit(str(e))


class RegionDetectWorker(QThread):
    """Continuously capture a screen region and run detection."""
    preview = Signal(QImage)       # annotated frame as QImage (safe cross-thread)
    fps_update = Signal(float)     # current FPS
    finished = Signal()            # emitted when stopped
    aim_assist_toggled = Signal(bool)
    error = Signal(str)
    status = Signal(str)

    def __init__(self, model_path: str, region: tuple[int, int, int, int],
                 output_dir: str, conf: float = 0.25, device: str = "cpu",
                 classes: list[int] | None = None, auto_save: bool = True,
                 imgsz: int = 640, half: bool = False, detect_interval: int = 1,
                 class_names: dict[int, str] | None = None,
                 aim_config: AimAssistConfig | None = None):
        super().__init__()
        self.model_path = model_path
        self.region = region  # (left, top, width, height) — absolute screen coords
        self.output_dir = output_dir
        self.conf = conf
        self.device = device
        self.classes = classes
        self.auto_save = auto_save
        self.imgsz = imgsz
        self.half = half
        self.detect_interval = detect_interval
        self.class_names = class_names or {}
        self.aim_config = aim_config if aim_config is not None else AimAssistConfig()
        self._click_detector = LeftClickDetector()
        self._toggle_detector = HotkeyDetector(self.aim_config.toggle_vk)
        self._last_result = None
        self._stopped = False
        self._paused = False
        self._mutex = QMutex()
        self._cond = QWaitCondition()

    def stop(self):
        self._stopped = True
        self._resume()

    def pause(self):
        self._paused = True

    def resume(self):
        self._resume()

    def _resume(self):
        self._mutex.lock()
        self._paused = False
        self._cond.wakeAll()
        self._mutex.unlock()

    def _ndarray_to_qimage(self, bgr: np.ndarray) -> QImage:
        """Convert BGR numpy array to QImage using bytes copy (safe cross-thread)."""
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        # Use tobytes() so QImage owns its own copy of the data
        return QImage(rgb.tobytes(), w, h, w * ch, QImage.Format.Format_RGB888)

    def run(self):
        try:
            import mss
        except ImportError:
            self.error.emit("请安装 mss 库: pip install mss")
            return

        try:
            self.status.emit("正在加载模型...")
            model = YOLO(self.model_path)
            self.status.emit(f"[LOG] 模型加载完成, device={self.device}")

            left, top, w, h = self.region
            monitor = {"left": left, "top": top, "width": w, "height": h}
            self.status.emit(f"[LOG] monitor dict: {monitor}")

            out_path = None
            if self.auto_save:
                out_path = Path(self.output_dir) / "region"
                out_path.mkdir(parents=True, exist_ok=True)

            frame_count = 0
            fps_start = time.time()
            save_interval = 30
            debug_saved = False
            interval = max(1, self.detect_interval)
            last_annotated = None  # cache last detection result for skip frames

            with mss.mss() as sct:
                while not self._stopped:
                    self._mutex.lock()
                    while self._paused and not self._stopped:
                        self._cond.wait(self._mutex)
                    self._mutex.unlock()

                    if self._stopped:
                        break

                    loop_start = time.time()

                    # Capture region
                    screenshot = sct.grab(monitor)
                    frame = np.array(screenshot)[:, :, :3].copy()  # BGRA -> BGR

                    if not debug_saved:
                        debug_saved = True
                        self.status.emit(
                            f"[LOG] frame shape={frame.shape} dtype={frame.dtype} "
                            f"min={frame.min()} max={frame.max()}"
                        )

                    # Run inference only every `interval` frames
                    if frame_count % interval == 0:
                        results = model(frame, conf=self.conf, device=self.device,
                                        verbose=False, classes=self.classes,
                                        imgsz=self.imgsz, half=self.half)
                        self._last_result = results[0]
                        last_annotated = results[0].plot()
                        qimg = self._ndarray_to_qimage(last_annotated)
                    else:
                        # Skip frame: show raw capture (or last detection overlay)
                        if last_annotated is not None:
                            qimg = self._ndarray_to_qimage(last_annotated)
                        else:
                            qimg = self._ndarray_to_qimage(frame)

                    if self._toggle_detector.triggered():
                        self.aim_config.enabled = not self.aim_config.enabled
                        self.aim_assist_toggled.emit(self.aim_config.enabled)

                    if self.aim_config.enabled and self._last_result is not None:
                        try_aim_assist(
                            self._last_result,
                            self.class_names,
                            self.region,
                            self.aim_config,
                            self._click_detector,
                        )

                    if frame_count == 0:
                        self.status.emit(
                            f"[LOG] QImage size={qimg.width()}x{qimg.height()} "
                            f"isNull={qimg.isNull()} interval={interval}"
                        )
                    self.preview.emit(qimg)

                    frame_count += 1

                    # Save periodically if auto_save is enabled
                    if self.auto_save and out_path is not None and frame_count % save_interval == 0:
                        to_save = last_annotated if last_annotated is not None else frame
                        save_path = out_path / f"region_{int(time.time())}.jpg"
                        cv2.imwrite(str(save_path), to_save)

                    # FPS calculation
                    elapsed = time.time() - fps_start
                    if elapsed >= 1.0:
                        fps = frame_count / elapsed
                        self.fps_update.emit(fps)
                        frame_count = 0
                        fps_start = time.time()

                    loop_time = time.time() - loop_start
                    if loop_time < 0.005:
                        self.msleep(5)

            self.status.emit("区域检测已停止")
            self.finished.emit()
        except Exception as e:
            import traceback
            self.error.emit(f"{e}\n{traceback.format_exc()}")
