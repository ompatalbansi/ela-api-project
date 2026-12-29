MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
SUPPORTED_IMAGE_FORMATS = frozenset({"JPEG", "PNG", "BMP", "TIFF", "WEBP"})
ANALYSIS_OUTPUT_FILES = (
    "original.png",
    "ela_difference.png",
    "ela_heatmap.png",
    "ela_overlay.png",
    "noise_map.png",
    "edge_map.png",
    "comparison.png",
)
