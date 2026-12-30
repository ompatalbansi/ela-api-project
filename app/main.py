import logging
import time
import uuid

from fastapi import FastAPI
from fastapi import Request

from app.api import router as ela_router


logger = logging.getLogger(__name__)
app = FastAPI(title="ELA Image Analysis API", version="1.0.0")
app.include_router(ela_router, prefix="/ela", tags=["ELA"])


@app.middleware("http")
async def log_http_requests(request: Request, call_next):
    request_id = uuid.uuid4().hex  # Generate a unique request ID
    request.state.request_id = request_id
    started = time.perf_counter()
    logger.info(
        "HTTP request started request_id=%s method=%s path=%s",
        request_id,
        request.method,
        request.url.path,
    )
    try:
        response = await call_next(request)
    except Exception as error:
        logger.error(
            "HTTP request failed request_id=%s error_type=%s",
            request_id,
            type(error).__name__,
        )
        raise

    duration_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id

    logger.info(
        "HTTP request completed request_id=%s status_code=%d duration_ms=%.2f",
        request_id,
        response.status_code,
        duration_ms,
    )


    return response

@app.get("/", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ELA Api is running!!  2"}

@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
