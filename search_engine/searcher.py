"""Multi-branch FAISS CAD similarity searcher and geometric diff calculator."""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any, TYPE_CHECKING

import faiss
import numpy as np

MVP_ROOT = Path(__file__).resolve().parents[1]
if str(MVP_ROOT) not in sys.path:
    sys.path.insert(0, str(MVP_ROOT))

if TYPE_CHECKING:
    from cad_core.step_analyzer import PartAnalysis
from search_engine.contour_reranker_v02 import ContourCache


def _compute_size_similarity(
    q_meta: dict[str, Any],
    cand_meta: dict[str, Any],
    size_mode: str = "scale_invariant",
) -> float:
    q_dims = q_meta["obb_dims"]
    c_dims = cand_meta["obb_dims"]
    if size_mode == "strict":
        rel_errs = [
            abs(c_dims[i] - q_dims[i]) / max(q_dims[i], 1e-6) for i in range(3)
        ]
        max_rel = max(rel_errs)
        dim_sim = math.exp(-2.2 * max_rel)
        q_vol = max(float(q_meta.get("volume", 0.0)), 1e-9)
        c_vol = max(float(cand_meta.get("volume", 0.0)), 1e-9)
        vol_ratio = min(q_vol, c_vol) / max(q_vol, c_vol)
        return float(np.clip(0.7 * dim_sim + 0.3 * vol_ratio, 0.0, 1.0))

    # scale_invariant: compare proportions (L/M, M/S, fill_ratio, normalized aspect)
    q_vec = np.array(
        [
            math.log1p(q_meta["lm"]),
            math.log1p(q_meta["ms"]),
            q_meta["fill_ratio"] * 2.0,
            q_meta["aspect_ratios"][1] * 1.5,
            q_meta["aspect_ratios"][2] * 1.5,
        ],
        dtype=np.float32,
    )
    c_vec = np.array(
        [
            math.log1p(cand_meta["lm"]),
            math.log1p(cand_meta["ms"]),
            cand_meta["fill_ratio"] * 2.0,
            cand_meta["aspect_ratios"][1] * 1.5,
            cand_meta["aspect_ratios"][2] * 1.5,
        ],
        dtype=np.float32,
    )
    dist = float(np.linalg.norm(q_vec - c_vec))
    return float(np.clip(math.exp(-1.4 * dist), 0.0, 1.0))


def _passes_size_tolerance(
    q_meta: dict[str, Any],
    cand_meta: dict[str, Any],
    tolerance_pct: float | None,
) -> bool:
    if tolerance_pct is None or tolerance_pct <= 0:
        return True
    tol = tolerance_pct / 100.0
    q_dims = q_meta["obb_dims"]
    c_dims = cand_meta["obb_dims"]
    for i in range(3):
        if abs(c_dims[i] - q_dims[i]) / max(q_dims[i], 1e-6) > tol:
            return False
    return True


def _compute_diff(q_meta: dict[str, Any], cand_meta: dict[str, Any]) -> dict[str, Any]:
    q_dims = q_meta["obb_dims"]
    c_dims = cand_meta["obb_dims"]
    dims_delta = [round(c_dims[i] - q_dims[i], 4) for i in range(3)]
    q_vol = max(float(q_meta.get("volume", 0.0)), 1e-9)
    c_vol = float(cand_meta.get("volume", 0.0))
    q_area = max(float(q_meta.get("surface_area", 0.0)), 1e-9)
    c_area = float(cand_meta.get("surface_area", 0.0))

    q_rf = q_meta.get("rule_features", {})
    c_rf = cand_meta.get("rule_features", {})
    q_rmax = float(q_rf.get("r_max", 0.0))
    c_rmax = float(c_rf.get("r_max", 0.0))
    r_max_ratio = (
        round(max(q_rmax, c_rmax) / max(min(q_rmax, c_rmax), 1e-9), 2)
        if q_rmax > 0 and c_rmax > 0
        else None
    )

    return {
        "dims_delta": dims_delta,
        "lm_delta": round(cand_meta["lm"] - q_meta["lm"], 3),
        "ms_delta": round(cand_meta["ms"] - q_meta["ms"], 3),
        "fill_delta": round(cand_meta["fill_ratio"] - q_meta["fill_ratio"], 3),
        "volume_ratio": round(c_vol / q_vol, 3),
        "area_ratio": round(c_area / q_area, 3),
        "face_count_diff": int(cand_meta["face_count"]) - int(q_meta["face_count"]),
        "cyl_count_diff": int(c_rf.get("cylindrical_face_count", 0))
        - int(q_rf.get("cylindrical_face_count", 0)),
        "inner_hole_diff": int(c_rf.get("inner_cylindrical_count", 0))
        - int(q_rf.get("inner_cylindrical_count", 0)),
        "fillet_diff": int(c_rf.get("fillet_torus_count", 0))
        - int(q_rf.get("fillet_torus_count", 0)),
        "r_max_ratio": r_max_ratio,
    }


class CADMultiModalSearcher:
    """Loads persisted FAISS indexes and executes multi-weight CAD retrieval."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = Path(cache_dir)
        self.index_dir = self.cache_dir / "index"
        # FAISS native file APIs on Windows do not reliably accept Unicode paths.
        self.shape_index = faiss.deserialize_index(np.frombuffer(
            (self.index_dir / "shape.faiss").read_bytes(), dtype=np.uint8).copy())
        self.feature_index = faiss.deserialize_index(np.frombuffer(
            (self.index_dir / "feature.faiss").read_bytes(), dtype=np.uint8).copy())
        self.shape_vecs = np.load(self.index_dir / "shape_vectors.npy")
        self.feature_vecs = np.load(self.index_dir / "feature_vectors.npy")
        self.metas: list[dict[str, Any]] = json.loads(
            (self.index_dir / "parts_meta.json").read_text(encoding="utf-8")
        )
        self.contours = None
        self.id_to_idx: dict[str, int] = {
            m["part_id"]: idx for idx, m in enumerate(self.metas)
        }
        stats_path = self.index_dir / "build_stats.json"
        self.build_stats: dict[str, Any] = (
            json.loads(stats_path.read_text(encoding="utf-8"))
            if stats_path.exists()
            else {}
        )

    def list_parts(
        self,
        subset: str | None = None,
        category: str | None = None,
        query: str | None = None,
        only_eval_50: bool = False,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        out = []
        q_lower = (query or "").strip().lower()
        for m in self.metas:
            if subset and m["subset"] != subset:
                continue
            if category and m["category"] != category:
                continue
            if only_eval_50 and not m.get("is_eval_50"):
                continue
            if q_lower and q_lower not in m["part_id"].lower():
                continue
            out.append(m)
            if len(out) >= limit:
                break
        return out

    def search(
        self,
        *,
        query_part_id: str | None = None,
        query_analysis: PartAnalysis | None = None,
        w_shape: float = 0.5,
        w_feature: float = 0.3,
        w_size: float = 0.2,
        size_mode: str = "scale_invariant",
        size_tolerance_pct: float | None = None,
        exclude_self: bool = True,
        category_filter: str | None = None,
        subset_filter: str | None = None,
        top_k: int = 12,
        version: str = "v02",
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        if version not in {"v01", "v02"}:
            raise ValueError("version must be v01 or v02")

        if query_part_id is not None:
            if query_part_id not in self.id_to_idx:
                raise KeyError(f"Query part_id {query_part_id!r} not found in index")
            q_idx = self.id_to_idx[query_part_id]
            q_meta = self.metas[q_idx]
            q_shape = self.shape_vecs[q_idx : q_idx + 1].astype(np.float32)
            q_feat = self.feature_vecs[q_idx : q_idx + 1].astype(np.float32)
        elif query_analysis is not None:
            q_meta = query_analysis.to_meta_dict()
            q_meta["category"] = "待识别上传件"
            q_meta["subset_cn"] = "上传查询"
            q_shape = np.array([query_analysis.shape_vec], dtype=np.float32)
            q_feat = np.array([query_analysis.feature_vec], dtype=np.float32)
        else:
            raise ValueError("Must provide either query_part_id or query_analysis")

        # Normalize weights
        w_sum = max(w_shape + w_feature + w_size, 1e-9)
        ws = w_shape / w_sum
        wf = w_feature / w_sum
        wz = w_size / w_sum

        n_total = len(self.metas)
        recall_k = min(n_total, max(top_k * 10, 250))

        s_scores, s_ids = self.shape_index.search(q_shape, recall_k)
        f_scores, f_ids = self.feature_index.search(q_feat, recall_k)

        cand_map: dict[int, dict[str, float]] = {}
        for idx, sc in zip(s_ids[0], s_scores[0]):
            if idx >= 0:
                cand_map.setdefault(int(idx), {})["shape"] = float(np.clip(sc, 0.0, 1.0))
        for idx, sc in zip(f_ids[0], f_scores[0]):
            if idx >= 0:
                cand_map.setdefault(int(idx), {})["feature"] = float(np.clip(sc, 0.0, 1.0))

        # Fill missing branch scores via direct dot product on the union pool
        scored_rows: list[dict[str, Any]] = []
        q_s_flat = q_shape[0]
        q_f_flat = q_feat[0]

        for idx, branch in cand_map.items():
            cand = self.metas[idx]
            is_self = query_part_id is not None and cand["part_id"] == query_part_id
            if exclude_self and is_self:
                continue
            if category_filter and cand["category"] != category_filter:
                continue
            if subset_filter and cand["subset"] != subset_filter:
                continue
            if size_mode == "strict" and not _passes_size_tolerance(
                q_meta, cand, size_tolerance_pct
            ):
                continue

            sc_shape = branch.get(
                "shape",
                float(np.clip(np.dot(q_s_flat, self.shape_vecs[idx]), 0.0, 1.0)),
            )
            sc_feat = branch.get(
                "feature",
                float(np.clip(np.dot(q_f_flat, self.feature_vecs[idx]), 0.0, 1.0)),
            )
            sc_size = _compute_size_similarity(q_meta, cand, size_mode=size_mode)
            total = ws * sc_shape + wf * sc_feat + wz * sc_size

            scored_rows.append(
                {
                    "part_id": cand["part_id"],
                    "file_name": cand["file_name"],
                    "category": cand["category"],
                    "subset": cand["subset"],
                    "subset_cn": cand["subset_cn"],
                    "is_self": is_self,
                    "total_score": round(total, 4),
                    "sub_scores": {
                        "shape": round(sc_shape, 4),
                        "feature": round(sc_feat, 4),
                        "size": round(sc_size, 4),
                    },
                    "obb_dims": cand["obb_dims"],
                    "lm": cand["lm"],
                    "ms": cand["ms"],
                    "fill_ratio": cand["fill_ratio"],
                    "volume": cand["volume"],
                    "surface_area": cand["surface_area"],
                    "face_count": cand["face_count"],
                    "edge_count": cand["edge_count"],
                    "face_type_hist": cand["face_type_hist"],
                    "rule_features": cand["rule_features"],
                    "diff": _compute_diff(q_meta, cand),
                    "mesh_url": f"/api/cache/{cand['mesh_rel']}" if cand.get("mesh_rel") else "",
                    "thumb_url": f"/api/cache/{cand['thumb_rel']}" if cand.get("thumb_rel") else "",
                }
            )

        scored_rows.sort(key=lambda r: (-r["total_score"], r["part_id"]))
        if version == "v02":
            if self.contours is None:
                self.contours = ContourCache(self.cache_dir, self.metas)
            # Refine only the first 30 fused FAISS candidates; leave the tail intact.
            refined = self.contours.rerank(query_part_id,
                query_analysis.mesh_path if query_analysis is not None else None,
                scored_rows[:30])
            scored_rows = refined + scored_rows[30:]
        top_results = scored_rows[:top_k]
        for rank, item in enumerate(top_results, start=1):
            item["rank"] = rank

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "retrieval_version": version,
            "score_note": "排序分数，不代表概率或准确率",
            "query_summary": q_meta,
            "weights_used": {
                "shape": round(ws, 3),
                "feature": round(wf, 3),
                "size": round(wz, 3),
            },
            "size_mode": size_mode,
            "total_candidates_matched": len(scored_rows),
            "results": top_results,
            "latency_ms": elapsed_ms,
            "index_version": self.build_stats.get("index_version", "mvp_v0.1"),
        }
