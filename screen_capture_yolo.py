#!/usr/bin/env python3
"""
屏幕画面捕获 + YOLO 目标检测脚本

功能:
  - 根据进程名自动定位并捕获目标窗口画面
  - 使用 YOLO 模型进行实时目标检测
  - 支持两种输出模式:
    1. video  : 将推理结果保存为同等时长的视频文件
    2. realtime: 实时窗口显示推理画面

用法示例:
  # 实时查看 chrome 窗口的推理画面
  python screen_capture_yolo.py -p chrome.exe

  # 录制 30 秒视频
  python screen_capture_yolo.py -p notepad.exe -o video --duration 30

  # 使用自定义模型和置信度
  python screen_capture_yolo.py -p chrome.exe -m yolov8n.pt --conf 0.5

  # 列出进程窗口后手动选择
  python screen_capture_yolo.py -p chrome.exe --list
  python screen_capture_yolo.py -p chrome.exe --index 1
"""

import argparse
import sys
import time
import os
from pathlib import Path

import cv2
import numpy as np

# ---------- 可选依赖检查 ----------

def _check_dependency(module_name: str, pkg_name: str):
    try:
        __import__(module_name)
    except ImportError:
        print(f"缺少依赖: {pkg_name}")
        print(f"请运行: pip install {pkg_name}")
        sys.exit(1)


_check_dependency("mss", "mss")
_check_dependency("win32gui", "pywin32")
_check_dependency("psutil", "psutil")
_check_dependency("ultralytics", "ultralytics")

import mss
import win32gui
import win32process
import win32con
import psutil
from ultralytics import YOLO


# ---------- 窗口查找 ----------

def find_windows_by_process_name(process_name: str) -> list[dict]:
    """根据进程名查找所有可见窗口。返回窗口信息列表，每个元素含 hwnd/title/pid/rect/size。"""
    windows = []
    name_lower = process_name.lower()

    def enum_callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = psutil.Process(pid)
            if name_lower not in proc.name().lower():
                return
            title = win32gui.GetWindowText(hwnd)
            rect = win32gui.GetWindowRect(hwnd)  # (left, top, right, bottom)
            w, h = rect[2] - rect[0], rect[3] - rect[1]
            if w > 0 and h > 0:
                windows.append({
                    "hwnd": hwnd,
                    "title": title,
                    "pid": pid,
                    "rect": rect,
                    "size": (w, h),
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    win32gui.EnumWindows(enum_callback, None)
    return windows


def list_process_windows(process_name: str):
    """列出指定进程的所有可见窗口，找不到时退出。"""
    windows = find_windows_by_process_name(process_name)
    if not windows:
        print(f"未找到进程 '{process_name}' 的可见窗口")
        print("\n当前可能相关的进程:")
        seen = set()
        common = {"chrome", "edge", "firefox", "notepad", "code", "explorer",
                  "cmd", "powershell", "terminal", "discord", "spotify"}
        for proc in psutil.process_iter(["name"]):
            name = proc.info["name"]
            if name and name.lower() not in seen:
                for kw in common:
                    if kw in name.lower():
                        seen.add(name.lower())
                        print(f"  {name} (PID: {proc.pid})")
                        break
        sys.exit(1)

    print(f"找到 {len(windows)} 个窗口:")
    for i, w in enumerate(windows):
        print(f"  [{i}] 标题: '{w['title']}' | 大小: {w['size'][0]}x{w['size'][1]} | PID: {w['pid']}")
    return windows


def select_window(windows: list[dict], index: int | None) -> dict:
    """选择要捕获的窗口。单窗口自动选择，多窗口默认取面积最大的。"""
    if index is not None:
        if 0 <= index < len(windows):
            return windows[index]
        print(f"错误: 索引 {index} 超出范围 (0-{len(windows) - 1})")
        sys.exit(1)
    if len(windows) == 1:
        return windows[0]
    print("未指定窗口索引，自动选择面积最大的窗口")
    return max(windows, key=lambda w: w["size"][0] * w["size"][1])


# ---------- 主循环 ----------

def capture_and_infer(monitor: dict, model: YOLO, args):
    """屏幕捕获 + YOLO 推理主循环。"""

    sct = mss.mss()
    fps = args.fps
    frame_interval = 1.0 / fps

    writer = None
    start_time: float | None = None
    frame_count = 0

    window_name = "YOLO Screen Capture"
    if args.output == "realtime":
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)

    try:
        while True:
            t0 = time.perf_counter()

            # 1. 捕获窗口区域
            img = sct.grab(monitor)
            frame = np.array(img)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

            # 2. 记录开始时间 / 初始化视频写入器
            if start_time is None:
                start_time = time.perf_counter()
                if args.output == "video":
                    h, w = frame.shape[:2]
                    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                    writer = cv2.VideoWriter(args.output_path, fourcc, fps, (w, h))
                    print(f"开始录制视频: {args.output_path}")

            # 3. YOLO 推理
            results = model(frame, conf=args.conf, device=args.device, verbose=False)
            annotated = results[0].plot()

            frame_count += 1

            # 4. 输出
            if args.output == "realtime":
                cv2.imshow(window_name, annotated)
                elapsed = time.perf_counter() - start_time
                info = f"FPS: {frame_count / elapsed:.1f} | 帧数: {frame_count}"
                print(f"\r{info}", end="", flush=True)
            elif writer is not None:
                writer.write(annotated)
                elapsed = time.perf_counter() - start_time
                print(f"\r录制中... 帧数: {frame_count} | 时长: {elapsed:.1f}s",
                      end="", flush=True)

            # 5. 退出条件
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q") or key == 27:  # q 或 ESC
                break
            if args.duration > 0 and (time.perf_counter() - start_time) >= args.duration:
                break

            # 6. 帧率控制
            elapsed = time.perf_counter() - t0
            if elapsed < frame_interval:
                time.sleep(frame_interval - elapsed)

    except KeyboardInterrupt:
        print("\n用户中断")
    finally:
        cv2.destroyAllWindows()
        sct.close()
        if writer is not None:
            writer.release()
            total = time.perf_counter() - start_time if start_time else 0
            print(f"\n视频已保存: {args.output_path}")
            print(f"总帧数: {frame_count} | 时长: {total:.1f}s | "
                  f"平均 FPS: {frame_count / total:.1f}" if total > 0 else "")


# ---------- 入口 ----------

def main():
    parser = argparse.ArgumentParser(
        description="屏幕画面捕获 + YOLO 目标检测",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python screen_capture_yolo.py -p chrome.exe
  python screen_capture_yolo.py -p notepad.exe -o video --duration 30
  python screen_capture_yolo.py -p chrome.exe -m yolov8n.pt --conf 0.5
  python screen_capture_yolo.py -p chrome.exe --list
        """,
    )

    parser.add_argument("-p", "--process", required=True,
                        help="目标进程名 (如 chrome.exe, notepad.exe)")
    parser.add_argument("-m", "--model", default="yolo26n.pt",
                        help="YOLO 模型文件路径 (默认: yolo26n.pt)")
    parser.add_argument("-o", "--output", choices=["video", "realtime"],
                        default="realtime",
                        help="输出模式: video=保存视频, realtime=实时显示 (默认: realtime)")
    parser.add_argument("--output-path", default="output.mp4",
                        help="视频输出路径 (默认: output.mp4)")
    parser.add_argument("--fps", type=int, default=30,
                        help="捕获帧率 (默认: 30)")
    parser.add_argument("--duration", type=int, default=0,
                        help="录制时长/秒 (0=无限, 按 q 停止)")
    parser.add_argument("--conf", type=float, default=0.25,
                        help="检测置信度阈值 (默认: 0.25)")
    parser.add_argument("--device", default="0",
                        help="推理设备 (0=GPU, cpu=CPU)")
    parser.add_argument("--list", action="store_true",
                        help="仅列出进程窗口后退出")
    parser.add_argument("--index", type=int, default=None,
                        help="窗口索引 (多窗口时用于选择)")

    args = parser.parse_args()

    # 查找并选择窗口
    windows = list_process_windows(args.process)
    if args.list:
        return

    target = select_window(windows, args.index)
    print(f"已选择窗口: '{target['title']}' ({target['size'][0]}x{target['size'][1]})")

    # 加载模型
    print(f"加载 YOLO 模型: {args.model}")
    model = YOLO(args.model)

    # 构建 mss 截图区域
    rect = target["rect"]
    monitor = {
        "left": rect[0],
        "top": rect[1],
        "width": rect[2] - rect[0],
        "height": rect[3] - rect[1],
    }
    print(f"捕获区域: ({monitor['left']}, {monitor['top']}) "
          f"{monitor['width']}x{monitor['height']}")

    if args.output == "video":
        print(f"输出模式: 视频 → {args.output_path}")
        if args.duration > 0:
            print(f"录制时长: {args.duration}s")
    else:
        print("输出模式: 实时显示")

    print("按 'q' 或 ESC 停止\n")

    capture_and_infer(monitor, model, args)


if __name__ == "__main__":
    main()
