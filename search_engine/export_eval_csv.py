"""Export ⑨评测口径 §6.7 top-50 retrieval CSV and baseline verification report."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MVP_ROOT = Path(__file__).resolve().parents[1]
if str(MVP_ROOT) not in sys.path:
    sys.path.insert(0, str(MVP_ROOT))

from search_engine.searcher import CADMultiModalSearcher


def export_eval_50(
    cache_dir: Path,
    eval_50_csv: Path,
    out_dir: Path,
    *,
    w_shape: float = 0.5,
    w_feature: float = 0.3,
    w_size: float = 0.2,
    top_k: int = 50,
    run_id: str = "mvp_v0.1_default",
) -> dict:
    searcher = CADMultiModalSearcher(cache_dir)
    with eval_50_csv.open(encoding="utf-8-sig", newline="") as f:
        queries = list(csv.DictReader(f))

    out_dir.mkdir(parents=True, exist_ok=True)
    results_csv = out_dir / f"results_{run_id}.csv"
    summary_json = out_dir / f"summary_{run_id}.json"

    rows_out = []
    latencies = []
    top1_same_cat = 0
    top5_same_cat = 0
    self_leak_count = 0

    for q in queries:
        qid = Path(q["file"]).stem
        q_cat = q["category"]
        resp = searcher.search(
            query_part_id=qid,
            w_shape=w_shape,
            w_feature=w_feature,
            w_size=w_size,
            size_mode="scale_invariant",
            exclude_self=True,
            top_k=top_k,
        )
        latencies.append(resp["latency_ms"])
        res_list = resp["results"]
        if res_list:
            if res_list[0]["category"] == q_cat:
                top1_same_cat += 1
            if any(r["category"] == q_cat for r in res_list[:5]):
                top5_same_cat += 1
            self_leak_count += sum(1 for r in res_list if r["is_self"])

        for item in res_list:
            rows_out.append(
                {
                    "query_id": qid,
                    "rank": item["rank"],
                    "cand_id": item["part_id"],
                    "score": item["total_score"],
                    "is_self": int(item["is_self"]),
                    "index_version": resp["index_version"],
                    "run_id": run_id,
                    "elapsed_ms": resp["latency_ms"],
                    "shape_score": item["sub_scores"]["shape"],
                    "feature_score": item["sub_scores"]["feature"],
                    "size_score": item["sub_scores"]["size"],
                    "cand_category": item["category"],
                }
            )

    fieldnames = [
        "query_id",
        "rank",
        "cand_id",
        "score",
        "is_self",
        "index_version",
        "run_id",
        "elapsed_ms",
        "shape_score",
        "feature_score",
        "size_score",
        "cand_category",
    ]
    with results_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows_out)

    # Also run a quick self-check (sanity check only, separate from exclude-self eval)
    self_top1_hits = 0
    for q in queries:
        qid = Path(q["file"]).stem
        s_resp = searcher.search(
            query_part_id=qid,
            w_shape=w_shape,
            w_feature=w_feature,
            w_size=w_size,
            exclude_self=False,
            top_k=1,
        )
        if s_resp["results"] and s_resp["results"][0]["part_id"] == qid:
            self_top1_hits += 1

    summary = {
        "run_id": run_id,
        "index_version": searcher.build_stats.get("index_version", "mvp_v0.1"),
        "indexed_parts_total": len(searcher.metas),
        "query_count": len(queries),
        "weights": {"shape": w_shape, "feature": w_feature, "size": w_size},
        "self_check_top1": f"{self_top1_hits}/{len(queries)}",
        "exclude_self_leak_count": self_leak_count,
        "coarse_same_category_top1_rate": round(top1_same_cat / max(len(queries), 1), 4),
        "coarse_same_category_top5_rate": round(top5_same_cat / max(len(queries), 1), 4),
        "avg_query_ms": round(float(np.mean(latencies)), 2) if latencies else 0.0,
        "p95_query_ms": round(float(np.percentile(latencies, 95)), 2) if latencies else 0.0,
        "results_csv": str(results_csv),
        "note": "粗分类同类率仅供参考，正式准确率需结合⑨号双人盲标真值计算 nDCG@10。",
    }
    summary_json.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir", type=Path, default=MVP_ROOT / "data_cache")
    parser.add_argument(
        "--eval-50-csv",
        type=Path,
        default=MVP_ROOT / "eval" / "protocol_v0.1" / "assets" / "预选评测查询件_50件.csv",
    )
    parser.add_argument("--out-dir", type=Path, default=MVP_ROOT / "data_cache" / "eval_exports")
    parser.add_argument("--w-shape", type=float, default=0.5)
    parser.add_argument("--w-feature", type=float, default=0.3)
    parser.add_argument("--w-size", type=float, default=0.2)
    parser.add_argument("--top-k", type=int, default=50)
    parser.add_argument("--run-id", default="mvp_v0.1_default")
    args = parser.parse_args()

    export_eval_50(
        cache_dir=args.cache_dir,
        eval_50_csv=args.eval_50_csv,
        out_dir=args.out_dir,
        w_shape=args.w_shape,
        w_feature=args.w_feature,
        w_size=args.w_size,
        top_k=args.top_k,
        run_id=args.run_id,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
