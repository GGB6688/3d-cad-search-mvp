# AI Models Module (Phase 2 / Phase 3)

This package houses trainable geometric deep-learning models that plug into `search_engine/`:

- `contrastive/`: Unsupervised B-Rep contrastive learning encoder (`BRepEmbeddingNet`) using face UV grids, edge curves, and face-adjacency graphs to replace or augment the v0.1 statistical `shape_vec`.
- `classification/`: Supervised/semi-supervised part graph classifier.
- `mfr/`: Face-level manufacturing feature recognition (holes, pockets, slots, fillets, bosses).

All models must export L2-normalized `float32` vectors and integrate via a clean inference interface compatible with `CADMultiModalSearcher`.
