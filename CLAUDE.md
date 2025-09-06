# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**gridsnap** is an open-source web application that generates Gridfinity-compatible 3D-printable bins from photos of tools placed on standard paper sizes. The app uses computer vision to detect tool outlines, scales them automatically based on paper reference (A4, Letter, or A3), and outputs ready-to-print STL files.

## Architecture

The application follows a modular architecture designed for future extensibility:

- **Frontend**: Web application (React or Svelte recommended)
- **Backend**: Cloud-based with queue processing for image uploads (Docker container or serverless)
- **Computer Vision Layer**: OpenCV for preprocessing, with optional SAM/YOLO for outline detection
- **STL Generation**: OpenSCAD/PyMesh/CGAL pipeline for generating 3D files

## Processing Flow

1. User uploads photo of tools on white paper
2. Backend detects paper boundaries and corrects perspective
3. Tool outline extracted and scaled relative to paper dimensions
4. User can tweak parameters (offset, depth, finger notches)
5. STL generated server-side and returned for download

## Key Technical Requirements

- Support photos up to 10MB
- Processing time target: ≤15 seconds per image
- Output format: `bin_{gridX}x{gridY}_h{units}_{toolname}.stl`
- Gridfinity height units: 7mm increments
- No user authentication or data storage (anonymous usage)
- Temporary files purged after processing

## Development Commands

Since this is a new project, standard npm commands will be used once the project is set up:

```bash
# Install dependencies (once package.json is populated)
npm install

# Run development server
npm run dev

# Build for production
npm run build

# Run tests
npm test

# Lint code
npm run lint
```

## Important Constraints

- V1 supports only A4, Letter, and A3 paper sizes
- V1 exports STL format only
- 2D canvas editing with basic parameters (depth, offset, finger notches)
- Must run in Chrome, Firefox, Safari, and Edge
- Apache 2.0 license
- Designed for self-hosting (Docker image to be provided)

## Security & Privacy

- No user authentication required
- No personal data stored
- Temporary file storage only during processing
- All uploads purged after STL generation