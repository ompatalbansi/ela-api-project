import logging
import tempfile
import threading
from pathlib import Path
import time

from app.supabase_storage import SupabaseBucket, upload_ela_images
from app.ela import EdgeMetrics, ElaMetrics, NoiseMetrics, perform_ela


_ELA_LOCK = threading.Lock()
logger = logging.getLogger(__name__)


def analyze_and_upload(
    contents: bytes,
    quality: int,
    scale: float,
    bucket: SupabaseBucket,
    request_id: str,
) -> tuple[ElaMetrics, NoiseMetrics, EdgeMetrics, dict[str, str]]:
    workflow_started = time.perf_counter()
    logger.info(
        "ELA workflow started request_id=%s input_size_bytes=%d",
        request_id,
        len(contents),
    )
    with tempfile.TemporaryDirectory(prefix="ela-") as temp_dir:
        temp_path = Path(temp_dir)
        image_path = temp_path / "input-image"
        output_dir = temp_path / "ela-output"
        image_path.write_bytes(contents)
        logger.info("ELA input staged request_id=%s", request_id)

        with _ELA_LOCK:
            logger.info("ELA calculation started request_id=%s", request_id)
            ela_metrics, noise_metrics, edge_metrics = perform_ela(
                image_path=image_path,
                quality=quality,
                scale=scale,
                output_dir=output_dir,
                request_id=request_id,
            )

        logger.info("ELA calculation finished request_id=%s", request_id)
        image_urls = upload_ela_images(output_dir, bucket, request_id)

    logger.info(
        "ELA workflow finished request_id=%s duration_ms=%.2f",
        request_id,
        (time.perf_counter() - workflow_started) * 1000,
    )
    return ela_metrics, noise_metrics, edge_metrics, image_urls
