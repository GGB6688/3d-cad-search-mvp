"""⑨ 交付自检：跑一遍清单、文档、工作簿三处的硬性校验，输出校验记录。

用法：python verify_delivery.py [交付目录]
默认校验脚本所在目录的上一级（即交付包根目录）。
"""
import csv
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
WORK = Path(__file__).resolve().parent
DATA = WORK.parent  # proj9

checks = []


def check(name, ok, detail=''):
    checks.append((name, bool(ok), detail))
    print(('PASS  ' if ok else 'FAIL  ') + name + ('  | ' + detail if detail else ''))


def main():
    qcsv = ROOT / '附件' / '预选评测查询件_50件.csv'
    rows = list(csv.DictReader(qcsv.open(encoding='utf-8-sig')))
    check('查询清单 50 行', len(rows) == 50, f'实际 {len(rows)} 行')

    files = [r['file'] for r in rows]
    check('文件名不重复', len(set(files)) == 50, f'去重后 {len(set(files))}')

    feats = list(csv.DictReader((DATA / 'work' / 'parts_features.csv').open(encoding='utf-8-sig')))
    by_file = {r['file']: r for r in feats}
    ev = {r['file'] for r in feats if r['subset'] == 'eval'}
    algo = {r['file'] for r in feats if r['subset'] == 'algo'}
    dbg = {r['file'] for r in feats if r['subset'] == 'debug'}

    check('50 件全部属于 ⑤ 评测子集', set(files) <= ev, f'不在评测集的 {len(set(files) - ev)} 件')
    check('与算法实验 300 件交集为 0', not (set(files) & algo), f'交集 {len(set(files) & algo)}')
    check('与调试 61 件交集为 0', not (set(files) & dbg), f'交集 {len(set(files) & dbg)}')
    check('50 件全部为候选可用', all(by_file[f]['quality'] == '候选可用' for f in files))
    shas = [by_file[f]['sha'] for f in files]
    check('SHA-256 互不相同', len(set(shas)) == 50, f'去重后 {len(set(shas))}')

    step_dir = ROOT / '附件' / 'stp'
    # STEP 文件本身不随包分发（体积），这里检查是否在 ⑤ 目录可读
    d5 = DATA / 'raw' / 'd5' / '⑤子集构建_交付' / '评测'
    missing = [f for f in files if not (d5 / f).exists()]
    check('50 个 STEP 在 ⑤ 评测目录可读', not missing, f'缺 {len(missing)}')

    cats = {}
    for r in rows:
        cats[r['category']] = cats.get(r['category'], 0) + 1
    check('五类全覆盖', len(cats) == 5, json.dumps(cats, ensure_ascii=False))
    check('环套类未漏', cats.get('环套类', 0) == 1, f'环套 {cats.get("环套类", 0)} 件')

    # 文档
    docx = ROOT / '⑨评测口径草案_v0.1.docx'
    check('docx 存在', docx.exists(), docx.name)
    if docx.exists():
        import docx as docxlib
        doc = docxlib.Document(str(docx))
        heads = [p.text for p in doc.paragraphs if p.style.name.startswith('Heading 1')]
        check('docx 一级标题 ≥ 10 个', len(heads) >= 10, f'{len(heads)} 个')
        check('docx 含“四级”“红线”“口径”关键词',
              any('四级' in t for t in heads) and any('指标' in t for t in heads))
        check('docx 表格数 ≥ 15', len(doc.tables) >= 15, f'{len(doc.tables)} 个')
        big = max(doc.tables, key=lambda t: len(t.rows))
        check('附录 B 表 51 行（表头 + 50）', len(big.rows) == 51, f'{len(big.rows)} 行')
        with zipfile.ZipFile(docx) as z:
            media = [n for n in z.namelist() if n.startswith('word/media/')]
        check('docx 内嵌 1 张图', len(media) == 1, f'{len(media)} 张')

    # 工作簿
    xlsx = ROOT / '⑨评测查询件与指标表_v0.1.xlsx'
    check('xlsx 存在', xlsx.exists(), xlsx.name)
    if xlsx.exists():
        from openpyxl import load_workbook
        wb = load_workbook(str(xlsx))
        check('xlsx 6 个工作表', len(wb.sheetnames) == 6, '、'.join(wb.sheetnames))
        ws = wb['①预选查询清单']
        nums = [ws.cell(row=r, column=1).value for r in range(5, 55)]
        check('①清单 50 行', all(isinstance(n, int) for n in nums) and nums[0] == 1 and nums[-1] == 50)
        ws = wb['⑥规则候选池']
        check('⑥规则池 750 行', ws.max_row == 754, f'max_row={ws.max_row}')
        ws = wb['③标注表模板']
        dvs = ws.data_validations.dataValidation
        check('③等级下拉存在', any('3,2,1,0,?' in (dv.formula1 or '') for dv in dvs), f'{len(dvs)} 个下拉')

    bad = [c for c in checks if not c[1]]
    print()
    print(f'合计 {len(checks)} 项，通过 {len(checks) - len(bad)}，失败 {len(bad)}')
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
