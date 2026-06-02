# 模型训练模块使用说明

## 工作流程

```
视频选择 → 抽帧 → 标注 → 构建数据集 → 训练 → 导出模型
```

## Step 1: 视频抽帧

1. 点击「添加视频」选择一个或多个视频文件
2. 设置抽帧间隔:
   - **帧模式**: 每隔 N 帧抽取一帧 (如 30 = 每 30 帧一张)
   - **秒模式**: 每隔 N 秒抽取一帧 (如 2 = 每 2 秒一张)
3. 选择输出目录
4. 点击「开始抽帧」

> 建议: 动作较慢的场景用较大间隔 (60-120帧)，动作快的场景用较小间隔 (15-30帧)

---

## Step 2: 数据标注

标注工具有两种可选，在左上角下拉框切换:

### 方式 A: Label Studio (推荐 — Web 界面, Windows 兼容好)

#### 安装
```bash
pip install label-studio
```

#### 框选标注操作步骤

**1. 启动服务**
点击「启动 Label Studio」按钮，自动安装并启动本地服务器。

**2. 打开网页**
浏览器访问 http://localhost:8080，首次需要注册账号（本地账号即可）。

**3. 创建项目**
- 点击右上角「Create」创建新项目
- Project Name: 任意命名（如 `my-yolo-project`）
- Data Import: 点击「Upload Files」，选择抽帧图片目录中的所有 `.jpg` 文件
- 然后点击「Save」保存

**4. 配置标注界面（关键步骤）**
- 进入项目 → 点击右上角「Settings」
- 点击「Labeling Interface」
- 切换到「Code」视图
- **清空默认内容**，粘贴以下模板:

```xml
<View>
  <Image name="image" value="$image"/>
  <RectangleLabels name="label" toName="image">
    <Label value="person" background="#FF0000"/>
    <Label value="car" background="#00FF00"/>
    <Label value="dog" background="#0000FF"/>
  </RectangleLabels>
</View>
```

> 把 `<Label value="...">` 替换成你的实际类别名称，每个类别一行。
> 可以在本工具的「类别名称」输入框中填写后，类别会自动列出供参考。

- 点击「Save」保存

**5. 开始标注**
- 点击项目中的图片开始标注
- 在图片上拖拽鼠标画框
- 右侧选择对应类别标签
- 按 `Enter` 提交，按 `1` `2` `3` 等数字键快速切换类别
- 标注完一张后，顶部箭头切换到下一张

**6. 导出标注结果**
- 标注完成后，点击项目右上角「Export」
- 格式选择 **YOLO**
- 点击「Export」下载 zip 文件

**7. 导入到本工具**
- 回到本工具，点击「导入 LS 导出」
- 选择刚下载的 zip 文件
- 自动将 labels/*.txt 提取到图片目录中

### 方式 B: LabelImg (桌面应用)

```bash
pip install labelImg
```

- 点击「打开 LabelImg」自动安装并启动
- 在工具中打开图片目录，拖拽画框，保存标注
- `.txt` 标注文件自动保存在同名图片旁

---

## Step 3: 模型训练

### 3.1 构建数据集

点击「构建数据集」自动:
1. 扫描已标注的图片 (有对应 .txt 的 .jpg)
2. 按 8:2 划分训练集/验证集
3. 复制到 `dataset/` 目录结构
4. 生成 `data.yaml` 配置文件

### 3.2 训练参数

| 参数 | 说明 | 建议值 |
|------|------|--------|
| 基础模型 | 预训练权重 | `yolo26n.pt` |
| Epochs | 训练轮数 | 100-300 |
| Batch | 批大小 | 8-16 (GPU) / 4 (CPU) |
| imgsz | 输入分辨率 | 640 |
| 设备 | GPU/CPU | GPU(0) |

### 3.3 输出

训练结果保存在 `输出目录/runs/train_*/weights/`:
- `best.pt` — 验证集上最佳模型
- `last.pt` — 最后一个 epoch 的模型

---

## 标注格式说明 (YOLO)

每张图片对应一个同名 `.txt` 文件:

```
<class_id> <x_center> <y_center> <width> <height>
```

- 坐标归一化到 0.0 ~ 1.0
- `x_center`, `y_center` = 框中心点坐标
- `width`, `height` = 框宽高

示例 (`frame_000030.txt`):
```
0 0.523 0.617 0.082 0.145
1 0.312 0.456 0.065 0.120
```

## 常见问题

**Q: Label Studio 网页打不开?**
A: 确认服务已启动, 等待几秒刷新。检查终端是否有报错。

**Q: 训练时显存不足?**
A: 减小 `batch` 或 `imgsz`，或减少抽帧数量。

**Q: 导入 LS 导出提示找不到 labels/?**
A: 确认导出时选择了 YOLO 格式。zip 内应包含 `labels/` 文件夹和 `classes.txt`。

**Q: 需要多少标注数据?**
A: 建议每个类别至少 50-100 张，越多效果越好。

**Q: 支持哪些模型?**
A: 所有 Ultralytics YOLO 模型 (yolov8n/s/m/l/x, yolo26n/s/m/l/x 等)。
