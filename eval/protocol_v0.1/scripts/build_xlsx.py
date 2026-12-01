"""⑨ 交付物 1：评测查询件与指标表（xlsx）。

工作表：
  ①预选查询清单  50 件查询的完整字段
  ②分层与覆盖    配额、结构覆盖、与 ⑤ 各子集的互斥核验
  ③标注表模板    双人盲标用的空表（含下拉、着色、示例行）
  ④口径速查      四级标准 + 三看一查 + 3×3 矩阵 + 禁止项
  ⑤指标定义      9 个指标 + 门槛 + 红线
  ⑥规则候选池    50 × 15 的外形特征近邻（池化种子，非真值）
"""
import csv
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / 'out'
OUT.mkdir(exist_ok=True)
XLSX = OUT / '⑨评测查询件与指标表_v0.1.xlsx'

NAVY = '1F3864'
BLUE = '2E75B6'
LIGHT = 'DEEAF6'
WHITE = 'FFFFFF'
RED = 'C00000'

FONT = '微软雅黑'
thin = Side(style='thin', color='BFBFBF')
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)


def set_widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def title_row(ws, text, ncol, sub=''):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncol)
    c = ws.cell(row=1, column=1, value=text)
    c.font = Font(name=FONT, size=14, bold=True, color=NAVY)
    c.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[1].height = 28
    if sub:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncol)
        c = ws.cell(row=2, column=1, value=sub)
        c.font = Font(name=FONT, size=9, color='595959')
        c.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
        ws.row_dimensions[2].height = 34


def section(ws, row, text, ncol, color=BLUE):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncol)
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(name=FONT, size=11, bold=True, color=NAVY)
    c.fill = PatternFill('solid', fgColor=LIGHT)
    c.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[row].height = 24


def put_row(ws, row, spans, values, fill=None, bold=False, size=10, wrap=True,
            color=None, height=None, align='center'):
    for (c1, c2), val in zip(spans, values):
        if c2 > c1:
            ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c2)
        for c in range(c1, c2 + 1):
            cell = ws.cell(row=row, column=c)
            cell.border = BORDER
            cell.font = Font(name=FONT, size=size, bold=bold,
                             color=color if color else (WHITE if fill == NAVY else '000000'))
            cell.fill = PatternFill('solid', fgColor=fill) if fill else PatternFill()
        cell = ws.cell(row=row, column=c1, value=val)
        cell.alignment = Alignment(horizontal=align, vertical='center', wrap_text=wrap)
    if height:
        ws.row_dimensions[row].height = height


def main():
    q = list(csv.DictReader((ROOT / 'query_selection.csv').open(encoding='utf-8-sig')))
    pool = list(csv.DictReader((ROOT / 'rule_pool.csv').open(encoding='utf-8-sig')))
    facts = json.loads((ROOT / 'facts.json').read_text(encoding='utf-8'))

    SHORT = {'boundary': '边界', 'isolated': '低线索', 'planar_only': '纯平面', 'cone': '锥面',
             'multi_cyl': '多孔', 'thin_frame': '薄壁', 'long_combo': '长条', 'typical': '典型'}

    def short_tag(r):
        if r['category'] == '环套类':
            return '稀缺'
        tags = r['tags'].split('/')
        for k in ('boundary', 'isolated', 'planar_only', 'cone', 'multi_cyl', 'thin_frame', 'long_combo'):
            if k in tags:
                return SHORT[k]
        return '典型'

    wb = Workbook()

    # ================= ① 预选查询清单 =================
    ws = wb.active
    ws.title = '①预选查询清单'
    ws.sheet_view.zoomScale = 85
    title_row(ws, '⑨ 评测查询件预选清单 · 50 件（v0.1）', 19,
              '全部取自 ⑤ 评测子集（200 件），与算法实验 300 件、调试 61 件零交集。“本机近邻”= 在本机可判定的 561 件内、'
              '标准化特征距离 0.5 以内的件数，仅用于抽样质控，不是真值。等级与真值须按《⑨评测口径草案》§2–§5 人工标注。')
    headers = ['序号', '文件名', '零件大类', '选取档', '选取理由', '外形长mm', '外形中mm', '外形短mm',
               'L/M', 'M/S', '填充率', '面数', '平面', '圆柱', '锥面', '不同半径数', '主半径mm',
               '本机近邻', '逐件判定线索']
    hrow = 4
    for i, h in enumerate(headers, 1):
        c = ws.cell(row=hrow, column=i, value=h)
        c.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
        c.fill = PatternFill('solid', fgColor=NAVY)
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[hrow].height = 36
    for ri, r in enumerate(q):
        row = hrow + 1 + ri
        vals = [int(r['no']), r['file'], r['category'], short_tag(r), r['pick'],
                float(r['long_mm']), float(r['mid_mm']), float(r['short_mm']),
                float(r['lm']), float(r['ms']), float(r['fill']),
                int(r['faces']), int(r['n_plane']), int(r['n_cyl']), int(r['n_cone']),
                int(r['r_distinct']) if r['r_distinct'] else 0,
                float(r['r_max']) if r['r_max'] else None,
                int(r['local_near']), r['reason']]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=row, column=ci, value=v)
            c.font = Font(name=FONT, size=8.5)
            c.border = BORDER
            c.alignment = Alignment(horizontal='center' if ci not in (5, 19) else 'left',
                                    vertical='center', wrap_text=ci in (5, 19))
        for ci in (6, 7, 8, 9, 10, 17):
            ws.cell(row=row, column=ci).number_format = '0.00'
        ws.cell(row=row, column=11).number_format = '0.000'
        ws.row_dimensions[row].height = 46
    set_widths(ws, [5, 12.5, 10.5, 7, 26, 8, 8, 8, 6.5, 6.5, 7.5, 5.5, 5.5, 5.5, 5.5, 7.5, 8, 7.5, 62])
    ws.freeze_panes = ws.cell(row=hrow + 1, column=3)
    ws.auto_filter.ref = f'A{hrow}:S{hrow + len(q)}'

    # ================= ② 分层与覆盖 =================
    ws = wb.create_sheet('②分层与覆盖')
    title_row(ws, '⑨ 查询集分层、结构覆盖与互斥核验', 4,
              '数字由脚本从 ⑤ 子集清单与 ④ 分类清单直接算出，可复现。配额按“库占比 + 稀缺类保底 + 结构档覆盖”定，'
              '不按评测集占比等比分配。')
    set_widths(ws, [18, 15, 17, 62])

    put_row(ws, 4, [(1, 1), (2, 2), (3, 3), (4, 4)],
            ['口径', '评测集 200 件', '预选查询 50 件', '说明'], fill=NAVY, bold=True, height=28)
    rows = [
        ('块状类', 32, 12, '占库 15.8%，查询占 24%：略超采样，抵消“块状/其他”混淆（最近邻同类率仅 62.5%）'),
        ('薄板类', 18, 9, '占库 9.1%，查询占 18%：含 2 件贴阈值（M/S≈4.1–4.2）的边界件'),
        ('细长类', 14, 8, '占库 7.1%，查询占 16%：含 2 件纯平面长条、1 件高填充近方截面'),
        ('环套类', 1, 1, '全库仅 226 件，评测集仅 1 件 → 只能单点冒烟，不出统计结论'),
        ('其他或待确认', 135, 20, '占库 67.8%，查询占 40%：类内异质，按结构档（多孔/薄壁/锥面/长条）分摊'),
        ('合计', 200, 50, '—'),
    ]
    r = 5
    for row in rows:
        put_row(ws, r, [(1, 1), (2, 2), (3, 3), (4, 4)], list(row), size=9.5, height=40,
                align='left', bold=row[0] == '合计')
        for c in (2, 3):
            ws.cell(row=r, column=c).alignment = Alignment(horizontal='center', vertical='center')
        r += 1

    r += 1
    section(ws, r, '结构覆盖（50 件查询件）', 4)
    r += 1
    put_row(ws, r, [(1, 1), (2, 2), (3, 4)], ['维度', '50 件中的件数', '含义'], fill=BLUE, bold=True, height=26)
    cover = [
        ('含圆柱面', facts['q_total'] - facts['q_planar'], '主判据之一：孔、轴、回转壁'),
        ('纯平面（无圆柱/锥）', facts['q_planar'], '只靠外形轮廓也能判，用来检验系统“只看轮廓”的能力'),
        ('含圆锥面', facts['q_cone'], '回转特征判定压力点，容易与圆柱混淆'),
        ('贴 ④ 阈值（边界）', facts['q_boundary'], '分类本身可能被复议，口径要先顶住'),
        ('本机池内无近邻（低线索）', facts['q_iso'], '标注线索少；单独统计，不与常规件混算'),
        ('含自由曲面（B 样条）', 0, '本批评测集没有；若 ⑧ 检索到曲面件，按同一口径判但报告单列'),
    ]
    r += 1
    for row in cover:
        put_row(ws, r, [(1, 1), (2, 2), (3, 4)], list(row), size=9.5, height=32, align='left')
        ws.cell(row=r, column=2).alignment = Alignment(horizontal='center', vertical='center')
        r += 1

    r += 1
    section(ws, r, '与 ⑤ 三个子集的互斥核验', 4)
    r += 1
    put_row(ws, r, [(1, 1), (2, 2), (3, 4)], ['核验项', '结果', '做法'], fill=BLUE, bold=True, height=26)
    chk = [
        ('50 件 ∩ 算法实验 300 件', '0', '按文件名逐一比对'),
        ('50 件 ∩ 调试 61 件', '0', '按文件名逐一比对'),
        ('50 件全部属于候选可用', '是', '④ 质量状态=候选可用，已排除需复核 152 / 完全重复 47'),
        ('50 件无字节重复', '是', 'SHA-256 互不相同（查询清单第 20 列存完整 SHA，CSV 内有）'),
    ]
    r += 1
    for row in chk:
        put_row(ws, r, [(1, 1), (2, 2), (3, 4)], list(row), size=9.5, height=32, align='left')
        ws.cell(row=r, column=2).alignment = Alignment(horizontal='center', vertical='center')
        r += 1

    # ================= ③ 标注表模板 =================
    ws = wb.create_sheet('③标注表模板')
    title_row(ws, '⑨ 相似判定标注表 · 模板（双人盲标）', 10,
              '一行一对（查询件 × 候选件）。等级下拉：3 同族可替换 / 2 结构相似 / 1 外形相似 / 0 不相似 / ? 无法判定转仲裁。'
              '依据码：A 外形比例、B 结构构成、C 尺寸尺度、D 细节（孔位/倒角）、E 其他（须在备注写明）。'
              '两人各存一份，互不看对方；分歧全部进仲裁，不取平均。')
    head = ['判定编号', '查询件', '候选件', '系统名次', '候选来源', '相似等级', '依据码', '备注', '标注人', '标注时间']
    hrow = 4
    for i, h in enumerate(head, 1):
        c = ws.cell(row=hrow, column=i, value=h)
        c.font = Font(name=FONT, size=10, bold=True, color=WHITE)
        c.fill = PatternFill('solid', fgColor=NAVY)
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[hrow].height = 30
    demo = [
        ['D-0001', '00031561.stp', '00060773.stp', 3, '系统', 2, 'B', '示例：外形几乎同族，但面数少 15 个，主半径比 1.29', '甲', '2026-12-03'],
        ['D-0002', '00025919.stp', '00072973.stp', 5, '规则', 2, 'C', '示例：轮廓重合，孔半径差 4.8 倍，不可替换', '甲', '2026-12-03'],
        ['D-0003', '00010632.stp', '00049183.stp', 2, '系统', 2, 'B', '示例：同为圆管，长径比差 62%，结构相同', '乙', '2026-12-03'],
    ]
    r = hrow + 1
    for row in demo:
        for ci, v in enumerate(row, 1):
            c = ws.cell(row=r, column=ci, value=v)
            c.font = Font(name=FONT, size=10)
            c.border = BORDER
            c.alignment = Alignment(horizontal='center' if ci != 8 else 'left',
                                    vertical='center', wrap_text=True)
        ws.row_dimensions[r].height = 24
        r += 1
    for i in range(40):
        vals = [f'D-{i + 4:04d}', None, None, None, None, None, None, None, None, None]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=ci, value=v)
            c.font = Font(name=FONT, size=10)
            c.border = BORDER
            c.alignment = Alignment(horizontal='center' if ci != 8 else 'left', vertical='center')
        ws.row_dimensions[r].height = 22
        r += 1
    last = r - 1
    set_widths(ws, [10, 14, 14, 8, 9, 9, 7, 54, 9, 11])

    dv_lv = DataValidation(type='list', formula1='"3,2,1,0,?"', allow_blank=True,
                           showErrorMessage=True, errorTitle='等级只能是 3/2/1/0/?',
                           error='请从下拉选择：3 同族可替换、2 结构相似、1 外形相似、0 不相似、? 转仲裁')
    dv_src = DataValidation(type='list', formula1='"规则,系统,随机"', allow_blank=True)
    dv_code = DataValidation(type='list', formula1='"A,B,C,D,E"', allow_blank=True)
    for dv, col in ((dv_lv, 'F'), (dv_src, 'E'), (dv_code, 'G')):
        ws.add_data_validation(dv)
        dv.add(f'{col}{hrow + 1}:{col}{last + 200}')
    for val, color in (('3', 'C6EFCE'), ('2', 'E2EFDA'), ('1', 'FFEB9C'), ('0', 'FFC7CE'), ('?', 'D9D9D9')):
        ws.conditional_formatting.add(
            f'F{hrow + 1}:F{last + 200}',
            CellIsRule(operator='equal', formula=[f'"{val}"'], fill=PatternFill('solid', fgColor=color)))
    ws.freeze_panes = ws.cell(row=hrow + 1, column=1)

    # ================= ④ 口径速查 =================
    ws = wb.create_sheet('④口径速查')
    title_row(ws, '⑨ 相似判定速查（打印一页贴在显示器旁）', 10,
              '判一对最多五分钟；判不了就记 ?，不要猜 1。等级 3/2/1/0 对应“能不能替代、要改多少”。')
    set_widths(ws, [11, 19, 44, 26, 8, 2, 12, 12, 12, 12])

    put_row(ws, 4, [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5)],
            ['等级', '名称', '一句话判据', '业务语义', '权重'], fill=NAVY, bold=True, height=28)
    lv = [
        ('3', '同族可替换', '外形同族 + 结构构成相同 + 主半径比 ≤1.25 + 细节几乎一致', '缺料可直接顶替，顶多改个别孔', 7),
        ('2', '结构相似', '外形同族但结构有差，或结构相同但外形比例差 15%–50%', '同设计族变体，改动中等', 3),
        ('1', '外形相似', '看着像（轮廓/比例接近），但特征构成明显不同', '不能替代，只能借鉴', 1),
        ('0', '不相似', '其余', '—', 0),
    ]
    r = 5
    for row in lv:
        put_row(ws, r, [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5)], list(row), size=9.5, height=38, align='left')
        ws.cell(row=r, column=1).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=r, column=5).alignment = Alignment(horizontal='center', vertical='center')
        r += 1

    ws.merge_cells(start_row=4, start_column=7, end_row=4, end_column=10)
    c = ws.cell(row=4, column=7, value='3×3 矩阵：外形档 × 结构档')
    c.font = Font(name=FONT, size=10.5, bold=True, color=NAVY)
    c.fill = PatternFill('solid', fgColor=LIGHT)
    c.alignment = Alignment(horizontal='center', vertical='center')
    mx = [['', '结构同 S', '结构中 M', '结构异 D'],
          ['外形同 S', 'L3', 'L2', 'L1'],
          ['外形近 M', 'L2', 'L2', 'L1'],
          ['外形异 D', 'L2', 'L1', 'L0']]
    level_fill = {'L3': 'C6EFCE', 'L2': 'E2EFDA', 'L1': 'FFEB9C', 'L0': 'FFC7CE'}
    for i, row in enumerate(mx):
        rr = 5 + i
        for j, v in enumerate(row):
            col = 7 + j
            cell = ws.cell(row=rr, column=col, value=v)
            cell.border = BORDER
            cell.alignment = Alignment(horizontal='center', vertical='center')
            if i == 0 or j == 0:
                cell.fill = PatternFill('solid', fgColor=NAVY if (i == 0 and j == 0) else BLUE)
                cell.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
            else:
                cell.fill = PatternFill('solid', fgColor=level_fill[v])
                cell.font = Font(name=FONT, size=11, bold=True, color=NAVY)
        ws.row_dimensions[5 + i].height = 28

    section(ws, 10, '怎么查：三看一查', 10)
    put_row(ws, 11, [(1, 1), (2, 2), (3, 5)], ['步骤', '动作', '判据'], fill=BLUE, bold=True, height=24)
    steps = [
        ('1 看外形', '比 L/M、M/S、填充率三个数',
         '三项相对差都 ≤15% 且填充率差 ≤0.05 → 外形同族 S；都 ≤50% 且 ≤0.30 → 外形近 M；否则 外形异 D'),
        ('2 看结构', '比平面 / 圆柱 / 锥面的构成比例与数量',
         '类型相同、数量差 ≤1、比例差 ≤30% → 结构同 S；数量差 2–4 或比例差 30%–60% → 结构中 M；否则 结构异 D'),
        ('3 查矩阵', '用右侧 3×3 矩阵得基础级',
         '外形同+结构同=L3；外形同+结构中 / 外形近+结构同 / 外形近+结构中 / 外形异+结构同=L2；'
         '外形同+结构异 / 外形近+结构异 / 外形异+结构中=L1；外形异+结构异=L0'),
        ('4 扣修饰', '主半径比、镜像、整体缩放',
         '主半径比 >2 降一级；1.25–2 封顶 L2；镜像封顶 L2；仅整体缩放不降级，备注“缩放”'),
    ]
    r = 12
    for row in steps:
        put_row(ws, r, [(1, 1), (2, 2), (3, 5)], list(row), size=9, height=50, align='left')
        ws.cell(row=r, column=1).alignment = Alignment(horizontal='center', vertical='center')
        r += 1

    ws.merge_cells(start_row=17, start_column=1, end_row=17, end_column=10)
    c = ws.cell(row=17, column=1, value='禁止项：不得用文件名 / 文件大小 / SHA / 零件大类标签 / 压缩包路径作依据（这些是元数据，不是几何）；'
                                        '不得因为“同一大类”就给 ≥2；不得因为“池里没有更近的”就给 0；拿不准一律 ? 转仲裁，禁止默认给 1。')
    c.font = Font(name=FONT, size=9.5, bold=True, color=RED)
    c.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
    c.fill = PatternFill('solid', fgColor='FDE9E9')
    c.border = BORDER
    for col in range(1, 11):
        ws.cell(row=17, column=col).border = BORDER
    ws.row_dimensions[17].height = 58

    # ================= ⑤ 指标定义 =================
    ws = wb.create_sheet('⑤指标定义')
    title_row(ws, '⑨ 评测指标定义 · 9 项 + 5 条红线', 7,
              '门槛为初值，A9 首跑后按实际分布校准；校准前任何“通过/不通过”结论都必须标注“门槛为初值”。'
              '红线任一不满足即本次评测作废。')
    set_widths(ws, [6, 16, 46, 5, 28, 15, 6])
    mh = ['编号', '指标', '定义', 'K', '用途', '门槛初值', '责任']
    for i, h in enumerate(mh, 1):
        c = ws.cell(row=4, column=i, value=h)
        c.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
        c.fill = PatternFill('solid', fgColor=NAVY)
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[4].height = 26
    metrics = [
        ['M1', 'nDCG@10', '分级真值的位置敏感总体质量：DCG@10 / IDCG@10，增益 2^g−1', 10, '主指标：一句话说清“排序好不好”', '≥0.70', '乙'],
        ['M2', 'Recall@20（池内）', '池内判为 g≥2 的件，被排进前 20 的比例', 20, '覆盖能力；池外正例未知，报告须写“池内口径”', '≥0.60', '乙'],
        ['M3', 'P@10', '前 10 中 g≥2 的比例', 10, '前 10 可用率，业务方最直观', '≥0.70', '乙'],
        ['M4', 'MRR@10', '首个 g=3 的倒数名次；前 10 无 g=3 记 0', 10, '第一眼能不能用', '≥0.75', '乙'],
        ['M5', 'L3@10 命中率', '前 10 至少出现 1 个 g=3 的查询比例', 10, '按查询平均的“可用率”，抗单件波动', '≥70%', '乙'],
        ['M6', 'FPR@10', '前 10 中 g=0 的比例（按查询平均）', 10, '顶部误报，防止“什么都敢排前面”', '≤20%', '乙'],
        ['M7', '分层 nDCG@10', '按五大类、三档（典型/边界/低线索）、结构档分组重算 M1', 10, '定位弱项，避免总量掩盖小类崩盘', '无门槛（必报）', '乙'],
        ['M8', '稳定性 Jaccard', '同一查询连跑 3 次，前 10 两两 Jaccard 的最小值', 10, '索引与推理是否确定；A7 索引复用是否可信', '≥0.95', '乙'],
        ['M9', '泄露率', '结果中出现的查询件自身、字节重复件的条数', '—', '红线：非 0 则本次评测作废', '= 0', '甲'],
    ]
    r = 5
    for row in metrics:
        for ci, v in enumerate(row, 1):
            c = ws.cell(row=r, column=ci, value=v)
            c.border = BORDER
            c.font = Font(name=FONT, size=9)
            c.alignment = Alignment(horizontal='left' if ci in (2, 3, 5) else 'center',
                                    vertical='center', wrap_text=ci in (2, 3, 5))
        ws.row_dimensions[r].height = 40
        r += 1

    section(ws, r + 1, '红线（任一不满足，本次评测作废、不得对外汇报）', 7)
    r += 2
    put_row(ws, r, [(1, 1), (2, 3), (4, 7)], ['编号', '红线', '判定与处理'], fill=RED, bold=True, height=26)
    red = [
        ['R1', '自身出现在自身结果中', '必须 = 0。A9 的“排除自身”就是这个意思；出现 1 条即判定管线漏了过滤，重跑'],
        ['R2', '字节重复件（同 SHA）出现在结果中', '必须 = 0。若无法排除，须在结果里标出并在指标中剔除，且报告写明'],
        ['R3', '查询件与 ⑤ 算法实验/调试集有交集', '必须 = 0。有交集说明实验数据污染评测，整套结果作废'],
        ['R4', '标注一致性 κ < 0.5', '真值不可信，指标再漂亮也不能用；回炉改口径'],
        ['R5', '未做随机负样本', '精度不可解释（不知道“偶然相似”的基线有多高）；补齐随机池后重算'],
    ]
    r += 1
    for row in red:
        put_row(ws, r, [(1, 1), (2, 3), (4, 7)], row, size=9, height=30, align='left')
        ws.cell(row=r, column=1).alignment = Alignment(horizontal='center', vertical='center')
        r += 1

    # ================= ⑥ 规则候选池 =================
    ws = wb.create_sheet('⑥规则候选池')
    title_row(ws, '⑨ 规则候选池：50 查询 × 外形特征近邻 15（池化种子，不是真值）', 7,
              '用 ④ 全库外形特征（log L/M、log M/S、log 填充率、log(1+圆柱面数)）标准化后算欧氏距离取近邻。'
              '池化时只取前 12–15 件作为“该被评到”的种子，与 ⑧ 的系统结果并集后去重；它本身不是检索结果。')
    ph = ['查询件', '名次', '候选文件编号', '距离', '候选长mm', '候选中mm', '候选短mm']
    for i, h in enumerate(ph, 1):
        c = ws.cell(row=4, column=i, value=h)
        c.font = Font(name=FONT, size=9.5, bold=True, color=WHITE)
        c.fill = PatternFill('solid', fgColor=NAVY)
        c.alignment = Alignment(horizontal='center', vertical='center')
        c.border = BORDER
    r = 5
    for p in pool:
        vals = [p['query'], int(p['rank']), p['cand_file_id'], float(p['dist']),
                float(p['cand_L']), float(p['cand_M']), float(p['cand_S'])]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=ci, value=v)
            c.font = Font(name=FONT, size=9)
            c.border = BORDER
            c.alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=r, column=4).number_format = '0.000'
        r += 1
    set_widths(ws, [14, 7, 16, 9, 11, 11, 11])
    ws.freeze_panes = ws.cell(row=5, column=1)
    ws.auto_filter.ref = f'A4:G{r - 1}'

    wb.save(XLSX)
    print('saved', XLSX)

    from openpyxl import load_workbook
    wb2 = load_workbook(XLSX)
    print('sheets', wb2.sheetnames)
    for name in wb2.sheetnames:
        print(name, 'dims', wb2[name].dimensions)


if __name__ == '__main__':
    main()

