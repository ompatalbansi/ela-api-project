from pydantic import BaseModel


class ElaMetricsResponse(BaseModel):
    mean_error: float
    max_error: float
    high_error_percentage: float


class NoiseMetricsResponse(BaseModel):
    noise_rms: float


class EdgeMetricsResponse(BaseModel):
    edge_pixel_percentage: float


class ElaUploadResponse(BaseModel):
    filename: str | None
    metrics: ElaMetricsResponse
    noise_metrics: NoiseMetricsResponse
    edge_metrics: EdgeMetricsResponse
    image_urls: dict[str, str]
    url_expires_in_seconds: int | None = None
