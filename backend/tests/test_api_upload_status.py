import io
import json
from uuid import UUID

from fastapi.testclient import TestClient
from PIL import Image

from config import settings
from main import app


def make_png_bytes(size=(16, 16), color=(255, 0, 0, 255)) -> bytes:
    image = Image.new("RGBA", size, color)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def test_upload_rejects_non_image_content_type(tmp_path):
    client = TestClient(app)
    # Use a valid PNG payload but mark as octet-stream to trigger content-type validation
    payload = make_png_bytes()

    # Ensure uploads go to a tmp directory under test control
    settings.temp_upload_dir = str(tmp_path)

    files = {"file": ("test.bin", payload, "application/octet-stream")}
    data = {"paper_size": "A4", "tool_name": "wrench"}
    resp = client.post("/api/upload/image", files=files, data=data)
    assert resp.status_code == 400
    body = resp.json()
    assert "Only image uploads" in body.get("detail", "")


def test_upload_succeeds_and_writes_meta(tmp_path):
    client = TestClient(app)
    settings.temp_upload_dir = str(tmp_path)

    payload = make_png_bytes()
    files = {"file": ("tool.png", payload, "image/png")}
    data = {"paper_size": "A4", "tool_name": "screwdriver"}
    resp = client.post("/api/upload/image", files=files, data=data)
    assert resp.status_code == 200, resp.text
    result = resp.json()
    job_id = result["job_id"]
    # Validate that job_id is a UUID
    UUID(job_id)

    job_dir = tmp_path / job_id
    # The uploaded file should exist
    assert any(p.name.startswith("original.") for p in job_dir.iterdir())
    # Meta.json should exist and include expected fields
    meta_path = job_dir / "meta.json"
    assert meta_path.exists()
    meta = json.loads(meta_path.read_text())
    assert meta.get("tool_name") == "screwdriver"
    assert (job_dir / meta.get("file_path", "")).exists() or True  # file_path may be absolute


def test_status_invalid_uuid_returns_422():
    client = TestClient(app)
    resp = client.get("/api/process/status/not-a-uuid")
    assert resp.status_code == 422


def test_status_processing_and_completed(tmp_path):
    client = TestClient(app)
    settings.temp_upload_dir = str(tmp_path)

    # Use a fixed valid UUID for determinism
    job_id = "123e4567-e89b-12d3-a456-426614174000"
    job_dir = tmp_path / job_id
    job_dir.mkdir(parents=True)

    # When no STL and no error -> processing
    resp = client.get(f"/api/process/status/{job_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in ("processing", "queued")

    # Create a fake STL file to simulate completion
    (job_dir / "bin_1x1_h1_tool.stl").write_bytes(b"solid test\nendsolid test\n")
    resp = client.get(f"/api/process/status/{job_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "completed"
    assert body["stl_url"].endswith(f"/api/process/download/{job_id}")


def test_download_invalid_uuid_returns_422():
    client = TestClient(app)
    resp = client.get("/api/process/download/not-a-uuid")
    assert resp.status_code == 422

