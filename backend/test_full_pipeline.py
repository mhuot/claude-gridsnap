#!/usr/bin/env python3
"""
Full pipeline test script for gridsnap
Tests upload → process → download workflow
"""

import json
import time
from pathlib import Path

import requests

API_BASE = "http://localhost:8000/api"


def test_full_pipeline():
    """Test the complete image processing pipeline"""
    print("🧪 Testing Full Gridsnap Pipeline")
    print("=" * 50)

    # Test images
    test_images = [
        ("../testimages/IMG_7410.png", "IMG_7410"),
        ("../testimages/IMG_7410 2.png", "IMG_7410_2"),
    ]

    for image_path, tool_name in test_images:
        print(f"\n📸 Testing with image: {image_path}")
        
        # Check if image exists
        if not Path(image_path).exists():
            print(f"❌ Image not found: {image_path}")
            continue

        # Step 1: Upload image
        print("1️⃣ Uploading image...")
        job_id = upload_image(image_path, tool_name)
        if not job_id:
            continue

        # Step 2: Start processing
        print("2️⃣ Starting processing...")
        success = start_processing(job_id)
        if not success:
            continue

        # Step 3: Poll for completion
        print("3️⃣ Waiting for processing to complete...")
        stl_url, preview_url = poll_for_completion(job_id)
        if not stl_url:
            continue

        # Step 4: Download STL
        print("4️⃣ Downloading STL...")
        download_success = download_stl(job_id, f"{tool_name}.stl")
        if preview_url:
            print("5️⃣ Downloading Preview...")
            download_preview(job_id, f"{tool_name}.png")
        
        if download_success:
            print(f"✅ Pipeline completed successfully for {tool_name}!")
        else:
            print(f"❌ Download failed for {tool_name}")

        print("-" * 30)


def upload_image(image_path: str, tool_name: str) -> str:
    """Upload an image and return job ID"""
    try:
        with open(image_path, "rb") as f:
            files = {"file": (f"{tool_name}.png", f, "image/png")}
            data = {
                "paper_size": "A4",
                "tool_name": tool_name
            }
            
            response = requests.post(f"{API_BASE}/upload/image", files=files, data=data)
            
            if response.status_code == 200:
                result = response.json()
                job_id = result.get("job_id")
                print(f"   ✅ Upload successful, Job ID: {job_id}")
                return job_id
            else:
                print(f"   ❌ Upload failed: {response.status_code} - {response.text}")
                return None
                
    except Exception as e:
        print(f"   ❌ Upload error: {e}")
        return None


def start_processing(job_id: str) -> bool:
    """Start processing a job"""
    try:
        data = {
            "job_id": job_id,
            "pocket_depth_mm": 15.0,
            "offset_mm": 2.0,
            "add_finger_notches": True,
            "orientation": 0
        }
        
        response = requests.post(f"{API_BASE}/process/start", json=data)
        
        if response.status_code == 200:
            print(f"   ✅ Processing started")
            return True
        else:
            print(f"   ❌ Processing start failed: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"   ❌ Processing error: {e}")
        return False


def poll_for_completion(job_id: str, max_wait_time: int = 60):
    """Poll for job completion, return (stl_url, preview_url) if successful"""
    start_time = time.time()
    last_status = None
    
    while time.time() - start_time < max_wait_time:
        try:
            response = requests.get(f"{API_BASE}/process/status/{job_id}")
            
            if response.status_code == 200:
                result = response.json()
                status = result.get("status")
                message = result.get("message", "")
                
                if status != last_status:
                    print(f"   📊 Status: {status} - {message}")
                    last_status = status
                
                if status == "completed":
                    stl_url = result.get("stl_url")
                    preview_url = result.get("preview_url")
                    print(f"   ✅ Processing completed! STL: {stl_url} Preview: {preview_url}")
                    return stl_url, preview_url
                elif status == "failed":
                    error = result.get("error", "Unknown error")
                    print(f"   ❌ Processing failed: {error}")
                    return None, None
                    
            else:
                print(f"   ❌ Status check failed: {response.status_code}")
                return None, None
                
        except Exception as e:
            print(f"   ❌ Status check error: {e}")
            return None, None
            
        time.sleep(2)  # Wait 2 seconds before next check
    
    print(f"   ⏰ Timeout waiting for processing to complete")
    return None, None


def download_stl(job_id: str, filename: str) -> bool:
    """Download the STL file"""
    try:
        response = requests.get(f"{API_BASE}/process/download/{job_id}")
        
        if response.status_code == 200:
            output_path = Path("downloads") / filename
            output_path.parent.mkdir(exist_ok=True)
            
            with open(output_path, "wb") as f:
                f.write(response.content)
            
            file_size = len(response.content)
            print(f"   ✅ Downloaded: {output_path} ({file_size:,} bytes)")
            return True
        else:
            print(f"   ❌ Download failed: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"   ❌ Download error: {e}")
        return False


def download_preview(job_id: str, filename: str) -> bool:
    """Download the preview PNG if available"""
    try:
        response = requests.get(f"{API_BASE}/process/preview/{job_id}")
        if response.status_code == 200:
            output_path = Path("downloads") / filename
            output_path.parent.mkdir(exist_ok=True)
            with open(output_path, "wb") as f:
                f.write(response.content)
            size = len(response.content)
            print(f"   ✅ Preview downloaded: {output_path} ({size:,} bytes)")
            return True
        else:
            print(f"   ⚠️ Preview not available: {response.status_code}")
            return False
    except Exception as e:
        print(f"   ❌ Preview download error: {e}")
        return False


def check_api_health():
    """Check if API is running"""
    try:
        response = requests.get(f"{API_BASE}/health/", timeout=5)
        if response.status_code == 200:
            return True
        else:
            print(f"❌ API health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ API not accessible: {e}")
        print("💡 Make sure to start the backend with: ./start_local.sh")
        return False


if __name__ == "__main__":
    if check_api_health():
        print("✅ API is healthy, starting pipeline tests...")
        test_full_pipeline()
    else:
        print("❌ API is not available, cannot run tests")
        print("\nTo start the backend:")
        print("1. Start Redis: docker run -d -p 6379:6379 redis:7-alpine")
        print("2. Start Celery worker in one terminal: source venv/bin/activate && cd backend && celery -A tasks:celery_app worker --loglevel=info")
        print("3. Start API in another terminal: ./start_local.sh")
