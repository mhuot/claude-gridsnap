#!/usr/bin/env python3
"""
Quick test script to verify the API is working
"""

import requests
import json
from pathlib import Path

API_BASE = "http://localhost:8000/api"

def test_health():
    """Test health endpoint"""
    response = requests.get(f"{API_BASE}/health/")
    print(f"Health check: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    return response.status_code == 200

def test_readiness():
    """Test readiness endpoint"""
    response = requests.get(f"{API_BASE}/health/ready")
    print(f"\nReadiness check: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    return response.status_code == 200

def test_upload():
    """Test image upload (requires a test image)"""
    # Check if test images exist
    test_image_path = Path("../testimages/IMG_7410.png")
    
    if not test_image_path.exists():
        print(f"\nTest image not found at {test_image_path}")
        return False
    
    with open(test_image_path, "rb") as f:
        files = {"file": ("test_tool.png", f, "image/png")}
        data = {
            "paper_size": "A4",
            "tool_name": "test_tool"
        }
        
        response = requests.post(f"{API_BASE}/upload/image", files=files, data=data)
        print(f"\nUpload test: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)}")
            return result.get("job_id")
        else:
            print(f"Error: {response.text}")
            return None

if __name__ == "__main__":
    print("Testing gridsnap API...")
    print("=" * 50)
    
    # Test health endpoints
    health_ok = test_health()
    ready_ok = test_readiness()
    
    if health_ok and ready_ok:
        print("\n✓ Health checks passed")
    else:
        print("\n✗ Health checks failed")
    
    # Test upload
    job_id = test_upload()
    if job_id:
        print(f"\n✓ Upload successful, job ID: {job_id}")
    else:
        print("\n✗ Upload failed")
    
    print("\n" + "=" * 50)
    print("API Docs available at: http://localhost:8000/api/docs")