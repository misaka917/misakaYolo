import torch
from ultralytics import YOLO
from pathlib import Path
from dataclasses import dataclass, field

# Supported model file extensions
SUPPORTED_MODEL_EXTENSIONS = {".pt", ".onnx"}


@dataclass
class ModelInfo:
    path: str
    task: str = ""
    num_classes: int = 0
    class_names: dict = field(default_factory=dict)
    model_name: str = ""
    architecture: str = ""
    model_format: str = ""  # "pt" or "onnx"


def inspect_model_file(model_path: str) -> ModelInfo:
    """Read a YOLO model file (.pt or .onnx) and extract model metadata."""
    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(f"模型文件不存在: {model_path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_MODEL_EXTENSIONS:
        raise ValueError(
            f"不支持的模型格式: {suffix}\n"
            f"支持的格式: {', '.join(SUPPORTED_MODEL_EXTENSIONS)}"
        )

    info = ModelInfo(path=str(path.absolute()), model_format=suffix.lstrip("."))

    # Load with ultralytics to get task and names (works for both .pt and .onnx)
    model = YOLO(str(path))
    info.task = getattr(model, "task", "unknown")
    info.class_names = dict(model.names) if model.names else {}

    if suffix == ".onnx":
        # ONNX: extract what we can — no PyTorch checkpoint available
        info.model_name = path.stem
        info.architecture = f"ONNX ({info.task})"
        # Try to read ONNX metadata for additional info
        try:
            import onnx
            onnx_model = onnx.load(str(path))
            if onnx_model.producer_name:
                info.architecture = f"ONNX ({onnx_model.producer_name})"
            # Try to read custom metadata from ultralytics export
            for prop in onnx_model.metadata_props:
                if prop.key == "model_name":
                    info.model_name = prop.value
                elif prop.key == "architecture":
                    info.architecture = prop.value
        except ImportError:
            pass  # onnx package not available, use defaults
        except Exception:
            pass  # Not a valid ONNX file or metadata read error
    else:
        # PyTorch: load checkpoint to get architecture info
        info = _extract_pt_metadata(path, info)

    info.num_classes = len(info.class_names)
    return info


def _extract_pt_metadata(path: Path, info: ModelInfo) -> ModelInfo:
    """Extract architecture metadata from a PyTorch checkpoint."""
    try:
        checkpoint = torch.load(str(path), map_location="cpu", weights_only=False)
    except Exception:
        # Corrupt or non-standard checkpoint — use filename
        info.model_name = path.stem
        return info

    if "model" in checkpoint:
        ckpt_model = checkpoint["model"]
        if hasattr(ckpt_model, "yaml"):
            info.architecture = str(ckpt_model.yaml.get("yaml_file", ""))
        elif isinstance(ckpt_model, dict) and "yaml" in ckpt_model:
            yaml_data = ckpt_model["yaml"]
            if isinstance(yaml_data, dict):
                info.architecture = yaml_data.get("yaml_file", "")
        elif hasattr(ckpt_model, "name"):
            info.architecture = str(ckpt_model.name)

    if "model_name" in checkpoint:
        info.model_name = str(checkpoint["model_name"])
    elif "train_args" in checkpoint:
        info.model_name = str(checkpoint.get("train_args", {}).get("model", ""))

    if not info.model_name:
        info.model_name = path.stem

    return info


# Backward compatibility alias
inspect_pt_file = inspect_model_file
