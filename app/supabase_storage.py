import logging
import os
import time
import uuid
from pathlib import Path
from typing import BinaryIO, Mapping, Protocol

from app.config import ANALYSIS_OUTPUT_FILES
from app.supabase_client import (
    SupabaseConfigurationError,
    get_supabase_client,
)


logger = logging.getLogger(__name__)


class SupabaseBucket(Protocol):
    def upload(
        self, path: str, file: BinaryIO, file_options: dict[str, object]
    ) -> object: ...

    def get_public_url(self, path: str) -> str: ...


class SupabaseStorageError(RuntimeError):
    pass


class SupabaseStorageNotConfigured(SupabaseStorageError):
    pass


def get_supabase_bucket() -> SupabaseBucket:
    bucket_name = os.getenv("SUPABASE_BUCKET_NAME", "buckettest")
    if not bucket_name:
        raise SupabaseStorageNotConfigured(
            "Supabase Storage is not configured. Set SUPABASE_BUCKET_NAME."
        )

    try:
        return get_supabase_client().storage.from_(bucket_name)
    except SupabaseConfigurationError as error:
        raise SupabaseStorageNotConfigured(str(error)) from error
    except SupabaseStorageError:
        raise
    except Exception as error:
        raise SupabaseStorageError("Supabase Storage is unavailable.") from error


def upload_ela_images(
    output_dir: Path, bucket: SupabaseBucket, request_id: str
) -> dict[str, str]:
    object_prefix = f"ela/{uuid.uuid4().hex}"
    image_urls: dict[str, str] = {}

    for file_name in ANALYSIS_OUTPUT_FILES:
        object_path = f"{object_prefix}/{file_name}"
        image_path = output_dir / file_name
        logger.info(
            "Supabase image upload started request_id=%s file=%s",
            request_id,
            file_name,
        )
        upload_started = time.perf_counter()
        try:
            size_bytes = image_path.stat().st_size
            with image_path.open("rb") as image_file:
                bucket.upload(
                    path=object_path,
                    file=image_file,
                    file_options={"content-type": "image/png", "upsert": False},
                )
        except Exception as error:
            logger.error(
                "Supabase image upload failed request_id=%s file=%s error_type=%s",
                request_id,
                file_name,
                type(error).__name__,
            )
            raise SupabaseStorageError(
                f"Supabase failed to upload {file_name}."
            ) from error
        logger.info(
            "Supabase image upload completed request_id=%s file=%s size_bytes=%d duration_ms=%.2f",
            request_id,
            file_name,
            size_bytes,
            (time.perf_counter() - upload_started) * 1000,
        )

        try:
            public_url = bucket.get_public_url(object_path)
        except Exception as error:
            logger.error(
                "Supabase public URL generation failed request_id=%s file=%s error_type=%s",
                request_id,
                file_name,
                type(error).__name__,
            )
            raise SupabaseStorageError(
                f"Supabase could not generate a public URL for {file_name}."
            ) from error

        public_url = public_url.removesuffix("?")
        if not public_url:
            logger.error(
                "Supabase returned no public URL request_id=%s file=%s",
                request_id,
                file_name,
            )
            raise SupabaseStorageError(
                f"Supabase did not return a public URL for {file_name}."
            )

        image_urls[file_name] = public_url
        logger.info(
            "Supabase public URL generated request_id=%s file=%s",
            request_id,
            file_name,
        )

    return image_urls
