import io
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
from PIL import Image
from rembg import new_session, remove


LogCallback = Callable[[str], None]


def _resource_path(relative_path: str) -> Path:
    """Return resource path for both source runs and PyInstaller bundles."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / relative_path
    return Path(__file__).resolve().parent.parent / relative_path


DEFAULT_MODEL_REF = os.fspath(_resource_path("model/birefnet-general.onnx"))


@dataclass(slots=True)
class ExtractOptions:
    input_path: str
    output_folder: str
    padding: int = 10
    min_size: int = 50
    use_local_compression: bool = False
    model_path: str = DEFAULT_MODEL_REF


@dataclass(slots=True)
class ExtractResult:
    input_path: str
    output_folder: str
    output_files: list[str] = field(default_factory=list)
    detected_count: int = 0
    saved_count: int = 0
    filtered_count: int = 0
    elapsed_seconds: float = 0.0


def _default_logger(_: str) -> None:
    return None


def _create_session(model_path: str):
    model_ref = model_path.strip()
    candidate_path = Path(model_ref).expanduser()

    if candidate_path.exists():
        resolved_model_path = candidate_path.resolve()
        if not resolved_model_path.is_file():
            raise ValueError(f"模型路径不是文件: {resolved_model_path}")
        model_name = resolved_model_path.stem
        if model_name.startswith("birefnet-") or model_name in {
            "bria-rmbg",
            "isnet-general-use",
            "isnet-anime",
            "silueta",
            "sam",
            "u2net",
            "u2net_human_seg",
            "u2netp",
        }:
            os.environ["U2NET_HOME"] = os.fspath(resolved_model_path.parent)
            return new_session(model_name)

        return new_session(
            "u2net_custom",
            model_path=os.fspath(resolved_model_path),
        )

    return new_session(model_ref)


def _save_png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True, compress_level=9)
    return buffer.getvalue()


def _build_local_compressed_png_bytes(image: Image.Image) -> bytes:
    rgba_image = image.convert("RGBA")
    compressed_image = rgba_image.quantize(
        colors=256,
        method=Image.Quantize.FASTOCTREE,
        dither=Image.Dither.NONE,
    )
    return _save_png_bytes(compressed_image)


def _save_png(
    image: Image.Image,
    save_path: Path,
    *,
    use_local_compression: bool,
    logger: LogCallback,
) -> None:
    standard_bytes = _save_png_bytes(image)
    save_bytes = standard_bytes

    if use_local_compression:
        logger(f"正在执行本地 PNG 压缩: {save_path.name}")
        compressed_bytes = _build_local_compressed_png_bytes(image)
        if len(compressed_bytes) < len(standard_bytes):
            save_bytes = compressed_bytes
            ratio = (1 - len(compressed_bytes) / len(standard_bytes)) * 100
            logger(
                f"本地压缩完成: {save_path.name} "
                f"({len(standard_bytes)} -> {len(compressed_bytes)} bytes, "
                f"减少 {ratio:.1f}%)"
            )
        else:
            logger(
                f"本地压缩未获得更小体积，保留原始导出: {save_path.name}"
            )

    save_path.write_bytes(save_bytes)


def extract_and_split_ui(
    options: ExtractOptions,
    log_callback: LogCallback | None = None,
) -> ExtractResult:
    logger = log_callback or _default_logger
    start_time = time.perf_counter()

    input_path = Path(options.input_path).expanduser().resolve()
    output_folder = Path(options.output_folder).expanduser().resolve()

    if not input_path.exists():
        raise FileNotFoundError(f"输入图片不存在: {input_path}")
    if not input_path.is_file():
        raise ValueError(f"输入路径不是文件: {input_path}")

    output_folder.mkdir(parents=True, exist_ok=True)

    logger(f"开始处理图片: {input_path}")
    model_ref = options.model_path.strip()
    candidate_path = Path(model_ref).expanduser()
    if candidate_path.exists():
        logger(f"正在初始化去背模型文件: {candidate_path.resolve()}")
    else:
        logger(f"正在初始化去背模型: {model_ref}")
    session = _create_session(options.model_path)
    if options.use_local_compression:
        logger("已启用本地 PNG 压缩。")

    with input_path.open("rb") as source_file:
        input_data = source_file.read()

    logger("正在执行背景移除...")
    result_data = remove(input_data, session=session, alpha_matting=True)
    full_transparent_img = Image.open(io.BytesIO(result_data)).convert("RGBA")

    logger("正在分析透明通道并检测轮廓...")
    np_img = np.array(full_transparent_img)
    alpha_channel = np_img[:, :, 3]
    _, thresh = cv2.threshold(alpha_channel, 1, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(
        thresh,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE,
    )

    detected_count = len(contours)
    logger(f"检测到潜在 UI 元素数量: {detected_count}")

    base_name = input_path.stem
    output_files: list[str] = []
    saved_count = 0
    filtered_count = 0
    img_w, img_h = full_transparent_img.size

    for index, contour in enumerate(contours, start=1):
        x, y, width, height = cv2.boundingRect(contour)

        if width < options.min_size or height < options.min_size:
            filtered_count += 1
            logger(
                f"跳过第 {index} 个候选区域，尺寸过小: {width}x{height}"
            )
            continue

        saved_count += 1
        x1 = max(0, x - options.padding)
        y1 = max(0, y - options.padding)
        x2 = min(img_w, x + width + options.padding)
        y2 = min(img_h, y + height + options.padding)

        crop_img = full_transparent_img.crop((x1, y1, x2, y2))
        save_path = output_folder / f"{base_name}_icon_{saved_count}.png"
        _save_png(
            crop_img,
            save_path,
            use_local_compression=options.use_local_compression,
            logger=logger,
        )
        output_files.append(os.fspath(save_path))
        logger(f"已保存第 {saved_count} 个图标: {save_path}")

    elapsed_seconds = time.perf_counter() - start_time
    logger(
        "处理完成，"
        f"有效素材 {saved_count} 个，"
        f"过滤 {filtered_count} 个，"
        f"耗时 {elapsed_seconds:.2f} 秒。"
    )

    return ExtractResult(
        input_path=os.fspath(input_path),
        output_folder=os.fspath(output_folder),
        output_files=output_files,
        detected_count=detected_count,
        saved_count=saved_count,
        filtered_count=filtered_count,
        elapsed_seconds=elapsed_seconds,
    )
