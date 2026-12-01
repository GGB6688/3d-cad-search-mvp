"""Batch STEP processor and FAISS index builder for ⑤子集构建_交付."""

from __future__ import annotations

import os
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import faiss
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MVP_ROOT = Path(__file__).resolve().parents[1]
if str(MVP_ROOT) not in sys.path:
    sys.path.insert(0, str(MVP_ROOT))

from cad_core.step_analyzer import analyze_step_file


SUBSETS = [
    ("debug", "调试"),
    ("algo", "算法实验"),
    ("eval", "评测"),
]


def _load_eval_50_set(eval_csv: Path) -> set[str]:
    if not eval_csv.exists():
        return set()
    with eval_csv.open(encoding="utf-8-sig", newline="") as f:
        return {Path(row["file"]).stem for row in csv.DictReader(f)}


def _collect_subset_items(d5_dir: Path, eval_50: set[str]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    seen: set[str] = set()
    for subset_key, subset_cn in SUBSETS:
        manifest = d5_dir / subset_cn / "子集清单.csv"
        if not manifest.exists():
            continue
        with manifest.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                file_name = row["文件名"]
                part_id = Path(file_name).stem
                if part_id in seen:
                    continue
                seen.add(part_id)
                step_path = d5_dir / subset_cn / file_name
                if step_path.exists():
                    items.append(
                        {
                            "part_id": part_id,
                            "file_name": file_name,
                            "step_path": str(step_path),
                            "subset": subset_key,
                            "subset_cn": subset_cn,
                            "category": row.get("零件大类", "未知"),
                            "is_eval_50": "1" if part_id in eval_50 else "0",
                        }
                    )
    return items


def _worker(task: tuple[dict[str, str], str, str, bool]) -> dict[str, Any]:
    item, mesh_dir_str, thumb_dir_str, render_thumbs = task
    part_id = item["part_id"]
    mesh_out = Path(mesh_dir_str) / f"{part_id}.stl"
    thumb_out = Path(thumb_dir_str) / f"{part_id}.png" if render_thumbs else None

    res = analyze_step_file(
        step_path=item["step_path"],
        part_id=part_id,
        mesh_out_path=mesh_out,
        thumb_out_path=thumb_out,
    )
    meta = res.to_meta_dict()
    meta["subset"] = item["subset"]
    meta["subset_cn"] = item["subset_cn"]
    meta["category"] = item["category"]
    meta["is_eval_50"] = item["is_eval_50"] == "1"
    meta["mesh_rel"] = f"meshes/{part_id}.stl" if res.mesh_path else ""
    meta["thumb_rel"] = f"thumbs/{part_id}.png" if res.thumb_path else ""
    return {
        "meta": meta,
        "shape_vec": res.shape_vec,
        "feature_vec": res.feature_vec,
    }


def build_index(
    d5_dir: Path,
    eval_50_csv: Path,
    cache_dir: Path,
    limit: int = 0,
    workers: int = 4,
    render_thumbs: bool = True,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    eval_50 = _load_eval_50_set(eval_50_csv)
    items = _collect_subset_items(d5_dir, eval_50)
    if limit > 0:
        items = items[:limit]

    mesh_dir = cache_dir / "meshes"
    thumb_dir = cache_dir / "thumbs"
    index_dir = cache_dir / "index"
    mesh_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)
    index_dir.mkdir(parents=True, exist_ok=True)

    tasks = [(item, str(mesh_dir), str(thumb_dir), render_thumbs) for item in items]
    results: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []

    print(f"Starting batch extraction for {len(tasks)} STEP files (workers={workers}, thumbs={render_thumbs})...")
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_worker, t): t[0]["part_id"] for t in tasks}
        done_count = 0
        for fut in as_completed(futures):
            pid = futures[fut]
            done_count += 1
            try:
                out = fut.result()
                if out["meta"]["status"] == "ok":
                    results.append(out)
                else:
                    failed.append({"part_id": pid, "error": out["meta"]["error"]})
            except Exception as exc:
                failed.append({"part_id": pid, "error": str(exc)})
            if done_count % 50 == 0 or done_count == len(tasks):
                print(f"  Processed {done_count}/{len(tasks)} (ok={len(results)}, failed={len(failed)})")

    # Sort deterministically by part_id
    results.sort(key=lambda r: r["meta"]["part_id"])
    metas = [r["meta"] for r in results]
    for idx, m in enumerate(metas):
        m["faiss_idx"] = idx

    shape_mat = np.array([r["shape_vec"] for r in results], dtype=np.float32)
    feature_mat = np.array([r["feature_vec"] for r in results], dtype=np.float32)

    shape_index = faiss.IndexFlatIP(shape_mat.shape[1])
    shape_index.add(shape_mat)
    faiss.write_index(shape_index, str(index_dir / "shape.faiss"))

    feature_index = faiss.IndexFlatIP(feature_mat.shape[1])
    feature_index.add(feature_mat)
    faiss.write_index(feature_index, str(index_dir / "feature.faiss"))

    np.save(index_dir / "shape_vectors.npy", shape_mat)
    np.save(index_dir / "feature_vectors.npy", feature_mat)
    (index_dir / "parts_meta.json").write_text(
        json.dumps(metas, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    elapsed = round(time.perf_counter() - t0, 2)
    stats = {
        "total_input": len(tasks),
        "indexed_ok": len(metas),
        "failed_count": len(failed),
        "failed_items": failed,
        "shape_dim": int(shape_mat.shape[1]),
        "feature_dim": int(feature_mat.shape[1]),
        "elapsed_sec": elapsed,
        "avg_ms_per_part": round(elapsed * 1000.0 / max(len(tasks), 1), 2),
        "index_version": "mvp_v0.1_ocp_faiss",
    }
    (index_dir / "build_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Index built successfully: {len(metas)} parts in {elapsed}s -> {index_dir}")
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Build FAISS index for ⑤子集构建_交付")
    parser.add_argument(
        "--d5-dir",
        type=Path,
        default=PROJECT_ROOT / "⑤子集构建_交付",
    )
    parser.add_argument(
        "--eval-50-csv",
        type=Path,
        default=MVP_ROOT / "eval" / "protocol_v0.1" / "assets" / "预选评测查询件_50件.csv",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=MVP_ROOT / "data_cache",
    )
    parser.add_argument("--limit", type=int, default=0, help="0 means all parts")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--no-thumbs", action="store_true")
    args = parser.parse_args()

    build_index(
        d5_dir=args.d5_dir,
        eval_50_csv=args.eval_50_csv,
        cache_dir=args.cache_dir,
        limit=args.limit,
        workers=args.workers,
        render_thumbs=not args.no_thumbs,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
