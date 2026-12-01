# 三维 CAD 多模态智能检索与 B-Rep 几何 AI 引擎

<p align="left">
  <a href="README.md">English</a> | <b>简体中文</b>
</p>

<p align="left">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%20~%203.12-3776AB?logo=python&logoColor=white" />
  <img alt="OpenCASCADE" src="https://img.shields.io/badge/CAD%20Kernel-Open%20CASCADE%20(OCP)-00599C" />
  <img alt="FAISS" src="https://img.shields.io/badge/Vector%20Search-FAISS-0467DF" />
  <img alt="FastAPI" src="https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white" />
  <img alt="Three.js" src="https://img.shields.io/badge/3D%20Viewer-Three.js-000000?logo=threedotjs&logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green" />
</p>

基于 **Open CASCADE (`cadquery-ocp`) + FAISS + FastAPI + Three.js** 构建的开源、可私有化部署的**三维 CAD 零件相似性检索与几何 AI 平台**。

面向工业级 STEP（`.stp` / `.step`）零件库设计（支持从数百件平滑扩展至 10 万级以上模型），彻底摆脱商业闭源 CAD AI SDK 的授权限制与非商用学术模型协议约束。

---

## 核心特性

- **零商业授权依赖**：基于开源 Open CASCADE 内核原生解析 B-Rep 实体、拓扑面/边及解析曲面（`PLANE`、`CYLINDER`、`CONE`、`TORUS`、`SPHERE`、`BSPLINE`）。
- **多模态可选检索（可解释加权）**：告别单一向量的黑盒打分，支持在三个维度动态调节权重：
  - **整体外形轮廓（`Shape`）**：旋转与尺度不变的 3D 形状分布向量（D2 点对距离分布、D1 径向分布、A3 夹角分布、PCA 主轴特征值）。
  - **局部结构与加工特征（`Feature`）**：B-Rep 曲面类型数量/面积占比、拓扑复杂度、倒角/圆环面统计、内圆柱孔与半径分布。
  - **尺寸与形状比例（`Size`）**：同时支持**比例相似模式**（忽略绝对缩放，适配归一化 CAD 数据集）与**严格物理尺寸过滤**（基于主轴对齐 OBB `[L, M, S]` 的 `±%` 容差过滤）。
- **交互式 3D 对比界面**：零前端构建步骤的 Web 界面（内置离线 Three.js），支持拖拽上传 `.stp` 实时检索、双模型并排 3D 旋转对比、四视图工程缩略图展示以及逐项几何差异量化（长宽高差、体积/面积比、面数/孔数/圆角差）。
- **可复现评测体系**：内置分层互斥子集清单、四级工程可替换判定口径（`L3`–`L0`）、三源候选池化与自动化 Top-50 导出（支持 `nDCG@10`，零自身泄露）。
- **可插拔 AI 架构**：底层特征提取与检索引擎完全解耦，可直接接入自监督 B-Rep 对比学习嵌入模型、零件分类网络与制造特征识别（MFR）网络。

---

## 系统架构

```text
                ┌────────────────────────────────────────────────────┐
                │          Web 交互前端 (Three.js + HTML5)           │
                │   上传 .stp │ 维度权重滑块 │ 双模型并排 3D 对比    │
                └─────────────────────────┬──────────────────────────┘
                                          │ REST / JSON
                ┌─────────────────────────▼──────────────────────────┐
                │              后端服务 (FastAPI)                    │
                │   /api/search · /api/search_upload · /api/parts    │
                └──────────┬──────────────────────────────┬──────────┘
                           │                              │
        ┌──────────────────▼───────────────┐   ┌──────────▼──────────────────┐
        │    CAD 解析核 (Open CASCADE)     │   │      多模态检索引擎         │
        │  • OBB [L, M, S]、体积、表面积   │   │  • FAISS 外形索引 (72维)    │
        │  • 曲面分布与孔/圆角规则统计     │   │  • FAISS 特征索引 (32维)    │
        │  • STL 网格与四视图缩略图导出    │   │  • 尺寸过滤与差异量化计算   │
        └──────────────────┬───────────────┘   └──────────▲──────────────────┘
                           │                              │
        ┌──────────────────▼──────────────────────────────┴──────────┐
        │         AI 模型层 (Phase 2/3 可插拔自研深度学习骨干)       │
        │   对比学习 B-Rep 嵌入模型 │ 图分类器 │ 面级特征识别 (MFR)  │
        └────────────────────────────────────────────────────────────┘
```

---

## 仓库目录结构

```text
.
├── cad_core/               # Open CASCADE STEP 解析器、几何特征提取、STL 与四视图缩略图导出
├── ai_models/              # [Phase 2/3] 自研 B-Rep 深度学习模块（对比学习 / 分类 / 特征识别）
├── search_engine/          # FAISS 批量建库、多权重检索、几何差异计算与评测集导出
├── backend/                # FastAPI 后端服务与 REST 接口
├── frontend/               # 交互式 3D 网页端（内置离线 Three.js 依赖）
├── eval/                   # 分层抽样清单、四级评测口径 v0.1 与基线工具脚本
├── infra/                  # 跨平台 Conda 环境与 Docker 部署配置
├── docs/                   # 系统架构、API 契约、10 万件数据集规范与历史基线归档
├── tests/                  # 自动化端到端验证测试
├── requirements.txt        # Python 依赖清单
├── TEAM_SETUP.md           # 跨平台开发与部署指南（Windows / macOS / Linux）
└── LICENSE                 # MIT 开源协议
```

---

## 快速开始

### 1. 环境准备

需要 **Python 3.10 – 3.12**（`cadquery-ocp` 原生支持 Windows x64、macOS Apple Silicon/Intel 与 Linux x64）。

```bash
git clone https://github.com/GGB6688/3d-cad-search-mvp.git
cd 3d-cad-search-mvp

python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> 完整的 Windows / macOS / Conda / Docker 部署说明见 [TEAM_SETUP.md](TEAM_SETUP.md) 与 [infra/](infra/)。

### 2. 准备数据缓存（或基于本地 STEP 重建索引）

- **方式 A — 使用预置 561 件零件缓存**：将共享的 `data_cache/` 压缩包（含 `index/`、`meshes/`、`thumbs/`）解压至仓库根目录。
- **方式 B — 从本地 STEP 目录建库**：
  ```bash
  python search_engine/indexer.py --d5-dir /path/to/subsets --workers 6
  ```

### 3. 启动三维检索网页端

```bash
python backend/app.py --host 0.0.0.0 --port 8000
```

浏览器访问 **`http://127.0.0.1:8000`**（同一局域网设备可访问终端输出的 `http://<LAN-IP>:8000`）。

### 4. 运行自检与评测导出

```bash
# 运行端到端自动化测试
python -m unittest discover -s tests -v

# 导出 50 件标准查询件的 Top-50 检索结果（已排除自身）
python search_engine/export_eval_csv.py
```

---

## 当前基准实测表现（561 件分层子集）

基于零重叠分层子集（`调试: 61`、`算法实验: 300`、`评测: 200`）实测结果：

| 指标 | 实测值 | 说明 |
| :--- | :--- | :--- |
| STEP 解析与入库成功率 | **561 / 561 (100%)** | 6 核并行总耗时 10.16 秒（含 STL 网格与四视图缩略图生成） |
| 管线自检自身 Top-1 | **50 / 50** | 仅作链路健全性自检 |
| 排除自身泄露条数 | **0** | 50 件标准查询件全量核验通过 |
| 单次平均检索耗时 | **9.22 ms** | FAISS `IndexFlatIP` 召回 + 多路融合重排 |
| 粗分类参考同类率 Top-1 / Top-5 | **84.0% / 96.0%** | 几何粗分参考；正式评测以双人盲标 `nDCG@10` 为准 |

---

## 演进路线（Roadmap）

- **Phase 1（已完成 — v0.1）**：Open CASCADE 解析与几何特征管线、旋转不变形状与拓扑向量、FAISS 索引持久化、多权重 3D 对比网页端与标准评测导出。
- **Phase 2（进行中）**：
  - 升级空间对齐特征（PCA 主轴摆正后的 3D 体素与正交投影轮廓）；
  - 完成 50 件标准查询集双人盲标，建立 `nDCG@10` 真值基准；
  - 训练自监督 B-Rep 对比学习嵌入模型（`ai_models/contrastive/`）与零件分类模型（`ai_models/classification/`）。
- **Phase 3（规划中）**：
  - 面向 10 万级 `.stp` 全库（`99,801` 有效实体）的分片断点式图特征提取；
  - GPU 训练 10 万级 B-Rep 表征骨干与面级加工特征识别模型（`ai_models/mfr/`）；
  - 对接企业图号/物料元数据与生产环境部署。

---

## 文档与历史归档

- [系统架构与演进路线](docs/architecture.md)
- [接口规范与数据契约](docs/api_contract.md)
- [10 万件 STEP 数据分类与质量规范](docs/data_specs/)
- [评测口径与子集抽样规则](eval/)
- [前期基线实验归档（BRepNet）](docs/archive/brepnet_baseline/)

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。`docs/archive/brepnet_baseline/` 目录下的历史基线实验代码仅作研究对照归档，遵循其原上游仓库协议声明。
