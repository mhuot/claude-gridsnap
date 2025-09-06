# Product Requirements Document (PRD)  
**Project Name:** gridsnap  
**License:** Apache 2.0  
**Type:** Open-source Web Application  
**Version:** v1.0  

---

## 1. Overview

**gridsnap** is a free, open-source web app that generates **Gridfinity-compatible bins** from photos of tools placed on standard paper sizes. It uses open-source computer vision to detect the outline of tools, scales them automatically, and outputs **ready-to-print STL files**.  

The app emphasizes **simplicity**, **anonymity**, and **modularity** to encourage adoption and self-hosting by the maker/3D printing community.

---

## 2. Goals & Non-Goals

### Goals
- Provide a **photo → STL workflow** with minimal user steps.  
- Support **A4, Letter, and A3** paper for reference scaling.  
- Generate **print-ready STL** files conforming to Gridfinity standards.  
- Include **basic tweaking tools** (orientation, offset, depth, finger notches).  
- Be **open-source and anonymous**: no accounts, no tracking.  
- Architect the system so **future AI models** and output formats can be swapped in easily.

### Non-Goals (for v1)
- No community-contributed output templates.  
- No 3D/zoom preview (planned for v2).  
- No multi-color bin features (planned for v2).  
- No user accounts or project storage.  

---

## 3. User Stories & Acceptance Criteria

### User Story 1: Upload & Scale
**As a user**, I want to upload a photo of my tools on a white sheet of paper, so that gridsnap can automatically detect the outline and scale it.  

**Acceptance Criteria:**  
- Supports A4, Letter, and A3 paper as reference.  
- App detects and corrects paper perspective.  
- User can confirm paper size manually if auto-detected incorrectly.  
- Scaling is applied based on paper dimensions.  

---

### User Story 2: Outline Detection
**As a user**, I want the system to detect the outline of my tool, so I don’t need CAD skills.  

**Acceptance Criteria:**  
- CV model extracts tool shape from photo (using OpenCV/SAM/YOLO).  
- Works for simple and complex shapes.  
- User can refine outline via manual tweak points.  

---

### User Story 3: Bin Configuration
**As a user**, I want to configure how the bin is generated so it fits my needs.  

**Acceptance Criteria:**  
- Options: pocket depth (mm), offset distance, orientation.  
- Finger notch option available in v1.  
- Depth is converted into Gridfinity height units (7mm increments).  

---

### User Story 4: Preview & Download
**As a user**, I want to preview my bin design and download it for 3D printing.  

**Acceptance Criteria:**  
- 2D preview shows bin outline and notch placements.  
- Preview updates in real time with parameter changes.  
- Output is an STL file with embedded metadata in filename:  
  - Format: `bin_{gridX}x{gridY}_h{units}_{toolname}.stl`  
- STL is print-ready (walls, base, notches included).  

---

## 4. Technical Requirements

### Architecture
- **Frontend:** Web app (React or Svelte recommended).  
- **Backend:** Cloud-based, queue processing for uploads (Docker container or serverless).  
- **CV Layer:** OpenCV for preprocessing, optional SAM/YOLO for outline detection.  
- **File Export:** OpenSCAD/PyMesh/CGAL pipeline for generating STL.  

### Processing Flow
1. User uploads photo.  
2. Backend detects paper → corrects perspective.  
3. Tool outline detected → scaled relative to paper.  
4. User tweaks in frontend (offset, depth, notches).  
5. STL generated server-side → returned for download.  

### Performance
- Photos <10MB supported.  
- Processing time target: ≤15 seconds per image.  
- Queued architecture to handle concurrent uploads.  

---

## 5. Constraints
- v1 supports only A4, Letter, and A3 paper.  
- v1 exports STL only.  
- Editing limited to 2D canvas, finger notches, depth, offset.  
- Must run in major browsers (Chrome, Firefox, Safari, Edge).  

---

## 6. Security & Privacy
- No user authentication required.  
- No personal data stored.  
- Temporary file storage purged after processing.  
- Encourage **self-hosting** (Docker image provided).  

---

## 7. Future Enhancements (v2+)
- 3D preview with zoom/rotation.  
- Multi-color bin generation.  
- Text embossing & accessory cutouts.  
- STEP/DXF/SVG export.  
- Expanded scaling objects (credit cards, coins, rulers).  
- Optional user accounts to save projects.  

---

## 8. Open-Source Practices
- License: Apache 2.0.  
- Disclaimers: Not affiliated with TooltraceAI or Gridfinity.  
- Example repo content:  
  - Sample photo + STL workflow.  
  - Dockerfile for self-hosting.  
  - API documentation.  
  - Contributing guidelines.  

