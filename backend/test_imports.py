#!/usr/bin/env python3
"""
Test imports to make sure all modules can be loaded
"""

print("Testing imports...")

try:
    print("✅ Testing config...")
    from config import settings
    
    print("✅ Testing models...")
    from models.image import PaperSize, ProcessingStatus
    
    print("✅ Testing vision services...")
    from services.vision.paper_detector import PaperDetector
    from services.vision.tool_extractor import ToolExtractor
    
    print("✅ Testing STL generator...")
    from services.stl_generator.gridfinity_bin import GridfinityBinGenerator
    
    print("✅ Testing tasks...")
    from tasks import process_image, celery_app
    
    print("✅ Testing FastAPI app...")
    from main import app
    
    print("\n🎉 All imports successful!")
    print(f"📁 Upload directory: {settings.temp_upload_dir}")
    print(f"🔗 Redis URL: {settings.redis_url}")
    
except ImportError as e:
    print(f"❌ Import error: {e}")
    import traceback
    traceback.print_exc()
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()