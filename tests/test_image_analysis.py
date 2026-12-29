from io import BytesIO
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from fastapi.testclient import TestClient

from app.config import ANALYSIS_OUTPUT_FILES
from app.ela import perform_ela
from app import api
from app.main import app


class ImageAnalysisTests(unittest.TestCase):
    def test_noise_and_edge_metrics_and_visualizations_are_generated(self) -> None:
        image = np.zeros((64, 64, 3), dtype=np.uint8)
        image[16:48, 16:48] = 255

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            input_path = root / "input.png"
            output_dir = root / "output"
            Image.fromarray(image).save(input_path)

            ela_metrics, noise_metrics, edge_metrics = perform_ela(
                image_path=input_path,
                output_dir=output_dir,
            )

            self.assertGreaterEqual(ela_metrics["mean_error"], 0)
            self.assertGreater(noise_metrics["noise_rms"], 0)
            self.assertGreater(edge_metrics["edge_pixel_percentage"], 0)
            self.assertTrue(
                all((output_dir / name).is_file() for name in ANALYSIS_OUTPUT_FILES)
            )

    def test_upload_api_returns_noise_and_edge_analysis(self) -> None:
        image_buffer = BytesIO()
        Image.new("RGB", (64, 64), "white").save(image_buffer, format="PNG")

        class FakeBucket:
            def upload(self, path, file, file_options):
                file.read()

            def get_public_url(self, path):
                return f"https://example.test/{path}"

        app.dependency_overrides[api.supabase_bucket_dependency] = FakeBucket
        try:
            with TestClient(app) as client:
                response = client.post(
                    "/ela/upload",
                    files={
                        "image": (
                            "test.png",
                            image_buffer.getvalue(),
                            "image/png",
                        )
                    },
                )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertIn("noise_rms", result["noise_metrics"])
        self.assertIn("edge_pixel_percentage", result["edge_metrics"])
        self.assertTrue(
            all(name in result["image_urls"] for name in ANALYSIS_OUTPUT_FILES)
        )
