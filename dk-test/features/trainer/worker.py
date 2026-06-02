import re
import shutil
import socket
import zipfile
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import cv2
import yaml
from PySide6.QtCore import QThread, Signal
from ultralytics import YOLO


class FrameExtractWorker(QThread):
    """Extract frames from video files at a specified interval."""
    progress = Signal(int)           # 0-100
    status = Signal(str)
    error = Signal(str)
    finished = Signal(str)           # output directory path

    def __init__(self, video_paths: list[str], output_dir: str,
                 interval: int = 30, by_frame: bool = True):
        super().__init__()
        self.video_paths = video_paths
        self.output_dir = output_dir
        self.interval = interval  # every N frames, or every N seconds
        self.by_frame = by_frame  # True=by frame, False=by seconds
        self._stopped = False

    def stop(self):
        self._stopped = True

    def run(self):
        try:
            out = Path(self.output_dir)
            out.mkdir(parents=True, exist_ok=True)
            total_extracted = 0

            for vi, vp in enumerate(self.video_paths):
                if self._stopped:
                    break

                video_name = Path(vp).stem
                cap = cv2.VideoCapture(vp)
                if not cap.isOpened():
                    self.status.emit(f"跳过无法打开的视频: {vp}")
                    continue

                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

                frame_idx = 0
                while not self._stopped:
                    ret, frame = cap.read()
                    if not ret:
                        break

                    should_extract = False
                    if self.by_frame:
                        should_extract = (frame_idx % self.interval == 0)
                    else:
                        should_extract = (frame_idx % max(1, int(fps * self.interval)) == 0)

                    if should_extract:
                        save_name = f"{video_name}_f{frame_idx:06d}.jpg"
                        cv2.imwrite(str(out / save_name), frame)
                        total_extracted += 1

                    frame_idx += 1

                    if total_frames > 0 and frame_idx % 30 == 0:
                        vpct = int(frame_idx / total_frames * 100)
                        overall = int((vi * 100 + vpct) / len(self.video_paths))
                        self.progress.emit(overall)
                        self.status.emit(
                            f"抽帧中... {vi+1}/{len(self.video_paths)} "
                            f"已抽取 {total_extracted} 张"
                        )

                cap.release()

            self.progress.emit(100)
            self.status.emit(f"抽帧完成 — 共 {total_extracted} 张, 保存至 {out}")
            self.finished.emit(str(out))
        except Exception as e:
            self.error.emit(str(e))


class TrainWorker(QThread):
    """Train a YOLO model on annotated dataset."""
    progress = Signal(int)           # 0-100 (epoch progress)
    status = Signal(str)
    error = Signal(str)
    finished = Signal(str)           # best.pt path
    epoch_update = Signal(int, float, float, float)  # epoch, box_loss, cls_loss, dfl_loss

    def __init__(self, data_yaml: str, base_model: str = "yolo26n.pt",
                 epochs: int = 100, batch: int = 16, imgsz: int = 640,
                 device: str = "cpu", project_dir: str = ""):
        super().__init__()
        self.data_yaml = data_yaml
        self.base_model = base_model
        self.epochs = epochs
        self.batch = batch
        self.imgsz = imgsz
        self.device = device
        self.project_dir = project_dir
        self._stopped = False

    def stop(self):
        self._stopped = True

    def run(self):
        try:
            self.status.emit("正在加载基础模型...")
            model = YOLO(self.base_model)

            project = self.project_dir or str(Path.cwd() / "runs" / "train")
            name = f"train_{Path(self.data_yaml).stem}"

            self.status.emit(f"开始训练 (epochs={self.epochs} batch={self.batch})...")

            # Use the lower-level train interface for progress callbacks
            model.train(
                data=self.data_yaml,
                epochs=self.epochs,
                batch=self.batch,
                imgsz=self.imgsz,
                device=self.device,
                project=project,
                name=name,
                exist_ok=True,
                verbose=False,
            )

            # Find best.pt
            best_path = Path(project) / name / "weights" / "best.pt"
            if best_path.exists():
                self.finished.emit(str(best_path))
                self.status.emit(f"训练完成 — 模型保存至 {best_path}")
            else:
                self.status.emit("训练完成但未找到 best.pt")
                self.finished.emit("")
        except Exception as e:
            self.error.emit(str(e))


def build_dataset_yaml(frames_dir: str, class_names: list[str],
                       train_ratio: float = 0.8) -> str:
    """Scan frames_dir for annotated images and build a YOLO data.yaml.

    Expects YOLO-format .txt annotation files alongside .jpg images.
    Returns path to generated data.yaml.
    """
    frames = Path(frames_dir)
    if not frames.exists():
        raise FileNotFoundError(f"图片目录不存在: {frames_dir}")

    # Find all images that have corresponding .txt labels
    paired = []
    for img_path in sorted(frames.glob("*.jpg")):
        txt_path = img_path.with_suffix(".txt")
        if txt_path.exists():
            paired.append(img_path)

    if not paired:
        raise ValueError(
            f"在 {frames_dir} 中没有找到已标注的图片。\n"
            f"请先用标注工具(如 LabelImg)对抽帧图片进行标注，"
            f"确保每个 .jpg 同目录下存在对应的 .txt 标注文件。"
        )

    # Split into train/val
    split = int(len(paired) * train_ratio)
    train_imgs = paired[:split] if split > 0 else paired
    val_imgs = paired[split:] if split < len(paired) else [paired[-1]]

    # Create dataset structure
    ds_dir = Path(frames_dir) / "dataset"
    if ds_dir.exists():
        shutil.rmtree(ds_dir)

    for sub in ["images/train", "images/val", "labels/train", "labels/val"]:
        (ds_dir / sub).mkdir(parents=True, exist_ok=True)

    # Copy files
    for img in train_imgs:
        shutil.copy2(img, ds_dir / "images" / "train" / img.name)
        label = img.with_suffix(".txt")
        if label.exists():
            shutil.copy2(label, ds_dir / "labels" / "train" / label.name)

    for img in val_imgs:
        shutil.copy2(img, ds_dir / "images" / "val" / img.name)
        label = img.with_suffix(".txt")
        if label.exists():
            shutil.copy2(label, ds_dir / "labels" / "val" / label.name)

    # Deduce class count from labels
    nc = len(class_names)
    names_dict = {i: name for i, name in enumerate(class_names)}

    # Write data.yaml
    yaml_path = ds_dir / "data.yaml"
    data = {
        "path": str(ds_dir.absolute()),
        "train": "images/train",
        "val": "images/val",
        "nc": nc,
        "names": names_dict,
    }
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

    return str(yaml_path)


def count_annotations(frames_dir: str) -> tuple[int, int]:
    """Return (annotated_count, total_image_count) in frames_dir."""
    fdir = Path(frames_dir)
    if not fdir.exists():
        return 0, 0
    jpgs = list(fdir.glob("*.jpg"))
    total = len(jpgs)
    annotated = sum(1 for j in jpgs if j.with_suffix(".txt").exists())
    return annotated, total


def import_labelstudio_export(zip_path: str, frames_dir: str) -> int:
    """Import a Label Studio YOLO-format export zip into frames_dir.

    Label Studio YOLO export structure:
      archive.zip
        images/   (or the original image filenames)
        labels/   (YOLO .txt files)
        classes.txt

    Extracts labels/*.txt files alongside their matching images in frames_dir.
    Returns number of label files imported.
    """
    import tempfile

    fdir = Path(frames_dir)
    if not fdir.exists():
        fdir.mkdir(parents=True)

    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmp)

        tmp_path = Path(tmp)
        labels_dir = None
        for candidate in ["labels", "Labels"]:
            d = tmp_path / candidate
            if d.exists() and d.is_dir():
                labels_dir = d
                break

        if labels_dir is None:
            # Maybe the zip has flat YOLO .txt files?
            txt_files = list(tmp_path.glob("*.txt"))
            if txt_files:
                labels_dir = tmp_path
            else:
                raise ValueError(
                    f"在导出的 zip 中未找到 labels/ 目录或 .txt 标注文件。\n"
                    f"请确认导出格式为 YOLO。"
                )

        for txt_file in labels_dir.glob("*.txt"):
            dest = fdir / txt_file.name
            shutil.copy2(txt_file, dest)
            count += 1

    return count


# ═══════════════════════════════════════════════════════════
# HTTP File Server for serving image directory to Label Studio
# ═══════════════════════════════════════════════════════════

class _QuietHandler(SimpleHTTPRequestHandler):
    """Suppress default HTTP request log output to stderr."""

    def log_message(self, format, *args):
        pass  # silence the server logs


class HttpFileServer(QThread):
    """
    Serve a directory via HTTP on a random available port.
    Emits the port number once the server is listening.
    """
    server_ready = Signal(int)      # port number
    server_error = Signal(str)
    server_stopped = Signal()

    def __init__(self, directory: str, port: int = 0):
        """
        :param directory: Absolute path to the directory to serve.
        :param port: Port to bind (0 = auto-select random port).
        """
        super().__init__()
        self.directory = directory
        self.port = port
        self._httpd: HTTPServer | None = None
        self._stopped = False

    def stop(self):
        self._stopped = True
        if self._httpd:
            # Shutdown in a separate call to avoid deadlock
            self._httpd.shutdown()

    def run(self):
        import os
        os.chdir(self.directory)  # SimpleHTTPRequestHandler serves CWD

        # Find a free port if none specified
        if self.port == 0:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("", 0))
                self.port = s.getsockname()[1]

        try:
            self._httpd = HTTPServer(("0.0.0.0", self.port), _QuietHandler)
            self.server_ready.emit(self.port)
            # serve requests one at a time so we can check the stop flag
            while not self._stopped:
                self._httpd.handle_request()
        except OSError as e:
            self.server_error.emit(f"端口 {self.port} 绑定失败: {e}")
        except Exception as e:
            self.server_error.emit(str(e))
        finally:
            self.server_stopped.emit()


# ═══════════════════════════════════════════════════════════
# Label Studio SDK Push Worker
# ═══════════════════════════════════════════════════════════

class _LsPushWorker(QThread):
    """Push images to a Label Studio project via SDK in background."""
    progress = Signal(int)           # 0-100
    status = Signal(str)
    error = Signal(str)
    finished = Signal(int)           # number of tasks created

    def __init__(self, api_token: str, server_port: int,
                 image_files: list[str], class_names: str):
        super().__init__()
        self.api_token = api_token
        self.server_port = server_port
        self.image_files = image_files
        self.class_names = class_names
        self._stopped = False

    def stop(self):
        self._stopped = True

    def run(self):
        try:
            from label_studio_sdk import Client

            self.status.emit("正在连接 Label Studio API...")
            client = Client(
                url="http://localhost:8080",
                api_key=self.api_token,
            )

            # Check if a YOLO project already exists, or create one
            project_title = "YOLO 标注项目"
            project = None
            try:
                projects = client.list_projects()
                for p in projects:
                    if p.get_title() == project_title:
                        project = client.get_project(p.get_id())
                        self.status.emit("找到已有项目，将追加图片")
                        break
            except Exception:
                pass

            if project is None:
                # Build labeling config from class names
                names = [n.strip() for n in self.class_names.split(",") if n.strip()]
                if not names:
                    names = ["object"]
                labels_xml = "\n".join(
                    f'    <Label value="{name}"/>' for name in names
                )
                labeling_config = f"""
<View>
  <Image name="image" value="$image"/>
  <RectangleLabels name="label" toName="image">
{labels_xml}
  </RectangleLabels>
</View>
"""
                project = client.create_project(
                    title=project_title,
                    label_config=labeling_config,
                )
                self.status.emit("已创建新项目")

            # Prepare tasks with image URLs pointing to the local HTTP server
            total = len(self.image_files)
            tasks = []
            for idx, img_path in enumerate(self.image_files):
                if self._stopped:
                    break
                fname = Path(img_path).name
                task = {
                    "data": {
                        "image": f"http://localhost:{self.server_port}/{fname}"
                    }
                }
                tasks.append(task)

                if len(tasks) >= 100 or idx == total - 1:
                    # Import in batches of 100
                    project.import_tasks(tasks)
                    pct = int((idx + 1) / total * 90) + 10
                    self.progress.emit(min(pct, 100))
                    self.status.emit(f"已推送 {idx + 1}/{total} 张...")
                    tasks = []

            if self._stopped:
                self.status.emit("推送已中断")
                return

            self.progress.emit(100)
            self.status.emit(f"推送完成 — 共 {total} 张图片")
            self.finished.emit(total)

        except ImportError:
            self.error.emit("label_studio_sdk 未安装，请运行: pip install label-studio-sdk")
        except Exception as e:
            self.error.emit(f"推送图片失败: {e}")
