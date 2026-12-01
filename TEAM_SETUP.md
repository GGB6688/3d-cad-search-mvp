# Team & Developer Setup Guide (Windows / macOS / Linux)

## 1. Getting the Code & Prebuilt Data Cache

1. Clone the repository:
   ```bash
   git clone https://github.com/GGB6688/3d-cad-search-mvp.git
   cd 3d-cad-search-mvp
   ```
2. Extract the shared prebuilt `data_cache/` bundle (`mvp_app_data_cache_561.zip`) into the repository root so the layout is:
   ```text
   3d-cad-search-mvp/
   ├── backend/
   ├── cad_core/
   ├── frontend/
   ├── search_engine/
   ├── ai_models/
   ├── eval/
   └── data_cache/     <-- prebuilt index/, meshes/, thumbs/, eval_exports/
   ```

---

## 2. Install Dependencies & Launch

Requires **Python 3.10–3.12** (for Windows, download Python 3.12 from python.org and check `Add Python to PATH`).

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python backend\app.py
```

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python backend/app.py
```

Open **`http://127.0.0.1:8000`** in your browser (or `http://<LAN-IP>:8000` on the same Wi-Fi).

> Alternatively, use `infra/environment.yml` with Conda/Miniforge or `infra/Dockerfile` for containerized deployment.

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
