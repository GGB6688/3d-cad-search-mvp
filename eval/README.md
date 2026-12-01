# Evaluation Protocol & Benchmark Subsets

- `subsets/`: Stratified sampling specification (`v1.1`, zero overlap across `debug: 61`, `algo: 300`, `eval: 200`) and file manifests (`manifests/*.csv`).
- `protocol_v0.1/`:
  - 4-level engineering substitutability grading (`L3` Drop-in / `L2` Structural / `L1` Coarse Shape / `L0` Dissimilar)
  - 50 pre-selected benchmark queries (`assets/预选评测查询件_50件.csv`)
  - Pure-geometry rule baseline candidate pool (`assets/规则候选池_50x15.csv`)
  - Evaluation criteria, 9 metrics (`nDCG@10` primary), and 5 invalidation redlines (`⑨评测口径草案_v0.1.docx`)

Run top-50 export from repository root:
```bash
python search_engine/export_eval_csv.py
```
