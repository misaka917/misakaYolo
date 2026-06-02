import sys
from pathlib import Path

# Ensure the dk-test package root is importable
_dk_root = Path(__file__).resolve().parent
if str(_dk_root) not in sys.path:
    sys.path.insert(0, str(_dk_root))

# Ensure the parent yolov26 project is importable (for shared deps)
_parent = _dk_root.parent
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
from features.model_inspector import ModelInspectorWidget
from features.detector import DetectorWidget
from features.trainer import TrainerWidget


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("YOLO Tools")

    window = MainWindow()
    window.register_feature("model_inspector", "模型检测器", ModelInspectorWidget())
    window.register_feature("detector", "目标检测", DetectorWidget())
    window.register_feature("trainer", "模型训练", TrainerWidget())
    window.switch_to_feature("model_inspector")
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
