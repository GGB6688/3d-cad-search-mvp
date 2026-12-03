# Team & Developer Setup Guide (Windows / macOS / Linux)

## 1. Getting the Code & Prebuilt 561-Part Cache

This complete package already contains **all source code, documentation, evaluation assets, offline Three.js libraries, AND the prebuilt `data_cache/`** (561 indexed `.stp` parts, `.stl` 3D meshes, 4-view PNG thumbnails, and FAISS indexes).

- **Option A — Run directly from this unzipped folder (fastest, works for everyone)**:
  Unzip `3d-cad-search-mvp_完整版.zip` and `cd 3d-cad-search-mvp`. Everything (including `data_cache/`) is already in place.
- **Option B — Sync with GitHub (for developers who need `git pull` / `git push`)**:
  ```bash
  git clone https://github.com/GGB6688/3d-cad-search-mvp.git
  ```
  Then copy the `data_cache/` folder from the unzipped package into your cloned `3d-cad-search-mvp/` directory.

---

## 2. Install Dependencies & Launch

Requires **Python 3.10–3.12** (for Windows, download Python 3.12 from python.org and check `Add Python to PATH`).

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
# If using the 561-part cache without contour_v02 yet, build V0.2 contour cache once:
python -m search_engine.contour_reranker_v02 --cache-dir data_cache
python backend\app.py
```

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# If using the 561-part cache without contour_v02 yet, build V0.2 contour cache once:
python -m search_engine.contour_reranker_v02 --cache-dir data_cache
python backend/app.py
```

Open **`http://127.0.0.1:8000`** in your browser (or `http://<LAN-IP>:8000` on the same Wi-Fi). You can switch between **V0.2** (contour rerank) and **V0.1** (baseline) in the left sidebar.

> For building the 2,000-part `library` cache from Member 1's offline dataset ZIP (`data/subset_v2.0/`), see `docs/v02_integration.md` and pass `CAD_CACHE_DIR`. Alternatively, use `infra/environment.yml` with Conda/Miniforge or `infra/Dockerfile` for containerized deployment.

---

## 3. Common Development Commands

```bash
# Run end-to-end tests
python -m unittest discover -s tests -v

# Export standard top-50 evaluation CSV on the 50 benchmark queries
python search_engine/export_eval_csv.py

# Rebuild FAISS index from a local subset directory
python search_engine/indexer.py --d5-dir /path/to/subsets --workers 6
```

---

## 4. Git Workflow Rules

- **Never commit large binary datasets or secrets**: `.gitignore` excludes `.venv/`, `data_cache/`, `*.stp`, `*.faiss`, `*.npy`, and `.env`.
- Work on feature branches (`git checkout -b feat/your-module`) and open Pull Requests against `main`.
- Keep all cross-module JSON field names aligned with `docs/api_contract.md`.
