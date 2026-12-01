# 3D CAD Multi-Modal Similarity Search & B-Rep AI Engine

<p align="left">
  <b>English</b> | <a href="README_CN.md">简体中文</a>
</p>

<p align="left">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%20~%203.12-3776AB?logo=python&logoColor=white" />
  <img alt="OpenCASCADE" src="https://img.shields.io/badge/CAD%20Kernel-Open%20CASCADE%20(OCP)-00599C" />
  <img alt="FAISS" src="https://img.shields.io/badge/Vector%20Search-FAISS-0467DF" />
  <img alt="FastAPI" src="https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white" />
  <img alt="Three.js" src="https://img.shields.io/badge/3D%20Viewer-Three.js-000000?logo=threedotjs&logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green" />
</p>

An open-source, self-hosted **3D CAD Similarity Search & Geometric AI Platform** built on **Open CASCADE (`cadquery-ocp`)**, **FAISS**, **FastAPI**, and **Three.js**.

Designed for industrial STEP (`.stp` / `.step`) part libraries (scaling from hundreds to 100,000+ models) without relying on proprietary commercial CAD AI SDKs or non-commercial academic licenses.

---

## Key Features

- **Zero Proprietary SDK Dependency**: Natively parses B-Rep solids, faces, edges, and analytic surfaces (`PLANE`, `CYLINDER`, `CONE`, `TORUS`, `SPHERE`, `BSPLINE`) via open-source Open CASCADE.
- **Selectable Multi-Modal Retrieval**: Instead of black-box single-vector scoring, users can dynamically tune weights across three interpretable dimensions:
  - **Overall Geometry (`Shape`)**: Rotation- and scale-invariant 3D shape distributions (D2 pairwise distances, D1 radial distances, A3 triplet angles, PCA eigenvalues).
  - **Local Structure & Machining Features (`Feature`)**: B-Rep face-type count/area fractions, topology complexity, fillet torus counts, and inner cylindrical hole/radius distributions.
  - **Dimensions & Proportions (`Size`)**: Supports both **Scale-Invariant Proportion Matching** (for normalized CAD benchmarks) and **Strict Physical Dimension Filtering** (`±%` tolerance on principal-axis aligned OBB `[L, M, S]`).
- **Interactive 3D Comparison UI**: Zero-build web frontend (with bundled offline Three.js) supporting `.stp` drag-and-drop upload, dual side-by-side 3D orbiting viewports, multi-view engineering thumbnails, and quantified geometric diffs (`ΔL/M/S`, volume/area ratios, face/hole/fillet deltas).
- **Reproducible Evaluation Protocol**: Built-in stratified subset manifests, 4-level engineering substitutability grading (`L3`–`L0`), three-source pooling, and automated top-50 export (`nDCG@10` ready, zero self-leakage).
- **Pluggable AI Architecture**: Decoupled feature extraction and indexing pipelines ready to swap in self-supervised B-Rep contrastive embeddings, part classification, and manufacturing feature recognition (MFR) models.

---

## System Architecture

```text
                ┌────────────────────────────────────────────────────┐
                │            Web Frontend (Three.js + HTML5)         │
                │  Upload .stp │ Weight Sliders │ Side-by-Side 3D    │
                └─────────────────────────┬──────────────────────────┘
                                          │ REST / JSON
                ┌─────────────────────────▼──────────────────────────┐
                │              Backend API (FastAPI)                 │
                │   /api/search · /api/search_upload · /api/parts    │
                └──────────┬──────────────────────────────┬──────────┘
                           │                              │
        ┌──────────────────▼───────────────┐   ┌──────────▼──────────────────┐
        │     CAD Core (Open CASCADE)      │   │   Multi-Modal Search Engine │
        │  • OBB [L, M, S], Volume, Area   │   │  • FAISS Shape Index (72D)  │
        │  • Surface & Hole/Fillet Stats   │   │  • FAISS Feature Index (32D)│
        │  • STL Mesh & 4-View Thumbnails  │   │  • Size Filter & Diff Calc  │
        └──────────────────┬───────────────┘   └──────────▲──────────────────┘
                           │                              │
        ┌──────────────────▼──────────────────────────────┴──────────┐
        │         AI Models Layer (Phase 2/3 Pluggable Backbone)     │
        │   Contrastive B-Rep Embeddings │ Classifier │ Face MFR     │
        └────────────────────────────────────────────────────────────┘
```

---

## Repository Structure

```text
.
├── cad_core/               # Open CASCADE STEP parser, geometric descriptors, STL & thumbnail exporter
├── ai_models/              # Pluggable deep-learning B-Rep models (Contrastive, Classification, MFR)
├── search_engine/          # Batch FAISS indexer, multi-weight searcher, diff calculator, eval exporter
├── backend/                # FastAPI HTTP server & REST endpoints
├── frontend/               # Interactive 3D web interface with bundled offline Three.js vendor libs
├── eval/                   # Stratified subset manifests, 4-level evaluation protocol v0.1 & scripts
├── infra/                  # Cross-platform Conda environment & Docker deployment specs
├── docs/                   # Architecture, API contracts, 100k dataset specs & historical baseline archive
├── tests/                  # Automated end-to-end verification tests
├── requirements.txt        # Python dependencies
├── TEAM_SETUP.md           # Cross-platform developer setup guide (Windows / macOS / Linux)
└── LICENSE                 # MIT License
```

---

## Quick Start

### 1. Environment Setup

Requires **Python 3.10 – 3.12** (`cadquery-ocp` provides prebuilt wheels for Windows x64, macOS Apple Silicon/Intel, and Linux x64).

```bash
git clone https://github.com/GGB6688/3d-cad-search-mvp.git
cd 3d-cad-search-mvp

python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> Full Windows / macOS / Conda / Docker instructions are available in [TEAM_SETUP.md](TEAM_SETUP.md) and [infra/](infra/).

### 2. Prepare Data Cache (or Index Your Own STEP Library)

- **Option A — Use Prebuilt 561-Part Cache**: Extract the shared `data_cache/` archive (`index/`, `meshes/`, `thumbs/`) into the repository root.
- **Option B — Index a Local STEP Directory**:
  ```bash
  python search_engine/indexer.py --d5-dir /path/to/subsets --workers 6
  ```

### 3. Launch the 3D Search Web App

```bash
python backend/app.py --host 0.0.0.0 --port 8000
```

Open **`http://127.0.0.1:8000`** in your browser (or `http://<LAN-IP>:8000` from another device on the same network).

### 4. Run Verification & Evaluation Export

```bash
# Run automated end-to-end tests
python -m unittest discover -s tests -v

# Export top-50 rankings for the 50 benchmark queries (self-excluded)
python search_engine/export_eval_csv.py
```

---

## Current Benchmark Snapshot (561-Part Subset)

Evaluated on the stratified 561-part subset (`debug: 61`, `algo: 300`, `eval: 200`) with zero cross-subset overlap:

| Metric | Value | Notes |
| :--- | :--- | :--- |
| Parse & Index Success Rate | **561 / 561 (100%)** | 10.16s total on 6 CPU workers (with STL + 4-view PNGs) |
| Self-Check Top-1 (Sanity) | **50 / 50** | Pipeline integrity check only |
| Self-Leakage Count (Exclude-Self) | **0** | Verified across 50 benchmark queries |
| Mean Query Latency | **9.66 ms** | FAISS `IndexFlatIP` + multi-branch reranking |
| Coarse-Category Top-1 / Top-5 | **84.0% / 96.0%** | Coarse geometry reference; formal grading uses `nDCG@10` |

---

## Roadmap

- **Phase 1 (Completed — v0.1)**: Open CASCADE B-Rep/geometry pipeline, rotation-invariant shape & feature descriptors, persistent FAISS index, multi-weight 3D comparison web app, and reproducible evaluation protocol.
- **Phase 2 (In Progress)**:
  - Upgrade spatial alignment descriptors (PCA-aligned voxel & multi-view silhouettes).
  - Complete dual-annotator `nDCG@10` ground-truth benchmark on the 50 query parts.
  - Train self-supervised B-Rep contrastive learning encoder (`ai_models/contrastive/`) and part classifier (`ai_models/classification/`) on local subsets.
- **Phase 3 (Planned)**:
  - Distributed sharded feature extraction across the full 100,000 `.stp` repository (`99,801` validated parts).
  - GPU training of the 100k B-Rep embedding backbone and face-level MFR network (`ai_models/mfr/`).
  - Production deployment with enterprise part-number/ERP metadata integration.

---

## Documentation & Archive

- [System Architecture](docs/architecture.md)
- [API & Data Contract](docs/api_contract.md)
- [100k STEP Dataset Classification Specification](docs/data_specs/)
- [Evaluation Protocol & Subset Rules](eval/)
- [Historical Baseline Archive (BRepNet)](docs/archive/brepnet_baseline/)

---

## License

Released under the [MIT License](LICENSE). Note that archived third-party baseline scripts under `docs/archive/brepnet_baseline/` are retained solely for historical comparison and carry their original upstream notices.
