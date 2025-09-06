#!/bin/bash

# Script to start gridsnap backend locally for testing

echo "Starting gridsnap backend locally with production-ready SSL..."
echo "Using Python 3.11 with OpenSSL 3.5.2"
echo "Make sure Redis is running separately: docker run -p 6379:6379 redis:7-alpine"

# Activate venv and start the backend
source venv/bin/activate
cd backend

# Set environment variables for local development
export DEBUG=True
export REDIS_URL=redis://localhost:6379/0
export CORS_ORIGINS=http://localhost:3000,http://localhost:5173

# Start the FastAPI server
python main.py