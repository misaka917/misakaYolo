import sys
from pathlib import Path

# Add parent project to path so we can use its dependencies
_parent = Path(__file__).resolve().parents[3]
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

from utils.pt_utils import inspect_model_file, ModelInfo


def load_model_info(model_path: str) -> ModelInfo:
    """加载并解析 YOLO 模型文件（.pt / .onnx）的模型信息。"""
    return inspect_model_file(model_path)
