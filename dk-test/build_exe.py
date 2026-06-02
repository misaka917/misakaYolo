"""
打包脚本 — 将 YOLO Tools 打包为独立可执行文件（可在任何电脑运行）。

用法:
    cd dk-test
    python build_exe.py          # 默认: --onedir (目录模式，推荐)
    python build_exe.py --onefile # 单文件模式 (启动较慢，文件较大)

输出:
    dist/YOLO_Tools/YOLO_Tools.exe   (onedir 模式)
    dist/YOLO_Tools.exe              (onefile 模式)
"""

import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent  # dk-test/
DIST_DIR = PROJECT_ROOT / "dist"
WORK_DIR = PROJECT_ROOT / "build"
NAME = "YOLO_Tools"
ENTRY = PROJECT_ROOT / "main.py"
ICON = None  # 如需图标: PROJECT_ROOT / "icon.ico"

# ── 命令行参数 ──
ONEFILE = "--onefile" in sys.argv

# ── 清理旧的构建产物 ──
print("[1/4] 清理旧的构建产物...")
for d in [DIST_DIR, WORK_DIR]:
    if d.exists():
        shutil.rmtree(d)
        print(f"  已删除: {d}")
for spec in PROJECT_ROOT.glob("*.spec"):
    spec.unlink()
    print(f"  已删除: {spec}")

print(f"\n[2/4] 开始打包 (模式: {'单文件' if ONEFILE else '目录'}, 可能需要 5-15 分钟)...")

# ── 构建 PyInstaller 命令 ──
cmd = [
    sys.executable, "-m", "PyInstaller",
    "--windowed",                    # 不弹控制台窗口 (GUI 应用)
    f"--name={NAME}",
    f"--distpath={DIST_DIR}",
    f"--workpath={WORK_DIR}",
    f"--specpath={PROJECT_ROOT}",
    # 入口
    str(ENTRY),
    # 确保找到所有模块
    f"--paths={PROJECT_ROOT}",
    f"--paths={PROJECT_ROOT.parent}",  # 父目录 (yolov26/)
    # ── 隐藏导入 (PyInstaller 可能漏掉的) ──
    # ultralytics
    "--hidden-import=ultralytics",
    "--hidden-import=ultralytics.nn",
    "--hidden-import=ultralytics.nn.modules",
    "--hidden-import=ultralytics.nn.tasks",
    "--hidden-import=ultralytics.utils",
    "--hidden-import=ultralytics.utils.metrics",
    "--hidden-import=ultralytics.utils.loss",
    "--hidden-import=ultralytics.utils.tal",
    "--hidden-import=ultralytics.utils.plotting",
    "--hidden-import=ultralytics.engine",
    "--hidden-import=ultralytics.engine.results",
    "--hidden-import=ultralytics.data",
    "--hidden-import=ultralytics.data.build",
    "--hidden-import=ultralytics.data.dataset",
    "--hidden-import=ultralytics.data.loaders",
    "--hidden-import=ultralytics.data.augment",
    # torch / CUDA
    "--hidden-import=torch",
    "--hidden-import=torchvision",
    "--hidden-import=torchvision.ops",
    "--hidden-import=torchvision.transforms",
    "--hidden-import=torch.backends.cudnn",
    # OpenCV
    "--hidden-import=cv2",
    "--hidden-import=cv2.dnn",
    # numpy
    "--hidden-import=numpy",
    "--hidden-import=numpy.core",
    # mss (screen capture)
    "--hidden-import=mss",
    "--hidden-import=mss.windows",
    # Pillow
    "--hidden-import=PIL",
    "--hidden-import=PIL.Image",
    "--hidden-import=PIL.ImageDraw",
    # PySide6
    "--hidden-import=PySide6",
    "--hidden-import=PySide6.QtCore",
    "--hidden-import=PySide6.QtGui",
    "--hidden-import=PySide6.QtWidgets",
    "--hidden-import=PySide6.QtNetwork",
    "--hidden-import=shiboken6",
    # yaml
    "--hidden-import=yaml",
    # Windows
    "--hidden-import=pywintypes",
    "--hidden-import=win32gui",
    "--hidden-import=win32con",
    # psutil
    "--hidden-import=psutil",
    # Trainer / label-studio SDK (conditionally imported)
    "--hidden-import=label_studio_sdk",
    "--hidden-import=label_studio_sdk.client",
    # ONNX (conditionally imported in pt_utils)
    "--hidden-import=onnx",
    # Standard lib modules that PyInstaller sometimes misses
    "--hidden-import=http.server",
    "--hidden-import=socketserver",
    "--hidden-import=urllib.request",
    "--hidden-import=urllib.error",
    "--hidden-import=tempfile",
    "--hidden-import=zipfile",
    "--hidden-import=json",
    "--hidden-import=csv",
    "--hidden-import=logging",
    # ── 收集包数据 ──
    "--collect-all=ultralytics",
    "--collect-submodules=ultralytics",
    # 收集 torch 二进制文件 (CUDA DLLs 等)
    "--collect-binaries=torch",
    "--collect-binaries=torchvision",
    # 包含项目数据文件
    f"--add-data={PROJECT_ROOT / 'features' / 'trainer' / 'docs.md'}{';'}features{chr(92)}trainer",
    # ── 优化选项 ──
    "--noconfirm",
    "--clean",
]

if ONEFILE:
    cmd.insert(2, "--onefile")
    print("  使用 --onefile (单文件模式)")

# 可选: 图标
if ICON and ICON.exists():
    cmd.insert(2, f"--icon={ICON}")

# 可选: UPX 压缩 (如果安装了 upx)
# cmd.append("--upx-dir=C:/upx")

print(f"  PyInstaller 命令已构建 ({len(cmd)} 个参数)")
print(f"  这可能需要 5-15 分钟，请耐心等待...")
print()

result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))

if result.returncode != 0:
    print("\n[ERROR] 打包失败!")
    print("  请检查上方错误信息。常见问题:")
    print("  1. 磁盘空间不足 (需要 10GB+ 临时空间)")
    print("  2. 内存不足")
    print("  3. 某些包未安装 (运行 pip list 检查)")
    sys.exit(1)

# ── 验证输出 ──
print()
if ONEFILE:
    exe_path = DIST_DIR / f"{NAME}.exe"
else:
    exe_path = DIST_DIR / NAME / f"{NAME}.exe"

if exe_path.exists():
    # 计算总大小
    if ONEFILE:
        size_mb = exe_path.stat().st_size / (1024 * 1024)
        print(f"[3/4] 打包成功!")
        print(f"  输出: {exe_path}")
        print(f"  大小: {size_mb:.1f} MB")
    else:
        dist_dir = exe_path.parent
        total_size = sum(f.stat().st_size for f in dist_dir.rglob("*") if f.is_file())
        size_mb = total_size / (1024 * 1024)
        print(f"[3/4] 打包成功!")
        print(f"  输出目录: {dist_dir}")
        print(f"  可执行文件: {exe_path}")
        print(f"  总大小: {size_mb:.1f} MB")
        print(f"  文件数: {sum(1 for _ in dist_dir.rglob('*') if _.is_file())}")

    print(f"\n[4/4] 分发说明:")
    if ONEFILE:
        print(f"  将 {NAME}.exe 复制到目标电脑即可运行。")
    else:
        print(f"  将整个 {NAME}/ 目录复制到目标电脑即可运行。")
        print(f"  建议打包为 .zip: 右键 {NAME}/ 目录 → 压缩")
        print(f"  注意: 目标电脑需要 NVIDIA 显卡 + 驱动才能使用 GPU 加速。")
        print(f"        如果没有 NVIDIA 显卡，程序会自动回退到 CPU 模式。")
else:
    print(f"\n[ERROR] 未找到输出文件: {exe_path}")
    print("  检查 build/ 目录下的 warn-*.txt 文件了解详情。")
    sys.exit(1)
