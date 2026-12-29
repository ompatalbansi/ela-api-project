"""Edge Inconsistency Analysis.

Compares Canny edge density across image blocks. Abrupt changes in edge
density at region boundaries can indicate splicing or pasting.
"""

import argparse
import cv2 as cv
import numpy as np
from pathlib import Path


def analyze_edges(image_path, block_size=64, output_dir="edge_output"):
    image_path = Path(image_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    img = cv.imread(str(image_path))
    if img is None:
        raise FileNotFoundError(f"Image not found: {image_path}")

    gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
    edges = cv.Canny(gray, 50, 150)

    h, w = edges.shape
    edge_density_map = np.zeros((h // block_size, w // block_size), dtype=np.float32)

    for i in range(0, h - block_size + 1, block_size):
        for j in range(0, w - block_size + 1, block_size):
            block = edges[i:i + block_size, j:j + block_size]
            edge_density_map[i // block_size, j // block_size] = np.mean(block) / 255.0

    # Normalize for visualization
    norm_map = cv.normalize(edge_density_map, None, 0, 255, cv.NORM_MINMAX).astype(np.uint8)
    heatmap = cv.applyColorMap(norm_map, cv.COLORMAP_JET)
    heatmap = cv.resize(heatmap, (w, h), interpolation=cv.INTER_NEAREST)

    overlay = cv.addWeighted(img, 0.6, heatmap, 0.4, 0)

    mean_density = float(np.mean(edge_density_map))
    std_density = float(np.std(edge_density_map))
    cv_ratio = float(std_density / mean_density) if mean_density > 0 else 0.0

    cv.imwrite(str(output_dir / "edge_heatmap.png"), heatmap)
    cv.imwrite(str(output_dir / "edge_overlay.png"), overlay)

    print("========== EDGE INCONSISTENCY ANALYSIS ==========")
    print(f"File: {image_path}")
    print(f"Mean edge density: {mean_density:.4f}")
    print(f"Std edge density:  {std_density:.4f}")
    print(f"CV ratio:          {cv_ratio:.4f}")
    if cv_ratio > 0.4:
        print("WARNING: High edge inconsistency - possible tampering boundary.")
    else:
        print("Edge density appears consistent across the image.")
    print("=================================================")

    return {
        "mean_density": mean_density,
        "std_density": std_density,
        "cv_ratio": cv_ratio,
        "inconsistent": cv_ratio > 0.4,
        "output_heatmap": str(output_dir / "edge_heatmap.png"),
        "output_overlay": str(output_dir / "edge_overlay.png"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Edge Inconsistency Analysis")
    parser.add_argument("image", nargs="?", default="image/Hellow.jpg", help="Input image path")
    parser.add_argument("--block-size", type=int, default=64, help="Block size in pixels")
    parser.add_argument("--output-dir", default="edge_output", help="Output directory")
    args = parser.parse_args()

    analyze_edges(
        image_path=args.image,
        block_size=args.block_size,
        output_dir=args.output_dir,
    )
