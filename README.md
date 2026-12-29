# ELA Image Analysis API

This FastAPI service accepts an image, performs Error Level Analysis (ELA), uploads the generated PNG images to Supabase Storage, and returns direct public URLs.

## Configure Supabase

Create a **public** Supabase Storage bucket (the default name is `buckettest`) and set these environment variables before starting the service. Anyone with an image URL can access that image, and public URLs do not expire.

- `SUPABASE_URL`: the Supabase project URL.
- `SUPABASE_SECRET_KEY`: a server-side Supabase secret key. `SUPABASE_SERVICE_ROLE_KEY` is also supported for projects using the legacy key format.
- `SUPABASE_BUCKET_NAME`: the Storage bucket name; defaults to `buckettest`.

Do not commit credentials or tokens. Use a server-side key and keep it out of client applications.
Use [.env.example](./.env.example) as a template and put real values in `.env`; `.env` is ignored by Git.

## Run

```powershell
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --env-file .env
```

The interactive API documentation is at `http://127.0.0.1:8000/docs`.
If environment variables are already set in your shell, you can omit `--env-file .env`.

## Logs

Requests receive an `X-Request-ID` response header. The same ID is included in API, ELA processing, and Supabase upload logs to correlate each step. Logs include stage, status, output name, and duration, but omit uploaded filenames and signed URLs.

## Code layout

- `app/api.py`: HTTP routes, request validation, and error responses.
- `app/ela.py`: ELA calculation and generated image files.
- `app/ela_service.py`: temporary-file workflow connecting ELA and storage.
- `app/supabase_storage.py`: Supabase Storage uploads and public URLs.
- `app/supabase_client.py`: Supabase client initialization.
- `app/config.py` and `app/schemas.py`: shared settings and response models.
- `app/main.py`: FastAPI application setup.
- `main.py`: Uvicorn import entry point.

## Endpoint

`POST /ela/upload` accepts `multipart/form-data`:

- `image`: required JPEG, PNG, BMP, TIFF, or WebP file; maximum 10 MB.
- `quality`: optional JPEG recompression quality from 1 to 100 (default 90).
- `scale`: optional ELA amplification greater than 0 (default 15).

The JSON response includes ELA metrics, `noise_metrics` (`noise_rms`, based on a grayscale high-frequency residual), and `edge_metrics` (`edge_pixel_percentage`, based on Canny edge detection). Its `image_urls` map contains `original.png`, `ela_difference.png`, `ela_heatmap.png`, `ela_overlay.png`, `noise_map.png`, `edge_map.png`, and `comparison.png`. Noise and edge measures are image-analysis indicators, not standalone proof of tampering. The `url_expires_in_seconds` field is `null` because the URLs are public and do not expire.

`GET /health` is an unauthenticated health check.
