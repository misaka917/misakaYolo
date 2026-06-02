"""辅助瞄准：左键点击时将鼠标移至目标检测框中心。"""

from __future__ import annotations

import random
from dataclasses import dataclass

try:
    import win32api
except ImportError:
    win32api = None  # type: ignore


AIM_BODY_CLASS = "diren"
AIM_HEAD_CLASS = "direntoubu"

# Windows VK — 鼠标侧键4（后退键）
VK_LBUTTON = 0x01
VK_RBUTTON = 0x02
VK_MBUTTON = 0x04
VK_XBUTTON1 = 0x05
VK_XBUTTON2 = 0x06
DEFAULT_TOGGLE_VK = VK_XBUTTON1

_VK_NAMES: dict[int, str] = {
    VK_LBUTTON: "鼠标左键",
    VK_RBUTTON: "鼠标右键",
    VK_MBUTTON: "鼠标中键",
    VK_XBUTTON1: "鼠标侧键4",
    VK_XBUTTON2: "鼠标侧键5",
}


def vk_to_name(vk: int) -> str:
    if vk in _VK_NAMES:
        return _VK_NAMES[vk]
    if 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x70 <= vk <= 0x7B:
        return f"F{vk - 0x6F}"
    if vk == 0x20:
        return "Space"
    if vk == 0x0D:
        return "Enter"
    if vk == 0x1B:
        return "Esc"
    if vk == 0x09:
        return "Tab"
    if vk == 0x10:
        return "Shift"
    if vk == 0x11:
        return "Ctrl"
    if vk == 0x12:
        return "Alt"
    return f"键码{vk}"


@dataclass
class AimAssistConfig:
    enabled: bool = False
    offset_x: int = 0
    offset_y: int = 0
    offset_range: int = 0  # 随机偏移范围 ±N 像素
    toggle_vk: int = DEFAULT_TOGGLE_VK


@dataclass
class DetectionBox:
    cls_id: int
    x1: float
    y1: float
    x2: float
    y2: float
    conf: float

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def cy(self) -> float:
        return (self.y1 + self.y2) / 2

    def contains_point(self, x: float, y: float) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2


class LeftClickDetector:
    """检测左键按下边沿（仅用户主动按下时触发一次）。"""

    def __init__(self):
        self._was_pressed = False

    def triggered(self) -> bool:
        if win32api is None:
            return False
        pressed = bool(win32api.GetAsyncKeyState(VK_LBUTTON) & 0x8000)
        edge = pressed and not self._was_pressed
        self._was_pressed = pressed
        return edge


class HotkeyDetector:
    """检测自定义热键按下边沿。"""

    def __init__(self, vk: int = DEFAULT_TOGGLE_VK):
        self.vk = vk
        self._was_pressed = False

    def set_vk(self, vk: int):
        self.vk = vk
        self._was_pressed = False

    def triggered(self) -> bool:
        if win32api is None or self.vk <= 0:
            return False
        pressed = bool(win32api.GetAsyncKeyState(self.vk) & 0x8000)
        edge = pressed and not self._was_pressed
        self._was_pressed = pressed
        return edge


def parse_boxes(result, class_names: dict[int, str]) -> list[DetectionBox]:
    """从 YOLO 推理结果解析检测框。"""
    if result.boxes is None or len(result.boxes) == 0:
        return []

    xyxy = result.boxes.xyxy.cpu().numpy()
    cls = result.boxes.cls.cpu().numpy().astype(int)
    conf = result.boxes.conf.cpu().numpy()

    return [
        DetectionBox(int(c), float(x1), float(y1), float(x2), float(y2), float(cf))
        for (x1, y1, x2, y2), c, cf in zip(xyxy, cls, conf)
    ]


def _class_id(class_names: dict[int, str], name: str) -> int | None:
    target = name.lower()
    for cls_id, cls_name in class_names.items():
        if cls_name.lower() == target:
            return cls_id
    return None


def pick_aim_point(
    boxes: list[DetectionBox],
    class_names: dict[int, str],
    frame_w: int,
    frame_h: int,
) -> tuple[float, float] | None:
    """
    选取瞄准点：优先 diren 框内的 direntoubu 中心；
    若无配对则使用离画面中心最近的 direntoubu。
    """
    head_id = _class_id(class_names, AIM_HEAD_CLASS)
    body_id = _class_id(class_names, AIM_BODY_CLASS)

    if head_id is None:
        return None

    heads = [b for b in boxes if b.cls_id == head_id]
    if not heads:
        return None

    bodies = [b for b in boxes if body_id is not None and b.cls_id == body_id]

    paired: list[DetectionBox] = []
    if bodies:
        for body in bodies:
            for head in heads:
                if body.contains_point(head.cx, head.cy):
                    paired.append(head)

    candidates = paired if paired else heads

    center_x, center_y = frame_w / 2, frame_h / 2
    best = min(
        candidates,
        key=lambda b: (b.cx - center_x) ** 2 + (b.cy - center_y) ** 2,
    )
    return best.cx, best.cy


def apply_offset(x: float, y: float, config: AimAssistConfig) -> tuple[int, int]:
    """应用固定偏移与随机范围偏移。"""
    ox = config.offset_x
    oy = config.offset_y
    r = max(0, config.offset_range)
    if r > 0:
        ox += random.randint(-r, r)
        oy += random.randint(-r, r)
    return int(round(x + ox)), int(round(y + oy))


def move_cursor(screen_x: int, screen_y: int) -> bool:
    if win32api is None:
        return False
    win32api.SetCursorPos((screen_x, screen_y))
    return True


def try_aim_assist(
    result,
    class_names: dict[int, str],
    region: tuple[int, int, int, int],
    config: AimAssistConfig,
    click_detector: LeftClickDetector,
) -> bool:
    """左键按下时尝试移动鼠标到瞄准点。返回是否已移动。"""
    if not config.enabled or win32api is None:
        return False
    if not click_detector.triggered():
        return False

    left, top, _, _ = region
    boxes = parse_boxes(result, class_names)
    if not boxes:
        return False

    frame_w = int(result.orig_shape[1])
    frame_h = int(result.orig_shape[0])
    point = pick_aim_point(boxes, class_names, frame_w, frame_h)
    if point is None:
        return False

    local_x, local_y = point
    screen_x, screen_y = apply_offset(local_x, local_y, config)
    return move_cursor(left + screen_x, top + screen_y)
