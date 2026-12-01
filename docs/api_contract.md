# API & Cross-Module Data Contract

## 1. Single-Part Analysis Schema (`cad_core` -> `search_engine` / `ai_models`)

Each parsed `.stp` produces a deterministic metadata record (`parts_meta.json`):

```json
{
  "part_id": "00031561",
  "file_name": "00031561.stp",
  "status": "ok",
  "obb_dims": [2.169, 1.871, 1.036],
  "aspect_ratios": [1.0, 0.8626, 0.4776],
  "lm": 1.1593,
  "ms": 1.806,
  "fill_ratio": 0.292,
  "volume": 1.228,
  "surface_area": 10.45,
  "face_count": 43,
  "edge_count": 108,
  "face_type_hist": {
    "plane": 37, "cylinder": 6, "cone": 0, "torus": 0, "sphere": 0, "bspline": 0, "other": 0
  },
  "rule_features": {
    "cylindrical_face_count": 6,
    "inner_cylindrical_count": 4,
    "cone_count": 0,
    "fillet_torus_count": 0,
    "r_min": 0.08,
    "r_max": 0.412,
    "r_distinct": 5
  }
}
```

> **Dataset Normalization Note**: Models in the 100k `.stp` corpus are predominantly normalized to a max dimension around `2.0`. Use `size_mode = "scale_invariant"` on normalized benchmarks and `size_mode = "strict"` on physical-millimeter enterprise drawings.

---

## 2. Online Search API (`POST /api/search` & `POST /api/search_upload`)

### Request (`POST /api/search`)
```json
{
  "query_part_id": "00031561",
  "w_shape": 0.5,
  "w_feature": 0.3,
  "w_size": 0.2,
  "size_mode": "scale_invariant",
  "size_tolerance_pct": null,
  "exclude_self": true,
  "top_k": 12
}
```

### Response
```json
{
  "query_summary": { "...": "PartAnalysis metadata + mesh_url" },
  "weights_used": { "shape": 0.5, "feature": 0.3, "size": 0.2 },
  "size_mode": "scale_invariant",
  "total_candidates_matched": 380,
  "latency_ms": 9.66,
  "index_version": "mvp_v0.1_ocp_faiss",
  "results": [
    {
      "rank": 1,
      "part_id": "00026732",
      "category": "块状类",
      "total_score": 0.9142,
      "sub_scores": { "shape": 0.93, "feature": 0.89, "size": 0.91 },
      "diff": {
        "dims_delta": [-0.04, 0.02, -0.01],
        "volume_ratio": 1.04,
        "face_count_diff": -2,
        "cyl_count_diff": 0
      },
      "mesh_url": "/api/cache/meshes/00026732.stl",
      "thumb_url": "/api/cache/thumbs/00026732.png"
    }
  ]
}
```

---

## 3. Evaluation Export Format (`eval/` §6.7)

`search_engine/export_eval_csv.py` emits UTF-8-SIG CSV rows with columns:
`query_id, rank, cand_id, score, is_self, index_version, run_id, elapsed_ms, shape_score, feature_score, size_score, cand_category`
