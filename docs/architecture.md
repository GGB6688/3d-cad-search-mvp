# System Architecture & Evolution Roadmap

## 1. Design Principles

1. **Open-Source Commercial-Friendly CAD Kernel**: Built directly on Open CASCADE (`cadquery-ocp`), avoiding proprietary runtime licenses and non-commercial academic weights.
2. **Pluggable Feature Backbone**: `cad_core/` produces standardized geometric metadata, meshes, and B-Rep representations; `search_engine/` consumes normalized float32 vectors from any extractor (statistical baseline in v0.1, learned B-Rep contrastive embeddings in v0.2+).
3. **Interpretable Multi-Modal Fusion**: Shape, local machining/topology features, and size/proportion are scored independently and fused dynamically at query time.

## 2. Three-Phase Roadmap

| Phase | CAD Core | AI & Search Backbone | Web & Data Scale |
| :--- | :--- | :--- | :--- |
| **Phase 1 (Current v0.1)** | OCCT OBB, volume/area, surface histograms, cylinder/fillet rules, STL + 4-view PNGs | 72D D2/A3/PCA shape + 32D B-Rep feature + dual-mode size similarity + FAISS `IndexFlatIP` | FastAPI + offline Three.js side-by-side 3D UI, 561 stratified `.stp` subset |
| **Phase 2** | Add PCA-aligned 3D voxel/projection descriptors + B-Rep face-adjacency graph serializer (`.pt`) | Self-supervised `BRepEmbeddingNet` (UV-CNN + curve CNN + InfoNCE) + Graph classifier + MFR prototype | 50-query dual-annotator `nDCG@10` validation + expanded 5,000-part index |
| **Phase 3** | Sharded resumable batch extraction across `99,801` validated `.stp` parts | 100k-scale GPU-trained B-Rep embedding backbone & face-level MFR | Full 100k `.faiss` index + enterprise part-number/ERP CSV metadata integration |
