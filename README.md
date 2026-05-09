# AI Image Icon Extractor

一个把大模型生成的整张图片素材，自动拆分成前端可直接使用的透明 PNG icon 的桌面小工具。

很多时候，用大模型生成 UI 素材、按钮、贴纸或图标时，结果会是一张包含多个元素的图片。这个工具的目标是把这类图片里的有效图形自动抠出、裁剪、留白，并导出为独立的 icon 文件，方便直接放进前端项目的 `assets/icons`、`public/icons` 或设计素材目录中使用。

## 功能特点

- 支持选择或拖拽图片输入
- 使用本地 ONNX 去背模型移除图片背景
- 根据透明通道自动识别多个独立 UI/icon 元素
- 按轮廓自动裁剪，并支持自定义 padding
- 支持设置最小尺寸，过滤过小噪点
- 导出透明 PNG，适合前端直接引用
- 可选本地 PNG 压缩，减少资源体积
- 提供桌面 GUI、预览、处理日志和结果缩略图

## 适合场景

- 从 AI 生成的 icon sheet 中拆出单个 icon
- 从一张 UI 素材图中提取按钮、贴纸、小组件
- 快速整理前端项目需要的透明 PNG 素材
- 把 Midjourney、DALL-E、Stable Diffusion 等生成结果转成可落地使用的前端资源

## 项目结构

```text
.
├── app/
│   ├── main_window.py     # PySide6 桌面界面
│   ├── processor.py       # 图片去背、轮廓检测、裁剪和导出逻辑
│   └── worker.py          # 后台线程任务
├── model/
│   └── birefnet-general.onnx
├── main.py                # 应用入口
├── requirements.txt       # Python 依赖
├── build_macos.sh         # macOS 打包脚本
└── 小工具.spec             # PyInstaller 打包配置
```

## 环境要求

- Python 3.10+
- macOS、Windows 或 Linux
- 本地需要有 `model/birefnet-general.onnx` 模型文件

> 当前仓库默认从 `model/birefnet-general.onnx` 读取去背模型。如果你不打算把大模型文件上传到 GitHub，可以把它放到 Release 或网盘中，并在 README 中补充下载地址。

## 安装

```bash
git clone https://github.com/qiushuo10/icon_split.git
cd icon_split

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

Windows 用户可以使用：

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 运行

```bash
python main.py
```

启动后：

1. 选择或拖拽一张图片。
2. 选择输出目录。
3. 根据需要调整 `Padding` 和 `最小尺寸`。
4. 点击 `开始处理`。
5. 在输出目录中查看导出的透明 PNG icon。

## 参数说明

| 参数 | 说明 |
| --- | --- |
| Padding | 给每个导出的 icon 四周额外保留的透明边距 |
| 最小尺寸 | 过滤小于该尺寸的候选区域，用于去掉噪点 |
| 启用本地 PNG 压缩 | 使用 Pillow 对导出的 PNG 做本地压缩，适合减少前端资源体积 |

## 前端使用示例

导出的文件是透明 PNG，可以直接在前端项目中引用：

```tsx
export function IconButton() {
  return (
    <button className="icon-button">
      <img src="/icons/example_icon_1.png" alt="icon" />
    </button>
  );
}
```

```css
.icon-button img {
  width: 32px;
  height: 32px;
  object-fit: contain;
}
```

## macOS 打包

如果需要打包成 macOS 应用，可以先安装 PyInstaller：

```bash
pip install pyinstaller
```

然后执行：

```bash
chmod +x build_macos.sh
./build_macos.sh
```

打包配置会把 `model/birefnet-general.onnx` 一起放入应用包内。

## 上传 GitHub 前建议

建议不要上传本地缓存、虚拟环境和打包产物。可以在 `.gitignore` 中忽略：

```gitignore
.venv/
__pycache__/
*.pyc
.DS_Store
.idea/
.jbeval/
build/
dist/
```

如果模型文件体积较大，也可以忽略：

```gitignore
model/*.onnx
```

然后通过 GitHub Release、对象存储或其他下载方式提供模型文件。

## 工作原理

1. 读取输入图片。
2. 使用 `rembg` 和本地 ONNX 模型生成透明背景图片。
3. 读取 alpha 通道，找出非透明区域。
4. 使用 OpenCV 检测外部轮廓。
5. 根据轮廓边界裁剪每个元素。
6. 添加 padding，并过滤过小区域。
7. 导出为透明 PNG。

## 注意事项

- 输入图中每个 icon 之间最好有清晰间距，避免多个元素被识别成一个整体。
- 去背质量会影响最终切图效果。
- 对边缘特别复杂、半透明或阴影较重的图片，可能需要手动调整 `Padding` 和 `最小尺寸`。
- 当前主要输出 PNG，后续可以扩展 SVG tracing、批量处理、尺寸归一化等能力。

## License

暂未指定。上传 GitHub 前建议根据你的开源意图补充 `LICENSE` 文件。
