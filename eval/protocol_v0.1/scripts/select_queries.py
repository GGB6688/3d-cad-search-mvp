"""⑨ 评测口径草案 · 支撑脚本 2：预选评测查询件 + 规则候选池。

选择口径（写进交付文档 §4）：
  覆盖五类 → 类内分三档（典型 / 边界 / 结构特殊）→ 孤立件单列
  每档用文件哈希排序取前若干，种子固定，结果可复现
规则候选池（写进 §5.2）：
  用 ④ 的全库外形特征（长中比、中短比、填充率、圆柱面数）算近邻 top-15，
  只作为标注候选池的"种子"之一，不当作真值，也不当作检索结果。
"""
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
RAW = ROOT.parent / 'raw'
D5 = RAW / 'd5' / '⑤子集构建_交付'
FEAT = RAW / 'd4' / '④号零件分类提交版_20261117' / '技术附件' / '分类特征明细.csv'

SEED = 20261117
QUOTA = {'块状类': 12, '薄板类': 9, '细长类': 8, '环套类': 1, '其他或待确认': 20}


def h(name):
    return hashlib.sha256(f'{SEED}:{name}'.encode()).hexdigest()


def load_eval():
    rows = list(csv.DictReader((ROOT / 'parts_features.csv').open(encoding='utf-8-sig')))
    ev = [r for r in rows if r['subset'] == 'eval']
    nn = {r['file']: r for r in csv.DictReader((ROOT / 'local_nn.csv').open(encoding='utf-8-sig'))}
    for r in ev:
        for k in ('lm', 'ms', 'fill'):
            r[k] = float(r[k])
        r['faces'] = int(r['faces'])
        r['n_cyl'] = int(r['n_cyl'])
        r['n_cone'] = int(r['n_cone'])
        r['n_torus'] = int(r['n_torus'])
        r['n_plane'] = int(r['n_plane'])
        r['r_distinct'] = int(r['r_distinct'])
        r['r_max'] = float(r['r_max']) if r['r_max'] else 0.0
        r['iso'] = int(nn[r['file']]['n_within_0.50']) == 0
        r['n_near'] = int(nn[r['file']]['n_within_0.50'])
        r['nn1'] = nn[r['file']]['nn1']
        r['nn1_d'] = float(nn[r['file']]['nn1_d'] or 0)
    return ev


def medians(ev):
    out = {}
    for cat in QUOTA:
        sub = [r for r in ev if r['category'] == cat]
        out[cat] = {'lm': float(np.median([r['lm'] for r in sub])),
                    'ms': float(np.median([r['ms'] for r in sub])),
                    'fill': float(np.median([r['fill'] for r in sub]))}
    return out


def tag(r, med):
    """给每件打一个"档"标签，用于配额内分层取件。"""
    tags = []
    if r['iso']:
        tags.append('isolated')
    if r['n_cyl'] == 0 and r['n_cone'] == 0 and r['n_torus'] == 0:
        tags.append('planar_only')
    if r['n_cone'] > 0:
        tags.append('cone')
    if r['n_cyl'] >= 4 and r['r_distinct'] >= 3:
        tags.append('multi_cyl')
    cat = r['category']
    if cat == '块状类' and (r['lm'] >= 2.25 or r['fill'] <= 0.30):
        tags.append('boundary')
    if cat == '薄板类' and r['ms'] <= 4.6:
        tags.append('boundary')
    if cat == '细长类' and r['lm'] <= 3.35:
        tags.append('boundary')
    if cat == '其他或待确认':
        if r['fill'] <= 0.12:
            tags.append('thin_frame')
        if r['lm'] >= 1.9:
            tags.append('long_combo')
    if not tags:
        tags.append('typical')
    return tags


def describe(r, med):
    """生成人类可读的选取理由（中文），供交付清单直接使用。"""
    bits = [f"面 {r['faces']}（平面 {r['n_plane']}/圆柱 {r['n_cyl']}/锥 {r['n_cone']}）",
            f"L/M {r['lm']:.2f}、M/S {r['ms']:.2f}、填充率 {r['fill']:.3f}"]
    if r['n_cyl']:
        bits.append(f"半径 {r['r_max']:.2f}，不同半径 {r['r_distinct']} 种")
    if r['iso']:
        bits.append('本机 561 件池内无 0.5 内近邻（孤立件，需全库确认是否存在同类）')
    elif r['n_near'] <= 2:
        bits.append(f'本机池内近邻仅 {r["n_near"]} 个')
    else:
        bits.append(f'本机池内近邻 {r["n_near"]} 个')
    if 'planar_only' in r['tags']:
        bits.append('纯平面件：无圆柱/锥面，用于检验"只看外形轮廓"的召回')
    if 'cone' in r['tags']:
        bits.append('含圆锥面：回转特征判定压力点')
    if 'multi_cyl' in r['tags']:
        bits.append('多孔多半径：结构判别压力点')
    if 'boundary' in r['tags']:
        bits.append('贴近 ④ 号阈值：分类本身可能被复议')
    if 'thin_frame' in r['tags']:
        bits.append('低填充率：薄壁/框架型')
    if 'long_combo' in r['tags']:
        bits.append('长条组合形：介于细长类与其他类之间')
    if r['category'] == '环套类':
        bits.append('评测集唯一环套件，稀缺类单点')
    return '；'.join(bits)


def pick(ev, cat, quota, med):
    sub = [r for r in ev if r['category'] == cat]
    for r in sub:
        r['tags'] = tag(r, med[cat])
    # 优先级：先把必须覆盖的结构档占掉，再用典型件补齐
    pri = []
    def take(pred, k, why):
        got = [r for r in sorted(sub, key=lambda r: h(r['file'])) if pred(r) and r not in pri][:k]
        for r in got:
            r['pick_why'] = why
            pri.append(r)

    if cat == '块状类':
        take(lambda r: 'planar_only' in r['tags'], 2, '纯平面块状，典型外形')
        take(lambda r: 'cone' in r['tags'], 2, '含锥面块状')
        take(lambda r: 'boundary' in r['tags'], 3, '块状边界件（长/短接近 2.5 或填充率接近 0.25）')
        take(lambda r: 'isolated' in r['tags'], 1, '低线索块状件（本机池内无近邻，全库是否有同类待确认）')
    elif cat == '薄板类':
        take(lambda r: 'boundary' in r['tags'], 2, '薄板边界件（中/短接近 4）')
        take(lambda r: 'isolated' in r['tags'], 1, '低线索薄板件（本机池内无近邻）')
        take(lambda r: 'planar_only' in r['tags'], 1, '纯平面薄板')
        take(lambda r: r['n_cyl'] >= 4, 2, '多孔薄板')
    elif cat == '细长类':
        take(lambda r: 'boundary' in r['tags'], 2, '细长边界件（长/中接近 3）')
        take(lambda r: 'planar_only' in r['tags'], 2, '纯平面细长件')
        take(lambda r: 'isolated' in r['tags'], 1, '低线索细长件（本机池内无近邻）')
        take(lambda r: r['fill'] >= 0.5, 1, '高填充细长件（近方形截面）')
    elif cat == '环套类':
        take(lambda r: True, 1, '评测集唯一环套件')
    elif cat == '其他或待确认':
        take(lambda r: 'multi_cyl' in r['tags'], 5, '多孔多半径组合件（结构判别压力点）')
        take(lambda r: 'thin_frame' in r['tags'], 5, '低填充薄壁/框架件')
        take(lambda r: 'cone' in r['tags'], 4, '含锥面回转组合件')
        take(lambda r: 'long_combo' in r['tags'], 3, '长条组合件（与细长类交界）')
        take(lambda r: 'isolated' in r['tags'], 1, '低线索组合件（本机池内无近邻）')
    # 补齐：靠类中位数最近且未入选的；低线索件不参与补齐，避免"无解查询"占比过高
    rest = [r for r in sub if r not in pri and not (r['iso'] and cat != '环套类')]
    rest.sort(key=lambda r: abs(math.log(r['lm']) - math.log(med[cat]['lm']))
              + abs(math.log(r['ms']) - math.log(med[cat]['ms']))
              + abs(r['fill'] - med[cat]['fill']))
    for r in rest:
        if len(pri) >= quota:
            break
        r['pick_why'] = '类内典型件（外形比例与填充率接近该类中位）'
        pri.append(r)
    return pri[:quota]


def rule_pool(queries):
    """用全库外形特征算规则近邻，作为标注候选池种子。"""
    print('读全库特征明细 ...')
    ids, L, M, S, LM, MS, FILL, CYL = [], [], [], [], [], [], [], []
    with FEAT.open(encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            try:
                lm = float(r['long_middle_ratio']); ms = float(r['middle_short_ratio'])
                fill = float(r['oriented_box_fill']); cyl = int(r['cylinder_faces'] or 0)
                long_ = float(r['long_mm']); mid = float(r['middle_mm']); short = float(r['short_mm'])
            except (ValueError, TypeError):
                continue
            ids.append(r['file_id']); L.append(long_); M.append(mid); S.append(short)
            LM.append(math.log(max(lm, 1e-3))); MS.append(math.log(max(ms, 1e-3)))
            FILL.append(math.log(max(fill, 1e-3) + 1e-3)); CYL.append(math.log1p(cyl))
    X = np.array([LM, MS, FILL, CYL]).T
    print('全库可用特征行:', len(ids))
    X = (X - X.mean(0)) / (X.std(0) + 1e-9)
    # 只保留候选可用（特征明细只含 99,801 行候选取样池）
    out = []
    for q in queries:
        qv = np.array([math.log(max(q['lm'], 1e-3)), math.log(max(q['ms'], 1e-3)),
                       math.log(max(q['fill'], 1e-3) + 1e-3), math.log1p(q['n_cyl'])])
        body = (X - qv) ** 2
        d = np.sqrt(body.sum(1)) / 2.0
        order = np.argsort(d)
        rank = 0
        for j in order:
            fid = ids[j]
            if fid == q['file_id_of_query']:
                continue
            rank += 1
            if rank > 15:
                break
            out.append({'query': q['file'], 'rank': rank, 'cand_file_id': fid,
                        'dist': round(float(d[j]), 3),
                        'cand_L': round(L[j], 3), 'cand_M': round(M[j], 3), 'cand_S': round(S[j], 3)})
    return out


def main():
    ev = load_eval()
    med = medians(ev)
    chosen = []
    for cat, quota in QUOTA.items():
        got = pick(ev, cat, quota, med)
        print(cat, 'quota', quota, 'got', len(got))
        chosen.extend(got)
    chosen.sort(key=lambda r: (list(QUOTA).index(r['category']), h(r['file'])))

    rows = []
    for i, r in enumerate(chosen, 1):
        rows.append(dict(
            no=i, file=r['file'], category=r['category'], rule=r['rule'], quality=r['quality'],
            faces=r['faces'], n_plane=r['n_plane'], n_cyl=r['n_cyl'], n_cone=r['n_cone'],
            n_torus=r['n_torus'], r_distinct=r['r_distinct'],
            r_max=round(r['r_max'], 3) if r['r_max'] else '',
            lm=round(r['lm'], 3), ms=round(r['ms'], 3), fill=round(r['fill'], 3),
            long_mm=round(float(r['long_mm']), 3), mid_mm=round(float(r['mid_mm']), 3),
            short_mm=round(float(r['short_mm']), 3), size_kb=r['size_kb'],
            tags='/'.join(r['tags']), pick=r['pick_why'], local_near=r['n_near'], iso=int(r['iso']),
            nn1=r['nn1'], nn1_d=r['nn1_d'], reason=describe(r, med), sha=r['sha'],
        ))
    out_csv = ROOT / 'query_selection.csv'
    with out_csv.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print('写出', out_csv, len(rows))

    stats = {
        'total': len(rows),
        'by_category': {c: sum(1 for r in rows if r['category'] == c) for c in QUOTA},
        'by_tag': {},
        'isolated': sum(r['iso'] for r in rows),
        'planar_only': sum(1 for r in rows if 'planar_only' in r['tags']),
        'with_cone': sum(1 for r in rows if 'cone' in r['tags']),
    }
    for r in rows:
        for t in r['tags'].split('/'):
            stats['by_tag'][t] = stats['by_tag'].get(t, 0) + 1
    (ROOT / 'selection_stats.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding='utf-8')

    # 规则池：query 的 file_id 需要用 分类清单 的 文件编号 对齐，这里用 archive_path 反查
    idmap = {}
    with (RAW / 'd4' / '④号零件分类提交版_20261117' / '零件分类清单.csv').open(
            encoding='utf-8-sig', newline='') as f:
        want = {r['file'] for r in rows}
        for row in csv.DictReader(f):
            if row['文件名'] in want:
                idmap[row['文件名']] = row['文件编号']
    qs = [{'file': r['file'], 'file_id_of_query': idmap.get(r['file'], ''),
           'lm': r['lm'], 'ms': r['ms'], 'fill': r['fill'], 'n_cyl': r['n_cyl']} for r in rows]
    pool = rule_pool(qs)
    with (ROOT / 'rule_pool.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(pool[0].keys()))
        w.writeheader()
        w.writerows(pool)
    print('写出 rule_pool.csv', len(pool))
    (ROOT / 'selection_stats.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

