"""Noise Print / Sensor Noise Inconsistency Analysis.

Divides the image into blocks and compares local noise variance.
Inconsistent noise across regions can indicate splicing or tampering.
"""

import argparse
import cv2 as cv
import numpy as np
from pathlib import Path


def analyze_noise(image_path, block_size=64, output_dir="noise_output"):
    image_path = Path(image_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    img = cv.imread(str(image_path))
    if img is None:
        raise FileNotFoundError(f"Image not found: {image_path}")

    gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY).astype(np.float32)

    # Estimate noise using a high-pass filter (Laplacian)
    noise = cv.Laplacian(gray, cv.CV_32F, ksize=3)

    h, w = noise.shape
    noise_map = np.zeros((h // block_size, w // block_size), dtype=np.float32)

    for i in range(0, h - block_size + 1, block_size):
        for j in range(0, w - block_size + 1, block_size):
            block = noise[i:i + block_size, j:j + block_size]
            noise_map[i // block_size, j // block_size] = np.std(block)

    # Normalize for visualization
    norm_map = cv.normalize(noise_map, None, 0, 255, cv.NORM_MINMAX).astype(np.uint8)
    heatmap = cv.applyColorMap(norm_map, cv.COLORMAP_JET)
    heatmap = cv.resize(heatmap, (w, h), interpolation=cv.INTER_NEAREST)

    overlay = cv.addWeighted(img, 0.6, heatmap, 0.4, 0)

    mean_noise = float(np.mean(noise_map))
    std_noise = float(np.std(noise_map))
    # Coefficient of variation: high value = inconsistent noise
    cv_ratio = float(std_noise / mean_noise) if mean_noise > 0 else 0.0

    cv.imwrite(str(output_dir / "noise_heatmap.png"), heatmap)
    cv.imwrite(str(output_dir / "noise_overlay.png"), overlay)

    print("========== NOISE ANALYSIS ==========")
    print(f"File: {image_path}")
    print(f"Mean noise: {mean_noise:.4f}")
    print(f"Std noise:  {std_noise:.4f}")
    print(f"CV ratio:   {cv_ratio:.4f}")
    if cv_ratio > 0.3:
        print("WARNING: High noise inconsistency detected - possible splicing.")
    else:
        print("Noise appears consistent across the image.")
    print("====================================")

    return {
        "mean_noise": mean_noise,
        "std_noise": std_noise,
        "cv_ratio": cv_ratio,
        "inconsistent": cv_ratio > 0.3,
        "output_heatmap": str(output_dir / "noise_heatmap.png"),
        "output_overlay": str(output_dir / "noise_overlay.png"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Noise Print Inconsistency Analysis")
    parser.add_argument("image", nargs="?", default="image/Hellow.jpg", help="Input image path")
    parser.add_argument("--block-size", type=int, default=64, help="Block size in pixels")
    parser.add_argument("--output-dir", default="noise_output", help="Output directory")
    args = parser.parse_args()

    analyze_noise(
        image_path=args.image,
        block_size=args.block_size,
        output_dir=args.output_dir,
    )
