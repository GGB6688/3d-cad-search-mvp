# 团队成员快速启动指南（Mac & Windows 通用）

## 一、如何拿到代码和 561 件现成零件缓存？

有两种方式（推荐**方式 1**）：

- **方式 1（Git 协作开发，推荐）**：
  1. 克隆团队私有 Git 仓库：
     ```bash
     git clone <你的GitHub或Gitee私有仓库地址>
     cd <仓库目录名>
     ```
  2. 把群里发的 **`mvp_app_data_cache_561.zip`** 解压到仓库根目录下，确保目录结构是：
     ```text
     <仓库目录名>/
     ├── backend/
     ├── cad_core/
     ├── frontend/
     ├── search_engine/
     └── data_cache/     <-- 解压出来的 561 件缓存（index/ meshes/ thumbs/）
     ```
- **方式 2（仅体验/截屏，不想用 Git）**：
  直接解压群里的 **`mvp_app_full_bundle_20261201.zip`**，进入解压后的 `mvp_app/` 目录即可。

---

## 二、安装依赖并启动（只需配一次环境）

要求 **Python 3.10–3.12**（Windows 推荐去 python.org 安装 3.12，勾选 `Add Python to PATH`）。

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python backend\app.py
```

### macOS (终端)
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python backend/app.py
```

启动后在浏览器打开 **`http://127.0.0.1:8000`** 即可使用（如果和队友在同一个 Wi-Fi 下，也可以打开终端打印出来的局域网地址）。

---

## 三、自检与常用命令

```bash
# 运行 4 项端到端测试（验证页面、561 索引、多权重、上传 .stp 解析）
python -m unittest discover -s tests -v

# 如需按 ⑨ 号评测格式重新导出 50 件查询的 top-50 CSV（需本地有 ⑨评测口径交付_20261201）
python search_engine/export_eval_csv.py
```

---

## 四、给负责人（PM）：如何推送到 GitHub / Gitee 私有仓库？

当前 `mvp_app/` 已经初始化好本地 Git 仓库并完成首次提交（已自动屏蔽 `.venv/`、`data_cache/` 和原始 `.stp` 大文件，仓库体积仅几百 KB）。

在 GitHub 或 Gitee 新建一个**私有（Private）空仓库**后，在 `mvp_app/` 目录执行这两行即可推送上去，之后把仓库链接发给队友拉取：

```bash
cd mvp_app
git remote add origin <你新建的私有仓库HTTPS或SSH地址>
git push -u origin main
```
