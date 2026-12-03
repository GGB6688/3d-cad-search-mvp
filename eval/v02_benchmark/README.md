# V0.2 Three-Way Comparison & Isolation Verification

Archived verification artifacts from Member 2 (`feature/contour-rerank-cache`):

- `三组对照汇总.csv`: Same-machine summary comparing `旧300库V0.1`, `新2000库V0.1`, and `新2000库V0.2` on 50 queries (`top1_category_proxy` / `top5_category_proxy` / `mean_ms` / `p95_ms`).
- `三组对照逐题结果.csv`: Per-query top-10 candidate ranking details for all three runs.
- `输入隔离核验.json`: Audit confirming `library` 2,000 / `exam` 200 / `debug` 61 counts, 2,261 SHA256 checks, zero exam/debug leakage in candidates, and no searchable exam FAISS index created.

See `docs/v02_integration.md` for reproduction commands and metric caveats.
