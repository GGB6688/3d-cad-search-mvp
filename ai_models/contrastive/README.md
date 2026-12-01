# Contrastive B-Rep Embedding Model (`contrastive/`)

Target architecture for Phase 2/3:
- **Inputs**: Per-face UV grid samples `(points, normals, curvature, mask)` + per-edge curve samples + B-Rep face-adjacency graph.
- **Backbone**: 2D UV-CNN + 1D Curve-CNN + Graph Neural Network aggregation -> `512`-D / `1024`-D L2-normalized shape embedding.
- **Training**: Self-supervised InfoNCE contrastive loss with geometric augmentations (coordinate jitter, small scale perturbation, axis flips, subgraph dropout) — requires **no manual labels** on the 100k `.stp` corpus.
