# 三维 CAD 零件多模态智能检索平台 · MVP v0.1

基于 **Open CASCADE (`cadquery-ocp`) + `FAISS` + `FastAPI` + `Three.js`** 构建的自主可控三维零件检索最小可行原型（零外部商业授权依赖），直接对接 `⑤子集构建_交付/` 的 561 个真实 `.stp` 零件与 `⑨评测口径交付_20261201/` 评测规范。

## 目录结构

- `cad_core/step_analyzer.py`：Open CASCADE `.stp` 解析、主轴对齐 OBB 尺寸、体积/表面积、面类型与圆柱孔统计、D2 3D 形状分布向量、`.stl`/`.glb` 网格导出与三视图缩略图导出。
- `search_engine/indexer.py`：批量处理 `⑤子集构建_交付/`（调试 61 + 算法实验 300 + 评测 200），构建并持久化 `shape.faiss`、`feature.faiss` 与 `parts_meta.json`。
- `search_engine/searcher.py`：支持“外形 / 特征 / 尺寸”三路权重自由调节、`scale_invariant`（比例相似）与 `strict`（绝对尺寸容差）模式切换、排除自身，以及双零件参数差异量化。
- `search_engine/export_eval_csv.py`：对 `⑨评测口径交付_20261201/附件/预选评测查询件_50件.csv` 批量跑检索，导出符合 `⑨` §6.7 标准的 top-50 CSV 与规则基线对照指标。
- `backend/app.py` & `frontend/index.html`：交互式 3D Web 平台，支持拖拽上传 `.stp`、浏览 561 库内零件、实时调节权重与尺寸开关、并排 3D 旋转对比和差异明细。

## 快速启动

```bash
# 1. 激活环境
source mvp_app/.venv/bin/activate

# 2. 批量解析 561 个真实 .stp 并构建 FAISS 索引（含网格与缩略图）
python mvp_app/search_engine/indexer.py --limit 0

# 3. 导出 ⑨ 号评测组所需的 50 件标准 top-50 CSV（排除自身）
python mvp_app/search_engine/export_eval_csv.py

# 4. 启动 3D 网页端（浏览器访问 http://127.0.0.1:8000）
python mvp_app/backend/app.py
```
