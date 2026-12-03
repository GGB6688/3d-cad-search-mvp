# V0.2 网页检索集成

在独立 feature/contour-rerank-cache 分支开发。未向 GitHub 推送或合并。

## 启动顺序

使用 Python 3.10–3.12，先安装项目 requirements.txt（已补充matplotlib，原几何解析器需要）。
把有效候选库缓存放到 data_cache；只能将 library 零件建入新2000库，exam 200件保持查询用途。若使用不同目录，可通过环境变量CAD_CACHE_DIR指定。

从成员一原包生成检索所需缓存时运行下列适配器；它不运行、不修改成员一的抽样脚本，也不重选数据。每个输出目录必须是新目录。

```powershell
python -m search_engine.prepare_retrieval_cache --archive <成员一原ZIP路径> --out data_cache/release2000 --old-manifest eval/subsets/manifests/algo_子集清单.csv --queries-csv eval/protocol_v0.1/assets/预选评测查询件_50件.csv --workers 4
$env:CAD_CACHE_DIR = (Resolve-Path data_cache/release2000/library2000).Path
python backend/app.py --host 127.0.0.1 --port 8000
```

此适配器校验2261件内容摘要，生成2000件library候选索引、旧300件候选索引、50题外部查询特征和缩略图。exam_queries不创建FAISS候选索引；debug不参与建库。原包只读。

若已有候选索引和网格，只需生成轮廓缓存后启动：

```powershell
python -m search_engine.contour_reranker_v02 --cache-dir data_cache
python backend/app.py --host 127.0.0.1 --port 8000
```

浏览器打开 http://127.0.0.1:8000，顶部版本选择框可切换 V0.1/V0.2。两个搜索 API 都支持 version=v01 或 v02，默认 v02。上传 STEP 经原解析器导出 STL 后，采样一次参与精排。

轮廓缓存保存在候选缓存目录的contour_v02/points.npy和manifest.json，服务启动时校验网格摘要、零件ID与维度，规范姿态点云驻内存后才接受请求。库更新后必须重新生成缓存。缓存缺失或失配时应修复缓存，不应静默返回假V0.2。

FAISS 两路候选按原融合分数排序，前30名做128点轮廓精排；其余结果保持原顺序。精排范围外的尾部保持原分数，因此跨过第30名处的分数不保证全局单调。权重0.25、tau=0.5为候选配置，尚未通过独立人工真值验证。此前已用50题大类代理探索参数，故同批50题不可称为未见测试集，后续需另设未使用的留出集，不再对考试集选参。分数仅供排序，不等同概率或准确率。PCA 对近对称件可能不稳定，这不是精细ICP配准。

## 三组对照

```powershell
python -m search_engine.compare_three_versions --old-cache <旧300候选库缓存> --new-cache <新2000候选库缓存> --query-cache <考试件缓存> --queries-csv <50题CSV> --exam-manifest <200考试件清单CSV> --out-dir local_validation/three_way
```

脚本严格核验300/2000数量和200件考试ID、SHA不入候选库。两个基线与V0.2均在同一机器即时重跑，输出逐题结果和汇总。旧561件混合缓存不能作为2000库。考试集不得用于继续选参。

## 验证与提交

```powershell
python -m unittest discover -s tests -v
```

新增测试位于tests/test_contour_v02.py，覆盖刚体变换、镜像差异、前30名范围、缓存驻内存、基线独立运行和真实STEP上传路线。集成测试需要本地缓存及预构建轮廓缓存。原test_mvp.py已适配新库数量和库内查询；没有原始STEP样本时自动生成测试STEP，不需打包原始模型。

提交仅含代码、测试和文档，不含.runtime、data_cache、__pycache__、原始STEP、个人绝对路径或密钥。扩库任务由成员一负责，本分支只把他的已交付输入适配为检索缓存，不修改其文件。三组对照已在本地完成，结果另附；人工真值未到位，分数展示映射也还未用成员三8件标注做校准。由人工审查PR后决定是否合并。
