# Gridsnap Backend

FastAPI backend for generating Gridfinity-compatible 3D bins from tool photos.

## Quick Start

### Using Docker (Recommended)

```bash
# From the project root directory
docker-compose up

# API will be available at http://localhost:8000
# API docs at http://localhost:8000/api/docs
```

### Local Development

```bash
# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment variables
cp .env.example .env

# Run the application
python main.py
```

## API Endpoints

- `GET /api/health/` - Health check
- `GET /api/health/ready` - Readiness check
- `POST /api/upload/image` - Upload tool image
- `POST /api/process/start` - Start STL generation
- `GET /api/process/status/{job_id}` - Check processing status
- `GET /api/process/download/{job_id}` - Download generated STL

## Testing

```bash
# Run the test script
python test_api.py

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

## Development Notes

- Code is formatted with Black (line length: 88)
- Type hints are used throughout
- Follow PEP 8 style guidelines
- All new code should include docstrings