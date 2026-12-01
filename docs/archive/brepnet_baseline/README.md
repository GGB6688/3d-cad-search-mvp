# BRepNet 模型自身检索实验

本项目验证一个最小问题：把某个 CAD 模型的 BRepNet 面嵌入作为查询时，候选库中包含该模型本身，能否将自身排在第 1 名。

代码直接读取 BRepNet `eval.evaluate_folder` 生成的 `.embeddings` 文本文件，不依赖 OpenCascade。STEP 到嵌入的前半段仍由官方 BRepNet 环境完成。

## 1. 本地快速实验

依赖 Python 3.9+ 和 NumPy：

```powershell
python -m pip install -r requirements.txt
python brepnet_retrieval.py demo --output-dir demo_output --top-k 5
python -m unittest discover -s tests -v
```

演示命令会创建 6 个确定性的合成模型，随后执行全库自身检索。合成数据只用于验证代码链路、排序和结果导出，不能代表真实 BRepNet 检索精度。

输出文件：

- `demo_output/results/summary.json`：机器可读的总体结果和每个查询的 Top-k。
- `demo_output/results/query_summary.csv`：每个模型的自身排名和自身得分。
- `demo_output/results/top_k.csv`：每个查询的有序 Top-k 候选。

## 2. 接入真实 BRepNet 嵌入

在 BRepNet 官方环境中先执行 STEP 推理。以下路径以同级目录 `../BRepNet-master` 为例：

```powershell
cd ..\BRepNet-master
conda env create -f environment.yml
conda activate brepnet

python -m eval.evaluate_folder `
  --dataset_dir .\example_files\step_examples `
  --dataset_file .\example_files\feature_standardization\s2.0.0_step_all_features.json `
  --model .\example_files\pretrained_models\pretrained_s2.0.0_extended_step_uv_net_features_0816_183419.ckpt
```

官方脚本会把嵌入写到：

```text
BRepNet-master/example_files/step_examples/temp_working/embeddings/*.embeddings
```

然后回到本项目运行：

```powershell
python brepnet_retrieval.py evaluate `
  --embeddings-dir ..\BRepNet-master\example_files\step_examples\temp_working\embeddings `
  --output-dir real_results `
  --faces all `
  --top-k 5
```

`--faces all` 表示使用查询模型的全部面。也可传入零起始面索引，如 `--faces 0,3,5`，用于模拟用户只选几个局部特征面的检索。

## 3. 评分公式

设查询面嵌入为 `Q={q_i}`，候选模型面嵌入为 `T={t_j}`，代码复现官方 notebook 的定向面集距离：

```text
score(Q, T) = sum_i min_j ||q_i - t_j||_2
```

分数越小越相似。若查询模型本身位于候选库，而且读取的是同一组嵌入，自身得分理论上为 0。代码使用完整稳定排序，因此第 1 名确实是最小分候选；官方 notebook 中的 `np.argpartition` 只能保证 Top-k 集合，不能保证返回顺序。

## 4. 训练入口

如需重新训练 BRepNet，先下载并处理 Fusion 360 Gallery segmentation dataset，然后按官方 README：

```powershell
python -m pipeline.quickstart --dataset_dir <dataset-dir> --num_workers 5

python -m train.train `
  --dataset_file <dataset-dir>\processed\dataset.json `
  --dataset_dir <dataset-dir>\processed `
  --max_epochs 200
```

本阶段建议先用官方预训练权重完成真实 STEP 推理和自身检索，再决定是否重训。重新训练需要约 3.2 GB 原始数据、旧版 Python/PyTorch/OCC 依赖和合适的 GPU 环境。

## 5. 解释边界

- “自身 Top-1”是管线健全性检查，不等同于泛化检索能力。
- 若库中存在完全相同的嵌入或重复模型，多个候选可能同为 0 分；当前实现按“分数、名称”稳定排序并保留真实并列现象。
- 该距离是定向的，候选包含额外面不会直接受罚。后续可对比双向 Chamfer 距离、按查询面数归一化，以及去除自身后的同类 Top-k。
- BRepNet 仓库使用 CC BY-NC-SA 4.0，商业使用和再分发前需单独核查许可证义务。

## 6. 来源

- BRepNet 仓库：https://github.com/AutodeskAILab/BRepNet
- BRepNet 论文：https://arxiv.org/abs/2104.00706
- 官方相似检索 notebook：`BRepNet-master/notebooks/brepnet_similarity_search.ipynb`

