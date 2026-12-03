# -*- coding: utf-8 -*-
"""
成员1 数据补抽与扩库 · 检索库子集 v2.0 构建脚本
=================================================

从 10 万件 STEP 原始数据中，按 ④ 号外形五分类分层，构建三套互斥子集：

  library/  2,000 件  检索库本体（建索引用）
  debug/       61 件  链路自检样本（不计入库）
  exam/       200 件  考试题（只作查询，绝不入库）

规则
----
1. library 基数 = algo 子集原有 300 件，不含 debug 61 件
2. 扩库 1,692 件按「非环套四大类」在候选池中的占比分层（最大余数法补差）
3. 环套类单独补抽 8 件：复杂件（面数≥14）全收 + 简单件按中短比分档
4. 另标 8 件校准件（库内），供标注与分数校准用
5. 只从「候选可用」抽取，排除需复核 / 完全重复
6. 固定随机种子，结果可复现

输入（均不入 Git，需本地准备）
------------------------------
  --classify-csv  ④ 号《零件分类清单.csv》（10 万行，含大类/质量状态/面数/SHA256）
  --step-dir      10 万件 .stp 原始目录
  --manifests     v1.1 三份清单目录，含 debug_子集清单.csv / algo_子集清单.csv / eval_子集清单.csv
                  （仓库内路径：eval/subsets/manifests）

用法
----
  python build_library_v2.py \
      --classify-csv data/零件分类清单.csv \
      --step-dir data/step \
      --manifests eval/subsets/manifests \
      --out out/subset_v2.0

  只生成清单、不复制 219.8 MB 文件（CI / 无数据环境）：
  python build_library_v2.py ... --manifest-only
"""
import argparse
import csv
import hashlib
import json
import os
import random
import shutil
import sys
from collections import Counter, defaultdict

DEFAULT_LIB_TOTAL = 2000
DEFAULT_RING_ADD = 8
DEFAULT_SEED = 20261202

CALIB_QUOTA = {"块状类": 2, "薄板类": 2, "细长类": 2, "环套类": 1, "其他或待确认": 1}

MANIFEST_FILES = {
    "debug": "debug_子集清单.csv",
    "algo": "algo_子集清单.csv",
    "exam": "eval_子集清单.csv",
}


def sha256_of(path, buf=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        while True:
            b = fp.read(buf)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def load_classification(path):
    with open(path, newline="", encoding="utf-8-sig") as fp:
        rows = list(csv.DictReader(fp))
    need = {"文件名", "零件大类", "质量状态", "面数", "中短比", "文件大小KB", "SHA256"}
    missing = need - set(rows[0].keys() if rows else [])
    if missing:
        sys.exit(f"[错误] 分类清单缺列: {sorted(missing)}")
    return rows


def load_manifest_names(path):
    with open(path, newline="", encoding="utf-8-sig") as fp:
        return [r["文件名"] for r in csv.DictReader(fp)]


def largest_remainder(counts, target):
    total = sum(counts.values())
    raw = {k: target * v / total for k, v in counts.items()}
    floor = {k: int(v) for k, v in raw.items()}
    diff = target - sum(floor.values())
    order = sorted(raw, key=lambda k: (raw[k] - floor[k], counts[k]), reverse=True)
    for k in order[:diff]:
        floor[k] += 1
    return floor


def parse_args(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="构建检索库子集 v2.0（library/debug/exam）")
    ap.add_argument("--classify-csv", default=os.path.join(here, "data", "零件分类清单.csv"),
                    help="④ 号零件分类清单 CSV")
    ap.add_argument("--step-dir", default=os.path.join(here, "data", "step"),
                    help="10 万件 .stp 原始目录")
    ap.add_argument("--manifests",
                    default=os.path.join(here, "..", "..", "eval", "subsets", "manifests"),
                    help="v1.1 三份清单所在目录（仓库内为 eval/subsets/manifests）")
    ap.add_argument("--out", default=os.path.join(here, "out", "subset_v2.0"),
                    help="输出目录")
    ap.add_argument("--lib-total", type=int, default=DEFAULT_LIB_TOTAL, help="检索库总量")
    ap.add_argument("--ring-add", type=int, default=DEFAULT_RING_ADD, help="环套类补抽件数")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED, help="随机种子")
    ap.add_argument("--manifest-only", action="store_true",
                    help="只生成清单，不复制 .stp 文件")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    for label, p in [("分类清单", args.classify_csv),
                     ("清单目录", args.manifests)]:
        if not os.path.exists(p):
            sys.exit(f"[错误] {label}不存在: {p}")
    if not args.manifest_only and not os.path.isdir(args.step_dir):
        sys.exit(f"[错误] STEP 目录不存在: {args.step_dir}（或加 --manifest-only）")

    rng = random.Random(args.seed)
    rows = load_classification(args.classify_csv)
    by_name = {r["文件名"]: r for r in rows}
    print(f"分类清单: {len(rows)} 条")

    old = {}
    for key, fname in MANIFEST_FILES.items():
        p = os.path.join(args.manifests, fname)
        if not os.path.exists(p):
            sys.exit(f"[错误] 清单缺失: {p}")
        old[key] = load_manifest_names(p)
    old_all = set().union(*(set(v) for v in old.values()))
    print("旧子集:", {k: len(v) for k, v in old.items()}, "合计", len(old_all))

    # 池子 = 候选可用 - 旧三套集
    pool = [r for r in rows if r["质量状态"] == "候选可用" and r["文件名"] not in old_all]
    print("候选池:", len(pool))

    ring_pool = [r for r in pool if r["零件大类"] == "环套类"]
    non_ring_pool = [r for r in pool if r["零件大类"] != "环套类"]

    # ---- 环套补抽：复杂件全收 + 简单件按中短比分档 ----
    def ratio_key(r):
        try:
            return float(r["中短比"])
        except (TypeError, ValueError):
            return 0.0

    complex_ring = [r for r in ring_pool if int(float(r["面数"] or 0)) >= 14]
    simple_ring = [r for r in ring_pool if int(float(r["面数"] or 0)) < 14]

    ring_pick = list(complex_ring)
    simple_sorted = sorted(simple_ring, key=lambda r: (ratio_key(r), r["文件名"]))
    slots = max(0, args.ring_add - len(ring_pick))
    n = len(simple_sorted)
    if slots and n:
        for i in range(slots):
            lo, hi = i * n // slots, (i + 1) * n // slots
            bucket = simple_sorted[lo:hi]
            if bucket:
                ring_pick.append(rng.choice(bucket))
    ring_names = [r["文件名"] for r in ring_pick]
    print(f"\n环套池 {len(ring_pool)}（复杂 {len(complex_ring)} / 简单 {n}）→ 补抽 {len(ring_names)}")
    for r in ring_pick:
        print(f"   {r['文件名']}  面数={r['面数']}  中短比={r['中短比']}  {r['文件大小KB']}KB")

    # ---- 扩库 ----
    base = old["algo"]
    expand_n = args.lib_total - len(base) - len(ring_names)
    if expand_n < 0:
        sys.exit(f"[错误] 库目标 {args.lib_total} 小于基数 {len(base)}+环套 {len(ring_names)}")
    counts = Counter(r["零件大类"] for r in non_ring_pool)
    quotas = largest_remainder(dict(counts), expand_n)
    print(f"\n扩库 {expand_n} 件: {quotas}")

    by_cat = defaultdict(list)
    for r in non_ring_pool:
        by_cat[r["零件大类"]].append(r["文件名"])
    expand_pick = []
    for cat, q in quotas.items():
        cand = sorted(by_cat[cat])
        if q > len(cand):
            sys.exit(f"[错误] {cat} 候选不足: 需 {q}, 有 {len(cand)}")
        expand_pick.extend(rng.sample(cand, q))

    library = sorted(base) + sorted(ring_names) + sorted(expand_pick)
    assert len(library) == len(set(library)) == args.lib_total

    exam_set, debug_set = set(old["exam"]), set(old["debug"])
    assert not (set(library) & exam_set), "library 与考试题重叠！"
    assert not (set(library) & debug_set), "library 与调试集重叠！"

    # ---- 校准件（库内）----
    rng2 = random.Random(args.seed + 1)
    calib = []
    for cat, q in CALIB_QUOTA.items():
        cands = sorted(f for f in library if by_name[f]["零件大类"] == cat)
        if len(cands) < q:
            sys.exit(f"[错误] 校准件 {cat} 不足: 需 {q}, 有 {len(cands)}")
        calib.extend(rng2.sample(cands, q))
    calib = sorted(set(calib))
    print(f"校准件 {len(calib)} 件（均在库内）")

    # ---- 输出 ----
    plan = {"library": library, "debug": sorted(old["debug"]), "exam": sorted(old["exam"])}
    dirs = {k: os.path.join(args.out, k) for k in plan}
    os.makedirs(args.out, exist_ok=True)
    for d in dirs.values():
        if os.path.isdir(d) and not args.manifest_only:
            shutil.rmtree(d)
        if not args.manifest_only:
            os.makedirs(d, exist_ok=True)

    ring_set, calib_set, base_set = set(ring_names), set(calib), set(base)
    manifest, idx, copied, missing = [], 0, 0, []
    for setname, files in plan.items():
        for f in files:
            if not args.manifest_only:
                src = os.path.join(args.step_dir, f)
                if not os.path.exists(src):
                    missing.append(f)
                    continue
                shutil.copy2(src, os.path.join(dirs[setname], f))
                copied += 1
            idx += 1
            r = by_name.get(f, {})
            if setname == "library":
                origin = "环套补抽" if f in ring_set else ("原有" if f in base_set else "扩库")
            else:
                origin = "原有"
            manifest.append([
                idx, f, setname, r.get("零件大类", ""), r.get("文件大小KB", ""),
                r.get("实体数", ""), r.get("面数", ""), r.get("SHA256", ""),
                "是" if f in ring_set else "否", "是" if f in calib_set else "否", origin,
            ])

    with open(os.path.join(args.out, "子集清单.csv"), "w", newline="", encoding="utf-8-sig") as fp:
        w = csv.writer(fp)
        w.writerow(["序号", "文件名", "所属集合", "零件大类", "文件大小KB",
                    "实体数", "面数", "SHA256", "是否环套补抽", "是否校准件", "来源"])
        w.writerows(manifest)

    print(f"\n清单已写: {os.path.join(args.out, '子集清单.csv')}（{len(manifest)} 行）")
    if missing:
        print(f"[警告] {len(missing)} 个源文件缺失（清单已写，复制不完整）: {missing[:5]}")
    if not args.manifest_only:
        print(f"已复制 {copied} 件 → {args.out}")

    summary = {
        "counts": {k: len(v) for k, v in plan.items()},
        "seed": args.seed, "lib_total": args.lib_total, "ring_add": len(ring_names),
        "expand_n": expand_n, "quotas": quotas, "calib": calib,
        "ring": ring_names, "pool": len(pool),
    }
    with open(os.path.join(args.out, "构建摘要.json"), "w", encoding="utf-8") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
    print("摘要已写: 构建摘要.json")


if __name__ == "__main__":
    main()
