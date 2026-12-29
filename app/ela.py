import io
import logging
from pathlib import Path
import time
from typing import TypedDict

import cv2
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageChops, ImageEnhance


logger = logging.getLogger(__name__)


class ElaMetrics(TypedDict):
    mean_error: float
    max_error: float
    high_error_percentage: float


class NoiseMetrics(TypedDict):
    noise_rms: float


class EdgeMetrics(TypedDict):
    edge_pixel_percentage: float


def perform_ela(
    image_path: str | Path,
    quality: int = 90,
    scale: float = 15,
    output_dir: str | Path = "ela_output",
    request_id: str = "-",
) -> tuple[ElaMetrics, NoiseMetrics, EdgeMetrics]:
    image_path = Path(image_path)
    output_dir = Path(output_dir)
    analysis_started = time.perf_counter()

    if not 1 <= quality <= 100:
        raise ValueError("JPEG quality must be between 1 and 100")
    if scale <= 0:
        raise ValueError("ELA scale must be greater than 0")
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("ELA step started request_id=%s step=load_image", request_id)
    with Image.open(image_path) as source_image:
        original = source_image.convert("RGB")
    logger.info(
        "ELA step completed request_id=%s step=load_image width=%d height=%d",
        request_id,
        original.width,
        original.height,
    )

    logger.info("ELA step started request_id=%s step=recompress", request_id)
    buffer = io.BytesIO()
    original.save(buffer, format="JPEG", quality=quality)
    buffer.seek(0)
    with Image.open(buffer) as recompressed_image:
        recompressed = recompressed_image.convert("RGB")
    logger.info("ELA step completed request_id=%s step=recompress", request_id)

    logger.info("ELA step started request_id=%s step=calculate_difference", request_id)
    difference = ImageChops.difference(original, recompressed)
    ela_image = ImageEnhance.Brightness(difference).enhance(scale)

    diff_array = np.asarray(difference, dtype=np.float32)
    ela_array = np.asarray(ela_image, dtype=np.uint8)
    error_map = np.max(diff_array, axis=2)

    mean_error = float(np.mean(error_map))
    max_error = float(np.max(error_map))
    high_error_percentage = float(np.mean(error_map > 30) * 100)
    logger.info(
        "ELA step completed request_id=%s step=calculate_difference",
        request_id,
    )

    original_array = np.asarray(original)
    grayscale = cv2.cvtColor(original_array, cv2.COLOR_RGB2GRAY)
    grayscale_float = grayscale.astype(np.float32)
    blurred = cv2.GaussianBlur(grayscale, (0, 0), sigmaX=1.0).astype(np.float32)
    noise_residual = grayscale_float - blurred
    noise_rms = float(np.sqrt(np.mean(np.square(noise_residual))))
    noise_map = cv2.normalize(
        np.abs(noise_residual), None, 0, 255, cv2.NORM_MINMAX
    ).astype(np.uint8)
    noise_heatmap = cv2.applyColorMap(noise_map, cv2.COLORMAP_JET)
    noise_heatmap = cv2.cvtColor(noise_heatmap, cv2.COLOR_BGR2RGB)

    edge_map = cv2.Canny(grayscale, threshold1=100, threshold2=200)
    edge_pixel_percentage = float(np.count_nonzero(edge_map) / edge_map.size * 100)

    logger.info(
        "Image analysis metrics calculated request_id=%s noise_rms=%.4f edge_pixel_percentage=%.4f",
        request_id,
        noise_rms,
        edge_pixel_percentage,
    )
    logger.info(
        "Image analysis step started request_id=%s step=render_visualizations",
        request_id,
    )
    heatmap = cv2.applyColorMap(ela_array, cv2.COLORMAP_JET)
    heatmap = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)
    overlay = cv2.addWeighted(original_array, 0.65, heatmap, 0.35, 0)

    original.save(output_dir / "original.png")
    ela_image.save(output_dir / "ela_difference.png")
    Image.fromarray(heatmap).save(output_dir / "ela_heatmap.png")
    Image.fromarray(overlay).save(output_dir / "ela_overlay.png")
    Image.fromarray(noise_heatmap).save(output_dir / "noise_map.png")
    Image.fromarray(edge_map).save(output_dir / "edge_map.png")

    figure, axes = plt.subplots(2, 3, figsize=(18, 12))
    analysis_views = (
        (axes[0, 0], original, "Original Image"),
        (axes[0, 1], ela_image, f"ELA Difference (Quality={quality}, Scale={scale})"),
        (axes[0, 2], overlay, "ELA Overlay"),
        (axes[1, 0], noise_heatmap, "Noise Residual Heatmap"),
        (axes[1, 1], edge_map, "Canny Edge Map"),
    )

    try:
        for axis, view, title in analysis_views:
            axis.imshow(view, cmap="gray" if title == "Canny Edge Map" else None)
            axis.set_title(title)
            axis.axis("off")
        axes[1, 2].axis("off")

        plt.tight_layout()
        plt.savefig(output_dir / "comparison.png", dpi=200)
    finally:
        plt.close(figure)
    logger.info(
        "Image analysis step completed request_id=%s step=render_visualizations output_count=7",
        request_id,
    )
    logger.info(
        "Image analysis completed request_id=%s duration_ms=%.2f",
        request_id,
        (time.perf_counter() - analysis_started) * 1000,
    )

    return (
        {
            "mean_error": mean_error,
            "max_error": max_error,
            "high_error_percentage": high_error_percentage,
        },
        {"noise_rms": noise_rms},
        {"edge_pixel_percentage": edge_pixel_percentage},
    )
