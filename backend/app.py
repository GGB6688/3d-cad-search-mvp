"""FastAPI server for the 3D CAD Multi-Modal Similarity Search MVP."""

from __future__ import annotations

import os
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")

import shutil
import sys
import uuid
from contextlib import asynccontextmanager
from collections import Counter
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MVP_ROOT = Path(__file__).resolve().parents[1]
if str(MVP_ROOT) not in sys.path:
    sys.path.insert(0, str(MVP_ROOT))

from cad_core.step_analyzer import analyze_step_file
from search_engine.searcher import CADMultiModalSearcher
from search_engine.contour_reranker_v02 import ContourCache


CACHE_DIR = Path(os.environ.get("CAD_CACHE_DIR", str(MVP_ROOT / "data_cache"))).resolve()
UPLOAD_DIR = CACHE_DIR / "uploads"
FRONTEND_DIR = MVP_ROOT / "frontend"
VENDOR_DIR = FRONTEND_DIR / "vendor"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
VENDOR_DIR.mkdir(parents=True, exist_ok=True)

@asynccontextmanager
async def lifespan(app):
    # Preload once before accepting requests; allow startup even if contour_v02 is missing
    # so V0.1 remains usable while V0.2 explicitly returns HTTP 503 until cache is built.
    try:
        searcher = get_searcher()
        searcher.contours = ContourCache(CACHE_DIR, searcher.metas)
    except (HTTPException, FileNotFoundError, ValueError) as exc:
        print(f"[警告] 未预加载 V0.2 轮廓缓存（V0.1 仍可使用，V0.2 将提示构建缓存）: {exc}")
    yield


app = FastAPI(title="三维 CAD 多模态智能检索平台 MVP", version="0.2.0", lifespan=lifespan)
app.mount("/api/cache", StaticFiles(directory=str(CACHE_DIR)), name="cache")
app.mount("/vendor", StaticFiles(directory=str(VENDOR_DIR)), name="vendor")

_SEARCHER: CADMultiModalSearcher | None = None


def run_search(searcher, **kwargs):
    try:
        return searcher.search(**kwargs)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=503,
            detail="请先构建有效轮廓缓存: " + str(exc)) from exc


def get_searcher() -> CADMultiModalSearcher:
    global _SEARCHER
    if _SEARCHER is None:
        if not (CACHE_DIR / "index" / "shape.faiss").exists():
            raise HTTPException(
                status_code=503,
                detail="索引尚未构建，请先运行 indexer.py 生成 FAISS 索引。",
            )
        _SEARCHER = CADMultiModalSearcher(CACHE_DIR)
    return _SEARCHER


class SearchRequest(BaseModel):
    query_part_id: str
    w_shape: float = 0.5
    w_feature: float = 0.3
    w_size: float = 0.2
    size_mode: str = "scale_invariant"
    size_tolerance_pct: float | None = None
    exclude_self: bool = True
    category_filter: str | None = None
    subset_filter: str | None = None
    top_k: int = 12
    version: Literal["v01", "v02"] = "v02"


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/stats")
def stats() -> dict[str, Any]:
    searcher = get_searcher()
    cat_counts = Counter(m["category"] for m in searcher.metas)
    subset_counts = Counter(m["subset_cn"] for m in searcher.metas)
    eval_50_count = sum(1 for m in searcher.metas if m.get("is_eval_50"))
    return {
        "build_stats": searcher.build_stats,
        "total_indexed": len(searcher.metas),
        "category_counts": dict(cat_counts),
        "subset_counts": dict(subset_counts),
        "eval_50_count": eval_50_count,
    }


@app.get("/api/parts")
def list_parts(
    subset: str | None = None,
    category: str | None = None,
    q: str | None = None,
    only_eval_50: bool = False,
    limit: int = 120,
) -> dict[str, Any]:
    searcher = get_searcher()
    rows = searcher.list_parts(
        subset=subset or None,
        category=category or None,
        query=q,
        only_eval_50=only_eval_50,
        limit=limit,
    )
    return {
        "count": len(rows),
        "items": [
            {
                "part_id": m["part_id"],
                "file_name": m["file_name"],
                "category": m["category"],
                "subset": m["subset"],
                "subset_cn": m["subset_cn"],
                "is_eval_50": bool(m.get("is_eval_50")),
                "obb_dims": m["obb_dims"],
                "face_count": m["face_count"],
                "mesh_url": f"/api/cache/{m['mesh_rel']}" if m.get("mesh_rel") else "",
                "thumb_url": f"/api/cache/{m['thumb_rel']}" if m.get("thumb_rel") else "",
            }
            for m in rows
        ],
    }


@app.post("/api/search")
def search_by_id(req: SearchRequest) -> dict[str, Any]:
    searcher = get_searcher()
    try:
        resp = run_search(searcher,
            query_part_id=req.query_part_id,
            w_shape=req.w_shape,
            w_feature=req.w_feature,
            w_size=req.w_size,
            size_mode=req.size_mode,
            size_tolerance_pct=req.size_tolerance_pct,
            exclude_self=req.exclude_self,
            category_filter=req.category_filter or None,
            subset_filter=req.subset_filter or None,
            top_k=req.top_k,
            version=req.version,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="请先构建有效轮廓缓存: " + str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    q_meta = resp["query_summary"]
    q_meta["mesh_url"] = f"/api/cache/{q_meta['mesh_rel']}" if q_meta.get("mesh_rel") else ""
    q_meta["thumb_url"] = f"/api/cache/{q_meta['thumb_rel']}" if q_meta.get("thumb_rel") else ""
    return resp


@app.post("/api/search_upload")
def search_by_upload(
    file: Annotated[UploadFile, File(...)],
    w_shape: Annotated[float, Form()] = 0.5,
    w_feature: Annotated[float, Form()] = 0.3,
    w_size: Annotated[float, Form()] = 0.2,
    size_mode: Annotated[str, Form()] = "scale_invariant",
    size_tolerance_pct: Annotated[float | None, Form()] = None,
    category_filter: Annotated[str | None, Form()] = None,
    subset_filter: Annotated[str | None, Form()] = None,
    top_k: Annotated[int, Form()] = 12,
    version: Annotated[Literal["v01", "v02"], Form()] = "v02",
) -> dict[str, Any]:
    searcher = get_searcher()
    suffix = Path(file.filename or "upload.stp").suffix.lower()
    if suffix not in {".stp", ".step"}:
        raise HTTPException(status_code=400, detail="请上传 .stp 或 .step 格式的三维零件文件")

    uid = uuid.uuid4().hex[:10]
    step_tmp = UPLOAD_DIR / f"query_{uid}{suffix}"
    mesh_out = UPLOAD_DIR / f"query_{uid}.stl"
    with step_tmp.open("wb") as buf:
        shutil.copyfileobj(file.file, buf)

    analysis = analyze_step_file(
        step_path=step_tmp,
        part_id=f"UPLOAD_{Path(file.filename or uid).stem}",
        mesh_out_path=mesh_out,
        thumb_out_path=None,
    )
    if analysis.status != "ok":
        raise HTTPException(status_code=422, detail=f"STEP 文件解析失败: {analysis.error}")

    resp = run_search(searcher,
        query_analysis=analysis,
        w_shape=w_shape,
        w_feature=w_feature,
        w_size=w_size,
        size_mode=size_mode,
        size_tolerance_pct=size_tolerance_pct,
        exclude_self=False,
        category_filter=category_filter or None,
        subset_filter=subset_filter or None,
        top_k=top_k,
        version=version,
    )
    resp["query_summary"]["mesh_url"] = f"/api/cache/uploads/query_{uid}.stl"
    return resp


if __name__ == "__main__":
    import argparse
    import socket
    import uvicorn

    parser = argparse.ArgumentParser(description="Run 3D CAD similarity search server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default 0.0.0.0 for LAN sharing)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    print(f"\n[启动成功] 本机访问: http://127.0.0.1:{args.port}")
    try:
        lan_ip = socket.gethostbyname(socket.gethostname())
        if lan_ip and not lan_ip.startswith("127."):
            print(f"[局域网访问] 同 Wi-Fi 队友可访问: http://{lan_ip}:{args.port}\n")
    except Exception:
        pass

    uvicorn.run(app, host=args.host, port=args.port)
