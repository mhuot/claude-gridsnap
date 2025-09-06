# Gridsnap Frontend

Minimal React + Vite UI for the Gridsnap backend.

## Dev Setup

```
cd frontend
npm install
# or: pnpm install / yarn

# Run dev server (proxies /api to backend)
VITE_BACKEND_URL=http://localhost:8000 npm run dev
# Open http://localhost:5173
```

- By default, the Vite dev server proxies `/api` to `http://localhost:8000`.
- You can set `VITE_BACKEND_URL` to an alternate backend URL.

## Features

- Upload image (JPG/PNG) with paper size + tool name
- Start processing with depth/offset/notches
- Live status polling with progress
- Preview PNG rendering
- STL download when complete
- Debug image thumbnails (in backend debug mode)

## Build

```
npm run build
npm run preview
```

This produces a static build in `dist/`.

## Notes

- Ensure backend and Celery worker are running.
- Readiness check: `GET /api/health/ready` should be ready.
- For local dev: `VITE_BACKEND_URL=http://localhost:8000`.
