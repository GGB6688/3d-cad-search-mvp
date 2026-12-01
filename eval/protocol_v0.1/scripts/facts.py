"""汇总交付文档要引用的数字，输出 UTF-8 的 facts.json / facts.txt。"""
import csv
import json
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
rows = list(csv.DictReader((ROOT / 'parts_features.csv').open(encoding='utf-8-sig')))
ev = [r for r in rows if r['subset'] == 'eval']
for r in rows:
    r['faces'] = int(r['faces'])
    r['n_cyl'] = int(r['n_cyl'])
    r['n_cone'] = int(r['n_cone'])
    r['lm'] = float(r['lm'])
    r['ms'] = float(r['ms'])
    r['fill'] = float(r['fill'])
nn = {r['file']: r for r in csv.DictReader((ROOT / 'local_nn.csv').open(encoding='utf-8-sig'))}
q = list(csv.DictReader((ROOT / 'query_selection.csv').open(encoding='utf-8-sig')))
pool = list(csv.DictReader((ROOT / 'rule_pool.csv').open(encoding='utf-8-sig')))
pool_by_q = defaultdict(list)
for p in pool:
    pool_by_q[p['query']].append(p)

f = {}
f['eval_total'] = len(ev)
f['eval_by_class'] = dict(Counter(r['category'] for r in ev))
f['eval_faces'] = {'min': min(r['faces'] for r in ev), 'median': st.median(r['faces'] for r in ev),
                   'max': max(r['faces'] for r in ev)}
f['eval_with_cyl'] = sum(1 for r in ev if r['n_cyl'])
f['eval_planar_only'] = sum(1 for r in ev if r['n_cyl'] == 0 and r['n_cone'] == 0)
f['eval_with_cone'] = sum(1 for r in ev if r['n_cone'])
f['eval_with_bspline'] = sum(1 for r in ev if int(r['n_bspline'] or 0))
f['eval_lm_range'] = [round(min(r['lm'] for r in ev), 2), round(max(r['lm'] for r in ev), 2)]
f['eval_ms_range'] = [round(min(r['ms'] for r in ev), 2), round(max(r['ms'] for r in ev), 2)]
f['eval_fill_range'] = [round(min(r['fill'] for r in ev), 3), round(max(r['fill'] for r in ev), 3)]

# 同类近邻率
same = [nn[r['file']]['nn1_cat'] == r['category'] for r in ev]
f['nn1_same_class_rate'] = round(sum(same) / len(same), 3)
by = defaultdict(list)
for r in ev:
    by[r['category']].append(nn[r['file']]['nn1_cat'] == r['category'])
f['nn1_same_class_rate_by_class'] = {k: round(sum(v) / len(v), 3) for k, v in by.items()}
# 训练用：本机池内近邻距离中位
f['nn1_dist_median'] = round(st.median(float(nn[r['file']]['nn1_d'] or 0) for r in ev), 3)

# 规则池
d1 = [float(pool_by_q[r['file']][0]['dist']) for r in q]
d12 = [float(pool_by_q[r['file']][-1]['dist']) for r in q]
f['rule_pool_rank1_dist'] = {'min': round(min(d1), 3), 'median': round(st.median(d1), 3), 'max': round(max(d1), 3)}
f['rule_pool_rank12_dist'] = {'min': round(min(d12), 3), 'median': round(st.median(d12), 3), 'max': round(max(d12), 3)}
# 规则池里同类的比例（用 query 与 cand 的分类对不上：池里没存分类，改由清单补）
import os
cls = {}
inv_csv = Path(os.environ.get("PART_INVENTORY_CSV", str(ROOT.parent / "raw" / "d4" / "零件分类清单.csv")))
with inv_csv.open(
        encoding='utf-8-sig', newline='') as fh:
    ids = {r['文件编号']: r['零件大类'] for r in csv.DictReader(fh)}
qcls = {r['file']: r['category'] for r in q}
same_cnt = 0
for r in q:
    for p in pool_by_q[r['file']]:
        if ids.get(p['cand_file_id']) == qcls[r['file']]:
            same_cnt += 1
f['rule_pool_same_class_share'] = round(same_cnt / max(len(pool), 1), 3)

# 查询集分布
f['q_total'] = len(q)
f['q_by_class'] = dict(Counter(r['category'] for r in q))
f['q_by_tag'] = dict(Counter(t for r in q for t in r['tags'].split('/')))
f['q_iso'] = sum(1 for r in q if r['iso'] == '1')
f['q_planar'] = sum(1 for r in q if 'planar_only' in r['tags'])
f['q_cone'] = sum(1 for r in q if 'cone' in r['tags'])
f['q_boundary'] = sum(1 for r in q if 'boundary' in r['tags'])
f['q_faces_median'] = st.median(int(r['faces']) for r in q)

# 工作量
pairs = 50 * 27
f['workload'] = {'queries': 50, 'pairs_per_query': 27, 'pairs': pairs,
                 'two_annotators': pairs * 2,
                 'hours_at_10s_each': round(pairs * 2 * 10 / 3600, 1)}

(ROOT / 'facts.json').write_text(json.dumps(f, ensure_ascii=False, indent=2), encoding='utf-8')
lines = []
for k, v in f.items():
    lines.append(f'{k}: {v}')
(ROOT / 'facts.txt').write_text('\n'.join(lines), encoding='utf-8')
print('\n'.join(lines))

