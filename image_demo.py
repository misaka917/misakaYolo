import torch
print("PyTorch 能否看到显卡？", torch.cuda.is_available())
print("当前显卡名称：", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "无")
from ultralytics import YOLO

# 1. 加载最新的 YOLOv26 预训练模型（Nano 版本，适合 CPU 极速运行）
model = YOLO("yolo26n.pt")

# 连续跑 5 次同一张图，观察控制台输出的每一帧速度变化
for i in range(5):
    print(f"--- 第 {i+1}次推理 ---")
    results = model("bus.jpg", show=False, save=False ,device=0)


# 2. 传入需要识别的图片路径
# show=True 会自动弹窗显示结果，save=True 会将识别后的图片保存在 runs/detect/predict 文件夹下
results = model("bus.jpg", show=False, save=False,device=0)

# 3. 如果你想在代码里手动获取识别到的数据：
for result in results:
    boxes = result.boxes  # 识别到的所有边界框
    for box in boxes:
        cls_id = int(box.cls[0])  # 类别 ID
        cls_name = model.names[cls_id]  # 类别名称（如 "person", "bus"）
        conf = float(box.conf[0])  # 置信度 (0~1)
        xyxy = box.xyxy[0].tolist()  # 坐标 [x_min, y_min, x_max, y_max]

        print(f"检测到: {cls_name} | 置信度: {conf:.2f} | 坐标: {xyxy}")