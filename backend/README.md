# Gridsnap Backend

FastAPI backend for generating Gridfinity-compatible 3D bins from tool photos.

## How It Works

1. **Upload Photo** - User uploads image of tools placed on paper (A4, Letter, or A3)
2. **Paper Detection** - Computer vision detects paper boundaries and corrects perspective
3. **Tool Extraction** - Extracts tool outlines from the corrected image
4. **Scaling** - Converts pixel measurements to real-world millimeters using paper as reference
5. **STL Generation** - Creates 3D-printable Gridfinity bin with custom tool pocket
6. **Download** - User downloads ready-to-print STL file

**Output format:** `bin_{gridX}x{gridY}_h{units}_{toolname}.stl`

## Quick Start

### Using Docker (Recommended)

```bash
# From the project root directory
docker-compose up

# API will be available at http://localhost:8000
# API docs at http://localhost:8000/api/docs
```

### Local Development

**Prerequisites:**
- Python 3.11+ (see SSL section below for proper setup)
- Redis server

```bash
# From project root directory, create and activate virtual environment
cd ..  # if you're in backend/ directory
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install backend dependencies
pip install -r backend/requirements.txt

# Copy environment variables
cp backend/.env.example backend/.env

# Start Redis (in separate terminal)
docker run -d -p 6379:6379 --name gridsnap-redis redis:7-alpine

# Start Celery worker (Terminal 1)
cd backend
celery -A tasks:celery_app worker --loglevel=info

# Run the FastAPI application (Terminal 2)
cd backend
python main.py
# Or use the convenience script: ./start_local.sh
```

## API Endpoints

- `GET /api/health/` - Health check
- `GET /api/health/ready` - Readiness check
- `POST /api/upload/image` - Upload tool image (PNG/JPG, max 10MB)
- `POST /api/process/start` - Start STL generation with parameters
- `GET /api/process/status/{job_id}` - Check processing status
- `GET /api/process/download/{job_id}` - Download generated STL
- `GET /api/process/preview/{job_id}` - Download 2D preview PNG

### Boolean Engine Options

This project uses 3D boolean operations to subtract the tool pocket from the base bin. Two engine options are commonly used:

- manifold (default): uses the `manifold3d` Python package under the hood; fast and Apple Silicon friendly.
- OpenSCAD (`scad`): uses the OpenSCAD CLI. Requires a system install of `openscad`.

Configure the engine by setting the environment variable to either `manifold` (default) or `scad`:

```bash
export MESH_BOOLEAN_ENGINE=manifold  # or: scad
```

After installing or changing engines, restart the Celery worker so it picks up the change.

Readiness endpoint `/api/health/ready` reports `boolean_engine: true` when correctly configured.

**Interactive API docs available at:** http://localhost:8000/api/docs

### Example Workflow

```bash
# 1. Upload image
curl -X POST -F "file=@tool.jpg" -F "paper_size=A4" -F "tool_name=screwdriver" \
  http://localhost:8000/api/upload/image
# Returns: {"job_id": "uuid", "status": "uploaded"}

# 2. Start processing
curl -X POST -H "Content-Type: application/json" \
  -d '{"job_id": "uuid", "pocket_depth_mm": 15, "offset_mm": 2, "add_finger_notches": true}' \
  http://localhost:8000/api/process/start

# 3. Check status
curl http://localhost:8000/api/process/status/uuid
# Returns when complete: {"status": "completed", "stl_url": "/api/process/download/uuid", "preview_url": "/api/process/preview/uuid"}

# 4. Download STL
curl -O http://localhost:8000/api/process/download/uuid

# 5. (Optional) Download 2D preview
curl -o preview.png http://localhost:8000/api/process/preview/uuid

```

### Troubleshooting Boolean Engine

- If processing fails with a boolean error:
  - For `manifold3d`: ensure it’s installed in the same venv as the Celery worker (`pip install manifold3d`) and restart the worker.
  - For `scad`: ensure OpenSCAD is installed and `openscad` is in PATH; restart the worker.
  - Check readiness: `curl http://localhost:8000/api/health/ready` should show `"boolean_engine": true`.
```

## Testing

### Test Scripts

- **`test_imports.py`** - Verify all modules import correctly (debugging tool)
- **`test_api.py`** - Basic API health checks and single upload test
- **`test_full_pipeline.py`** - Complete workflow: upload → process → download

### Quick API Test

```bash
source venv/bin/activate
cd backend
python test_api.py
```

### Full Pipeline Test

**Prerequisites:** Redis + Celery worker + API server all running

```bash
# 1. Start Redis
docker run -d -p 6379:6379 --name gridsnap-redis redis:7-alpine

# 2. Start Celery worker (Terminal 1)
source venv/bin/activate
cd backend
celery -A tasks:celery_app worker --loglevel=info

# 3. Start API server (Terminal 2)
./start_local.sh

# 4. Run full pipeline test (Terminal 3)
source venv/bin/activate
cd backend
python test_full_pipeline.py
```

**Expected output:**
```
🧪 Testing Full Gridsnap Pipeline
📸 Testing with image: ../testimages/IMG_7410.png
1️⃣ Uploading image... ✅ Upload successful
2️⃣ Starting processing... ✅ Processing started  
3️⃣ Waiting for processing... ✅ Processing completed!
4️⃣ Downloading STL... ✅ Downloaded: downloads/IMG_7410.stl
✅ Pipeline completed successfully!
```

### Troubleshooting Tests

- **Connection refused**: Ensure Redis, API, and Celery are all running
- **Import errors**: Run `python test_imports.py` to debug
- **Processing failures**: Check Celery worker logs for computer vision errors
- **SSL warnings**: Follow the SSL setup section above

### Unit Tests

```bash
# Run unit tests (when implemented)
pytest
```

## Architecture

```
backend/
├── api/              # API endpoints
│   ├── health.py     # Health checks
│   ├── upload.py     # File upload handling
│   └── process.py    # Processing endpoints
├── services/         # Core services
│   ├── vision/       # Computer vision (OpenCV)
│   │   ├── paper_detector.py
│   │   └── tool_extractor.py
│   └── stl_generator/  # STL generation
│       └── gridfinity_bin.py
├── models/           # Data models
├── utils/            # Utility functions
├── tasks.py          # Celery background tasks
├── config.py         # Configuration
└── main.py           # FastAPI application
```

## Environment Variables

See `.env.example` for all configuration options.

Key settings:
- `MAX_UPLOAD_SIZE_MB` - Maximum file upload size (default: 10)
- `PROCESSING_TIMEOUT_SECONDS` - Processing timeout (default: 15)
- `REDIS_URL` - Redis connection for Celery

## SSL/TLS Configuration for Production

If you encounter SSL warnings like `NotOpenSSLWarning: urllib3 v2 only supports OpenSSL 1.1.1+`, this indicates your Python was compiled with an older SSL library. For production deployment, proper SSL is critical.

### macOS Users

#### Symptoms:
- SSL warnings mentioning LibreSSL instead of OpenSSL
- `urllib3 v2 only supports OpenSSL 1.1.1+` warnings
- Potential security vulnerabilities for public endpoints

#### Solution:
```bash
# Install OpenSSL via Homebrew
brew install openssl@3

# Install Python with proper OpenSSL support
brew install python@3.11

# Create new virtual environment with Homebrew Python
mv venv venv_backup  # backup existing venv
/opt/homebrew/bin/python3.11 -m venv venv

# Activate and install dependencies
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

#### Verification:
```bash
source venv/bin/activate
python -c "import ssl; print('SSL Version:', ssl.OPENSSL_VERSION)"
# Should show: SSL Version: OpenSSL 3.x.x (not LibreSSL)
```

### Linux Users

Most Linux distributions use OpenSSL by default, but if you encounter issues:

```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install libssl-dev python3-dev

# RHEL/CentOS/Fedora
sudo yum install openssl-devel python3-devel
# or: sudo dnf install openssl-devel python3-devel

# Recreate virtual environment
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Windows Users

Use the official Python installer from python.org, which includes proper OpenSSL support.

### Docker Alternative

If local SSL setup is problematic, use Docker exclusively:

```bash
# All SSL dependencies are handled in the container
docker-compose up
```

## Production Deployment

### Docker (Recommended)

```bash
# Build and deploy with Docker Compose
docker-compose -f docker-compose.prod.yml up -d

# Or build individual images
docker build -t gridsnap-backend ./backend
docker run -d -p 8000:8000 --env-file .env gridsnap-backend
```

### Environment Variables for Production

```bash
DEBUG=False
MAX_UPLOAD_SIZE_MB=10
PROCESSING_TIMEOUT_SECONDS=30
CORS_ORIGINS=https://yourdomain.com
REDIS_URL=redis://your-redis-server:6379/0
```

## Troubleshooting

### Common Issues

**"Connection refused" errors:**
- Ensure Redis is running: `docker ps | grep redis`
- Check if API is running: `curl http://localhost:8000/api/health/`

**Processing failures:**
- Check Celery worker logs for computer vision errors
- Verify image quality (clear paper boundaries, good lighting)
- Ensure paper size matches actual paper used

**Import/dependency errors:**
```bash
cd backend
python test_imports.py  # Debug import issues
pip install -r requirements.txt  # Reinstall dependencies
```

**SSL/TLS warnings:**
- Follow the SSL configuration section above
- Use Docker if local SSL setup is problematic

**File upload issues:**
- Check file size (max 10MB)
- Supported formats: JPG, JPEG, PNG
- Verify CORS settings for web uploads

## Development Notes

- Code is formatted with Black (line length: 88)
- Type hints are used throughout
- Follow PEP 8 style guidelines
- All new code should include docstrings

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Follow the SSL setup guide for proper development environment
4. Run tests: `python test_full_pipeline.py`
5. Ensure code formatting: `black .` and `pylint .`
6. Commit changes: `git commit -m 'Add amazing feature'`
7. Push to branch: `git push origin feature/amazing-feature`
8. Open a Pull Request

## License

This project is licensed under the Apache License 2.0 - see the [LICENSE](../LICENSE) file for details.
