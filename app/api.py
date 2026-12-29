import io
import logging
import math
import time
import warnings

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from app.supabase_storage import (
    SupabaseBucket,
    SupabaseStorageError,
    SupabaseStorageNotConfigured,
    get_supabase_bucket,
)
from app.config import (
    MAX_IMAGE_PIXELS,
    MAX_UPLOAD_BYTES,
    SUPPORTED_IMAGE_FORMATS,
)
from app.ela_service import analyze_and_upload
from app.schemas import ElaUploadResponse


logger = logging.getLogger(__name__)
router = APIRouter()


def supabase_bucket_dependency(request: Request) -> SupabaseBucket:
    request_id = request.state.request_id
    try:
        return get_supabase_bucket()
    except SupabaseStorageNotConfigured as error:
        logger.error(
            "Supabase storage configuration is missing request_id=%s", request_id
        )
        raise HTTPException(status_code=503, detail=str(error)) from error
    except SupabaseStorageError as error:
        logger.error("Supabase storage is unavailable request_id=%s", request_id)
        raise HTTPException(status_code=503, detail=str(error)) from error


def validate_image(contents: bytes) -> tuple[str, int, int]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(contents)) as image:
                image_format = image.format
                if (
                    image_format is None
                    or image_format not in SUPPORTED_IMAGE_FORMATS
                ):
                    raise HTTPException(
                        status_code=415,
                        detail="Upload a JPEG, PNG, BMP, TIFF, or WebP image.",
                    )
                width, height = image.size
                if width * height > MAX_IMAGE_PIXELS:
                    raise HTTPException(
                        status_code=413, detail="Image dimensions exceed the limit."
                    )
                image.verify()
                return image_format, width, height
    except HTTPException:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as error:
        raise HTTPException(
            status_code=400, detail="Uploaded file is not a valid image."
        ) from error


@router.post("/upload", response_model=ElaUploadResponse)
async def upload_image_for_ela(
    request: Request,
    image: UploadFile = File(...),
    quality: int = Form(default=90, ge=1, le=100),
    scale: float = Form(default=15, gt=0),
    bucket: SupabaseBucket = Depends(supabase_bucket_dependency),
) -> ElaUploadResponse:
    request_id = request.state.request_id
    request_started = time.perf_counter()
    logger.info("ELA request started request_id=%s", request_id)

    contents = await image.read(MAX_UPLOAD_BYTES + 1)
    logger.info(
        "ELA upload received request_id=%s size_bytes=%d",
        request_id,
        len(contents),
    )
    if len(contents) > MAX_UPLOAD_BYTES:
        logger.warning("ELA upload rejected as oversized request_id=%s", request_id)
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit.",
        )
    if not contents:
        logger.warning("ELA upload rejected as empty request_id=%s", request_id)
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if not math.isfinite(scale):
        logger.warning("ELA upload rejected for non-finite scale request_id=%s", request_id)
        raise HTTPException(status_code=422, detail="Scale must be a finite number.")

    try:
        image_format, width, height = validate_image(contents)
    except HTTPException as error:
        logger.warning(
            "ELA upload rejected request_id=%s status_code=%d",
            request_id,
            error.status_code,
        )
        raise
    logger.info(
        "ELA image validated request_id=%s format=%s width=%d height=%d",
        request_id,
        image_format,
        width,
        height,
    )

    try:
        logger.info("ELA analysis and upload started request_id=%s", request_id)
        metrics, noise_metrics, edge_metrics, image_urls = await run_in_threadpool(
            analyze_and_upload, contents, quality, scale, bucket, request_id
        )
    except Exception as error:
        logger.error(
            "ELA analysis or Supabase upload failed request_id=%s error_type=%s",
            request_id,
            type(error).__name__,
        )
        raise HTTPException(
            status_code=502, detail="ELA processing or Supabase upload failed."
        ) from error

    duration_ms = (time.perf_counter() - request_started) * 1000
    logger.info(
        "ELA request completed request_id=%s output_count=%d duration_ms=%.2f",
        request_id,
        len(image_urls),
        duration_ms,
    )

    return ElaUploadResponse(
        filename=image.filename,
        metrics=metrics,
        noise_metrics=noise_metrics,
        edge_metrics=edge_metrics,
        image_urls=image_urls,
    )
