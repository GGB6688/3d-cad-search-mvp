"""⑨ 评测口径草案 · 支撑脚本 1：为 561 个本机可判定零件建立结构指纹。

输入：
  ④ 零件分类清单.csv（全量 10 万行，含外形特征与质量状态）
  ⑤ 三个子集目录下的 .stp 文件
输出：
  work/parts_features.csv      561 行，外形特征 + 面类型构成 + 圆柱半径统计
  work/local_nn.csv            200 个评测件各自在本机池内的近邻（仅用于抽样质控，不作真值）
"""
import csv
import json
import math
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
RAW = ROOT.parent / 'raw'
D5 = RAW / 'd5' / '⑤子集构建_交付'
INVENTORY = RAW / 'd4' / '④号零件分类提交版_20261117' / '零件分类清单.csv'

SUBSETS = {'debug': '调试', 'algo': '算法实验', 'eval': '评测'}

SURFACES = [
    ('PLANE', 'plane'),
    ('CYLINDRICAL_SURFACE', 'cyl'),
    ('CONICAL_SURFACE', 'cone'),
    ('TOROIDAL_SURFACE', 'torus'),
    ('SPHERICAL_SURFACE', 'sphere'),
]

RE_ADV = re.compile(r'=\s*ADVANCED_FACE\s*\(')
RE_SOLID = re.compile(r'=\s*MANIFOLD_SOLID_BREP\s*\(')
RE_RAD = re.compile(r'CYLINDRICAL_SURFACE\s*\(\s*\'[^\']*\'\s*,\s*#\d+\s*,\s*([0-9Ee.+-]+)\s*\)')
RE_BSPL = re.compile(r'=\s*B_SPLINE_SURFACE(_WITH_KNOTS)?\s*\(')


def step_signature(path):
    """从 STEP 文本里读面类型构成与圆柱半径，返回 dict。不依赖几何内核。"""
    text = path.read_text(encoding='latin-1', errors='replace')
    face_table = text.split('DATA;', 1)[-1]
    sig = {
        'n_adv_face': len(RE_ADV.findall(face_table)),
        'n_solid': len(RE_SOLID.findall(face_table)),
        'n_bspline': len(RE_BSPL.findall(face_table)),
    }
    for token, key in SURFACES:
        sig['n_' + key] = len(re.findall(r'=\s*' + token + r'\s*\(', face_table))
    radii = []
    for m in RE_RAD.finditer(face_table):
        try:
            r = float(m.group(1))
        except ValueError:
            continue
        if r > 0:
            radii.append(r)
    radii.sort()
    sig['n_cyl_radius'] = len(radii)
    sig['r_min'] = radii[0] if radii else ''
    sig['r_max'] = radii[-1] if radii else ''
    sig['r_med'] = radii[len(radii) // 2] if radii else ''
    sig['r_distinct'] = len({round(r, 2) for r in radii}) if radii else 0
    return sig


def load_inventory(keep):
    """只保留需要的 561 个文件名，避免把 38MB 全表读进内存再筛。"""
    out = {}
    with INVENTORY.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            name = row['文件名']
            if name in keep:
                out[name] = row
    return out


def main():
    manifest = {}
    for key, cn in SUBSETS.items():
        with (D5 / cn / '子集清单.csv').open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                manifest[row['文件名']] = (key, cn, int(row['序号']))
    names = set(manifest)
    print('子集文件数:', len(names))

    inv = load_inventory(names)
    print('在分类清单中命中:', len(inv))
    missing = names - set(inv)
    if missing:
        print('警告：清单未命中', sorted(missing)[:5], '共', len(missing))

    rows = []
    for name in sorted(names):
        key, cn, idx = manifest[name]
        ir = inv.get(name, {})
        path = D5 / cn / name
        sig = step_signature(path) if path.exists() else {}
        faces = sig.get('n_adv_face') or int(ir.get('面数') or 0)
        n_cyl = sig.get('n_cyl', 0)
        n_torus = sig.get('n_torus', 0)
        n_cone = sig.get('n_cone', 0)
        n_plane = sig.get('n_plane', 0)
        n_bspl = sig.get('n_bspline', 0)
        rows.append(dict(
            subset=key, subset_cn=cn, seq=idx, file=name,
            category=ir.get('零件大类', ''), rule=ir.get('分类规则', ''),
            quality=ir.get('质量状态', ''), review_reason=ir.get('需人工复核原因', ''),
            dup_ref=ir.get('重复指向', ''), sha=ir.get('SHA256', ''),
            size_kb=ir.get('文件大小KB', ''), faces=faces,
            long_mm=ir.get('外形长尺寸mm', ''), mid_mm=ir.get('外形中尺寸mm', ''),
            short_mm=ir.get('外形短尺寸mm', ''),
            lm=float(ir.get('长中比') or 'nan'), ms=float(ir.get('中短比') or 'nan'),
            fill=float(ir.get('包围盒填充率') or 'nan'),
            n_plane=n_plane, n_cyl=n_cyl, n_cone=n_cone, n_torus=n_torus,
            n_sphere=sig.get('n_sphere', 0), n_bspline=n_bspl,
            n_cyl_radius=sig.get('n_cyl_radius', 0), r_min=sig.get('r_min', ''),
            r_max=sig.get('r_max', ''), r_med=sig.get('r_med', ''),
            r_distinct=sig.get('r_distinct', 0),
            n_solid=sig.get('n_solid', ''),
            cyl_frac=round(n_cyl / faces, 4) if faces else '',
            tor_frac=round(n_torus / faces, 4) if faces else '',
            bspline_frac=round(n_bspl / faces, 4) if faces else '',
            in_ring_inner=ir.get('需人工复核原因', ''),
        ))

    # 环套类判定用的原始特征不在分类清单里，从技术附件特征明细补
    feat = {}
    with (RAW / 'd4' / '④号零件分类提交版_20261117' / '技术附件' / '分类特征明细.csv').open(
            encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            # 只有命中子集的才留，file_id 与文件名无直接对应，用 archive_path 映射
            feat[row['archive_path'].split('/')[-1]] = row
    for r in rows:
        fr = feat.get(r['file'], {})
        for src, dst in [('cylinder_faces', 'f_cyl'), ('full_inner_cylinders', 'f_inner'),
                         ('full_outer_cylinders', 'f_outer'), ('ring_evidence', 'f_ring'),
                         ('ring_inner_radius_mm', 'f_r_in'), ('ring_outer_radius_mm', 'f_r_out'),
                         ('volume_mm3', 'f_vol'), ('feature_status', 'f_status')]:
            r[dst] = fr.get(src, '')

    out_csv = ROOT / 'parts_features.csv'
    with out_csv.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print('写出', out_csv, len(rows))

    # ---------- 本机池内近邻（仅抽样质控用） ----------
    def vec(r):
        return np.array([
            math.log(max(r['lm'], 1e-3)), math.log(max(r['ms'], 1e-3)),
            math.log(max(r['fill'], 1e-3) + 1e-3), float(r['cyl_frac'] or 0),
            float(r['tor_frac'] or 0), float(r['bspline_frac'] or 0),
            math.log1p(r['faces'] or 0), math.log1p(r['r_distinct'] or 0),
        ])

    V = np.array([vec(r) for r in rows])
    V = (V - V.mean(0)) / (V.std(0) + 1e-9)
    D = np.sqrt(((V[:, None, :] - V[None, :, :]) ** 2).sum(-1)) / math.sqrt(V.shape[1])
    nn_rows = []
    eval_idx = [i for i, r in enumerate(rows) if r['subset'] == 'eval']
    for i in eval_idx:
        order = [j for j in np.argsort(D[i]) if j != i][:5]
        nn_rows.append({
            'file': rows[i]['file'], 'category': rows[i]['category'],
            'n_within_0.30': int((D[i] < 0.30).sum()) - 1,
            'n_within_0.50': int((D[i] < 0.50).sum()) - 1,
            'n_within_0.80': int((D[i] < 0.80).sum()) - 1,
            'nn1': rows[order[0]]['file'] if order else '',
            'nn1_cat': rows[order[0]]['category'] if order else '',
            'nn1_d': round(float(D[i][order[0]]), 3) if order else '',
            'nn1_gap': round(float(D[i][order[1]] - D[i][order[0]]), 3) if len(order) > 1 else '',
        })
    with (ROOT / 'local_nn.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(nn_rows[0].keys()))
        w.writeheader()
        w.writerows(nn_rows)
    print('写出 local_nn.csv', len(nn_rows))

    stats = {
        'files': len(rows),
        'by_subset': {k: sum(1 for r in rows if r['subset'] == k) for k in SUBSETS},
        'by_category_eval': {},
        'quality': {},
        'face_count_eval': {},
        'surface_mix_eval': {},
        'missing_geometry': [r['file'] for r in rows if not r['faces']],
    }
    for r in rows:
        if r['subset'] == 'eval':
            stats['by_category_eval'][r['category']] = stats['by_category_eval'].get(r['category'], 0) + 1
    for r in rows:
        stats['quality'][r['quality']] = stats['quality'].get(r['quality'], 0) + 1
    ev = [r for r in rows if r['subset'] == 'eval']
    fs = sorted(r['faces'] for r in ev)
    if fs:
        stats['face_count_eval'] = {'min': fs[0], 'p25': fs[len(fs) // 4], 'median': fs[len(fs) // 2],
                                    'p75': fs[3 * len(fs) // 4], 'max': fs[-1]}
    stats['surface_mix_eval'] = {
        'has_cyl': sum(1 for r in ev if r['n_cyl']),
        'has_torus': sum(1 for r in ev if r['n_torus']),
        'has_cone': sum(1 for r in ev if r['n_cone']),
        'has_bspline': sum(1 for r in ev if r['n_bspline']),
        'all_planar': sum(1 for r in ev if r['n_cyl'] == 0 and r['n_torus'] == 0 and r['n_cone'] == 0),
    }
    (ROOT / 'features_stats.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
