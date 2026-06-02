# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_dynamic_libs
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = [('C:\\Users\\misaka\\PycharmProjects\\yolov26\\dk-test\\features\\trainer\\docs.md', 'features\\trainer')]
binaries = []
hiddenimports = ['ultralytics', 'ultralytics.nn', 'ultralytics.nn.modules', 'ultralytics.nn.tasks', 'ultralytics.utils', 'ultralytics.utils.metrics', 'ultralytics.utils.loss', 'ultralytics.utils.tal', 'ultralytics.utils.plotting', 'ultralytics.engine', 'ultralytics.engine.results', 'ultralytics.data', 'ultralytics.data.build', 'ultralytics.data.dataset', 'ultralytics.data.loaders', 'ultralytics.data.augment', 'torch', 'torchvision', 'torchvision.ops', 'torchvision.transforms', 'torch.backends.cudnn', 'cv2', 'cv2.dnn', 'numpy', 'numpy.core', 'mss', 'mss.windows', 'PIL', 'PIL.Image', 'PIL.ImageDraw', 'PySide6', 'PySide6.QtCore', 'PySide6.QtGui', 'PySide6.QtWidgets', 'PySide6.QtNetwork', 'shiboken6', 'yaml', 'pywintypes', 'win32gui', 'win32con', 'psutil', 'label_studio_sdk', 'label_studio_sdk.client', 'onnx', 'http.server', 'socketserver', 'urllib.request', 'urllib.error', 'tempfile', 'zipfile', 'json', 'csv', 'logging']
binaries += collect_dynamic_libs('torch')
binaries += collect_dynamic_libs('torchvision')
hiddenimports += collect_submodules('ultralytics')
tmp_ret = collect_all('ultralytics')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['C:\\Users\\misaka\\PycharmProjects\\yolov26\\dk-test\\main.py'],
    pathex=['C:\\Users\\misaka\\PycharmProjects\\yolov26\\dk-test', 'C:\\Users\\misaka\\PycharmProjects\\yolov26'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='YOLO_Tools',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='YOLO_Tools',
)
