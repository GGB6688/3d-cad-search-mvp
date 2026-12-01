"""⑨ 交付物 2：评测口径草案（docx）。"""
import csv
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / 'out'
FIG = ROOT.parent / 'figs'
OUT.mkdir(exist_ok=True)
DOCX = OUT / '⑨评测口径草案_v0.1.docx'

NAVY = RGBColor(0x1F, 0x38, 0x64)
BLUE = RGBColor(0x2E, 0x75, 0xB6)
GREY = RGBColor(0x59, 0x59, 0x59)
RED = RGBColor(0xC0, 0x00, 0x00)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

HEI = '微软雅黑'
SONG = '宋体'

facts = json.loads((ROOT / 'facts.json').read_text(encoding='utf-8'))
Q = list(csv.DictReader((ROOT / 'query_selection.csv').open(encoding='utf-8-sig')))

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


def set_run(run, size=10.5, bold=False, color=None, font=SONG):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = font
    if color is not None:
        run.font.color.rgb = color
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), font)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    el = OxmlElement('w:shd')
    el.set(qn('w:val'), 'clear')
    el.set(qn('w:color'), 'auto')
    el.set(qn('w:fill'), hexcolor)
    tcPr.append(el)


def cell_margins(table, top=40, bottom=40, left=80, right=80):
    tblPr = table._tbl.tblPr
    mar = OxmlElement('w:tblCellMar')
    for k, v in (('top', top), ('left', left), ('bottom', bottom), ('right', right)):
        el = OxmlElement(f'w:{k}')
        el.set(qn('w:w'), str(v))
        el.set(qn('w:type'), 'dxa')
        mar.append(el)
    tblPr.append(mar)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement('w:tblHeader')
    el.set(qn('w:val'), 'true')
    trPr.append(el)


def no_split(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement('w:cantSplit')
    el.set(qn('w:val'), 'true')
    trPr.append(el)


def fixed_layout(table, total_cm):
    tblPr = table._tbl.tblPr
    layout = OxmlElement('w:tblLayout')
    layout.set(qn('w:type'), 'fixed')
    tblPr.append(layout)
    tblW = tblPr.find(qn('w:tblW'))
    if tblW is None:
        tblW = OxmlElement('w:tblW')
        tblPr.append(tblW)
    tblW.set(qn('w:w'), str(int(total_cm * 567)))
    tblW.set(qn('w:type'), 'dxa')


def shrink_break_paragraph(doc):
    """分节符所在段落若留一整行高，会多出一整页空白；压到 1pt。"""
    if not doc.paragraphs:
        return
    par = doc.paragraphs[-1]
    par.paragraph_format.space_before = Pt(0)
    par.paragraph_format.space_after = Pt(0)
    par.paragraph_format.line_spacing = Pt(1)
    pPr = par._p.get_or_add_pPr()
    rPr = pPr.find(qn('w:rPr'))
    if rPr is None:
        rPr = OxmlElement('w:rPr')
        pPr.insert(0, rPr)
    for tag in ('w:sz', 'w:szCs'):
        el = OxmlElement(tag)
        el.set(qn('w:val'), '2')
        rPr.append(el)


def bottom_border(par, color='1F3864', size=12):
    pPr = par._p.get_or_add_pPr()
    bdr = OxmlElement('w:pBdr')
    b = OxmlElement('w:bottom')
    b.set(qn('w:val'), 'single')
    b.set(qn('w:sz'), str(size))
    b.set(qn('w:space'), '4')
    b.set(qn('w:color'), color)
    bdr.append(b)
    pPr.append(bdr)


class Doc:
    def __init__(self):
        self.d = Document()
        sec = self.d.sections[0]
        sec.page_width = Cm(21)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.4)
        sec.bottom_margin = Cm(2.2)
        sec.left_margin = Cm(2.3)
        sec.right_margin = Cm(2.3)
        self._style()
        self._header_footer()

    def _style(self):
        st = self.d.styles['Normal']
        st.font.name = SONG
        st.font.size = Pt(10.5)
        st.element.rPr.rFonts.set(qn('w:eastAsia'), SONG)
        st.paragraph_format.line_spacing = 1.35
        st.paragraph_format.space_after = Pt(4)
        for name, size in (('Heading 1', 15), ('Heading 2', 12)):
            h = self.d.styles[name]
            h.font.name = HEI
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.color.rgb = NAVY
            h.element.rPr.rFonts.set(qn('w:eastAsia'), HEI)
            h.paragraph_format.space_before = Pt(16 if size == 15 else 10)
            h.paragraph_format.space_after = Pt(8 if size == 15 else 5)
            h.paragraph_format.keep_with_next = True

    def _header_footer(self):
        sec = self.d.sections[0]
        p = sec.header.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run('⑨ 评测口径草案 v0.1 ｜ 三维相似检索 · 阶段三 A8/A9 地基')
        set_run(r, 8, False, GREY, HEI)
        bottom_border(p, 'BFBFBF', 4)
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = fp.add_run('— ')
        set_run(r, 8.5, False, GREY)
        fld = OxmlElement('w:fldSimple')
        fld.set(qn('w:instr'), 'PAGE')
        fp._p.append(fld)
        r2 = fp.add_run(' —')
        set_run(r2, 8.5, False, GREY)

    # ---------- 基本块 ----------
    def title(self, text, sub):
        p = self.d.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(text)
        set_run(r, 24, True, NAVY, HEI)
        p2 = self.d.add_paragraph()
        p2.paragraph_format.space_after = Pt(10)
        r = p2.add_run(sub)
        set_run(r, 10.5, False, BLUE, HEI)
        bottom_border(p2, '1F3864', 10)

    def h1(self, text):
        p = self.d.add_heading(text, level=1)
        bottom_border(p, 'BFBFBF', 4)
        return p

    def h2(self, text):
        return self.d.add_heading(text, level=2)

    def p(self, text, size=10.5, bold=False, color=None, indent=0.0, space_after=4,
          align=None, first_line=None):
        par = self.d.add_paragraph()
        par.paragraph_format.space_after = Pt(space_after)
        if indent:
            par.paragraph_format.left_indent = Cm(indent)
        if first_line:
            par.paragraph_format.first_line_indent = Cm(first_line)
        if align == 'center':
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif align == 'right':
            par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        else:
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for chunk, b in self._rich(text):
            r = par.add_run(chunk)
            set_run(r, size, b or bold, color)
        return par

    @staticmethod
    def _rich(text):
        """用 **粗体** 标记切分。"""
        parts, buf, bold = [], '', False
        i = 0
        while i < len(text):
            if text.startswith('**', i):
                if buf:
                    parts.append((buf, bold))
                    buf = ''
                bold = not bold
                i += 2
            else:
                buf += text[i]
                i += 1
        if buf:
            parts.append((buf, bold))
        return parts

    def bullets(self, items, size=10.5, indent=0.6):
        for it in items:
            par = self.d.add_paragraph()
            par.paragraph_format.left_indent = Cm(indent)
            par.paragraph_format.first_line_indent = Cm(-0.35)
            par.paragraph_format.space_after = Pt(3)
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            r = par.add_run('· ')
            set_run(r, size, True, BLUE)
            for chunk, b in self._rich(it):
                r = par.add_run(chunk)
                set_run(r, size, b, None)

    def numbered(self, items, size=10.5, indent=0.75):
        for i, it in enumerate(items, 1):
            par = self.d.add_paragraph()
            par.paragraph_format.left_indent = Cm(indent)
            par.paragraph_format.first_line_indent = Cm(-0.55)
            par.paragraph_format.space_after = Pt(3)
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            r = par.add_run(f'{i}. ')
            set_run(r, size, True, BLUE)
            for chunk, b in self._rich(it):
                r = par.add_run(chunk)
                set_run(r, size, b, None)

    def caption(self, text, before=2, after=8):
        par = self.d.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.space_before = Pt(before)
        par.paragraph_format.space_after = Pt(after)
        r = par.add_run(text)
        set_run(r, 8.5, False, GREY, HEI)

    def table(self, headers, rows, widths, size=8.8, header_fill='1F3864',
              align=None, first_col_bold=False, row_height=None, header_size=None,
              fills=None):
        t = self.d.add_table(rows=1, cols=len(headers))
        t.style = 'Table Grid'
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        cell_margins(t)
        fixed_layout(t, sum(widths))
        hdr = t.rows[0]
        repeat_header(hdr)
        no_split(hdr)
        for i, h in enumerate(headers):
            c = hdr.cells[i]
            c.width = Cm(widths[i])
            c.text = ''
            par = c.paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.space_after = Pt(0)
            r = par.add_run(h)
            set_run(r, header_size or size, True, WHITE, HEI)
            shade(c, header_fill)
        for ri, row in enumerate(rows):
            new_row = t.add_row()
            no_split(new_row)
            cells = new_row.cells
            for ci, val in enumerate(row):
                c = cells[ci]
                c.width = Cm(widths[ci])
                c.text = ''
                par = c.paragraphs[0]
                par.paragraph_format.space_after = Pt(0)
                par.paragraph_format.line_spacing = 1.15
                if align and ci < len(align):
                    par.alignment = {'c': WD_ALIGN_PARAGRAPH.CENTER,
                                     'l': WD_ALIGN_PARAGRAPH.LEFT}[align[ci]]
                else:
                    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = par.add_run(str(val))
                set_run(r, size, (first_col_bold and ci == 0), None)
                if fills and (ri, ci) in fills:
                    shade(c, fills[(ri, ci)])
            if row_height:
                for c in cells:
                    c.paragraphs[0].paragraph_format.space_before = Pt(1)
        # 列宽：同时写 tblGrid 与每个单元格，LibreOffice/Word 才都认
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
            for cell in t.columns[i].cells:
                cell.width = Cm(w)
        # 小表（≤6 行）尽量不跨页：逐行 keep_with_next，让整表落在一页；大表允许跨页并重复表头
        if len(rows) <= 6:
            for row in t.rows:
                for cell in row.cells:
                    for par in cell.paragraphs:
                        par.paragraph_format.keep_with_next = True
        # 表后留 3pt 空隙，避免正文紧贴表格下边框
        gap = self.d.add_paragraph()
        gap.paragraph_format.space_before = Pt(0)
        gap.paragraph_format.space_after = Pt(0)
        gap.paragraph_format.line_spacing = 1.0
        set_run(gap.add_run(''), 3)
        return t

    def figure(self, path, width_cm, cap):
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        self.caption(cap)

    def save(self, path):
        self.d.save(str(path))


def build():
    d = Doc()
    F = facts

    # ===================== 封面块 =====================
    d.title('⑨ 评测口径草案', '评测集标注 + 评测指标 ｜ 两人结对 ｜ 阶段三 A8 / A9 的地基')

    d.table(
        ['项目', '内容'],
        [
            ['文档编号', '⑨-EVAL-2026-12-01-v0.1'],
            ['版本 / 日期', 'v0.1（草案，待评审） ｜ 2026-12-01'],
            ['编制', '⑨ 评测指标（两人结对：A 标注负责人、B 指标负责人）'],
            ['上游依据', '③ 总体计划 A8「定义相似并标注一小批评测集」、A9「排除自身的真实相似检索评测」；'
                         '④ 外形五分类 v2.1；⑤ 子集构建 v1.1'],
            ['下游使用', 'A8 标注执行（本文 §2–§5）；A9 指标计算（本文 §6）；A11 汇报口径（本文 §6.5）'],
            ['交付物', '本文档 + 《⑨评测查询件与指标表_v0.1.xlsx》+ 两份 CSV + 四个复现脚本'],
            ['状态', '评审通过后冻结为 v1.0，作为 A8 开工依据；本文不产出真值标签，只产出“怎么判”'],
        ],
        [3.0, 13.4], size=9, align=['c', 'l'], first_col_bold=True)

    # ===================== 摘要 =====================
    d.h1('摘要：一页看完')
    d.p('这份草案只回答两个问题：**什么样的两件算“相似”**（A8 的口径），以及**算出来的分数怎么信**（A9 的指标）。'
        '它不产出真值标签，也不产出系统得分——那两件事分别在 A8 的标注和 A9 的跑分里发生。')
    d.bullets([
        '**已定**：四级判定（3 同族可替换 / 2 结构相似 / 1 外形相似 / 0 不相似）+ 3×3 外形–结构矩阵；'
        '50 件预选查询件；9 个指标；5 条红线；双人盲标 + 仲裁流程。',
        '**数据底座**：50 件查询件全部取自 ⑤ 评测子集（200 件），与算法实验 300 件、调试 61 件**零交集**，'
        '全部为 ④ 的“候选可用”，SHA 互不相同。',
        '**关键判断一**：④ 的五大类只能当**先验**，不能当**真值**——同类里既有平垫圈也有长管，31 件评测件的最近邻跨了类。',
        '**关键判断二**：召回率只能报**池内口径**。10 万件无法穷举标注，把“池内召回”说成“全库召回”是这份评测最容易犯的错。',
        '**待拍板**：3 项（§9.2）——环套类是否补抽、查询集 50 件还是 40 件、规则基线是否进正式报告。',
    ])

    # ===================== 一 =====================
    d.h1('一、口径必须先于指标：A8 / A9 的边界')
    d.h2('1.1 计划里的位置')
    d.p('③ 总体计划把这一段写成两步：**A8 定义“相似”并标注一小批评测集**（建立“对不对”的判定标准），'
        '**A9 排除自身的真实相似检索评测**（才真正开始检验检索能力）。这个顺序不能颠倒：'
        '先有判定标准，才谈得上“准确率”这个数；标准没定，跑出来的 0.87 和 0.42 都只是两个数字。')
    d.p('③ 里还有一句必须记住的话：**自身检索 100% 是数学必然**（自己跟自己比，距离为 0），'
        '只算“管线自检”，不能当检索准确率汇报。A9 的“排除自身”就是针对这一点：查询件必须从候选库里去掉，'
        '再去比。这条在本草案里升级为红线 R1。')

    d.h2('1.2 四个会让评测白做的坑')
    d.numbered([
        '**把“同一大类”当成“相似”**。④ 的分类说明写得很清楚：这是外形粗分类，不是功能或人工真值标签。'
        '实测 200 件评测件里，最近邻跨类的有 31 件（15.5%），块状类只有 62.5% 的最近邻还是块状类。'
        '同类只是一个便宜的起点，不是答案。',
        '**只拿系统自己的结果当答案池**。系统没检索到的正例，永远不会出现在标注表里，召回率因此被系统性高估。'
        '这叫 pool bias，是检索评测的经典陷阱；本草案用“规则池 + 系统池 + 随机池”三源并集来压它（§5.2）。',
        '**把“自身检索 100%”当准确率**。见上文，这是 A6 的自检指标，不是 A9 的能力指标。',
        '**不写口径就报召回率**。10 万件里到底有多少件跟查询件相似，没人知道，也标注不完。'
        '所以召回率必须有前缀：“在多少件的候选池内、池内召回是多少”。本草案在 §5.6 把这句话固化成报告义务。',
    ])

    d.h2('1.3 本文交付什么、不交付什么')
    d.table(['交付', '不交付'],
            [['“相似”的四级定义与可执行判法（§2、§3）', '真值标签本身（A8 标注执行后产出）'],
             ['50 件预选查询件与选取理由（§4、附录 B）', '系统检索结果与得分（A9 跑分后产出）'],
             ['候选池构建、双人盲标、仲裁、一致性门槛（§5）', '对 HOOPS 模型效果的结论（本阶段不碰模型）'],
             ['9 个指标的定义、公式、门槛与红线（§6）', '全库召回率的真值（客观不可得，只报池内口径）'],
             ['执行流程、分工、排期、风险（§7–§9）', '其它任务的排期（A1/A7 的交付时间以③为准）']],
            [8.6, 7.8], size=9, align=['l', 'l'])

    # ===================== 二 =====================
    d.h1('二、“相似”的四级判定')
    d.h2('2.1 先看清判定对象：200 件评测件长什么样')
    d.p('口径必须贴着数据写。用 ④ 的全量分类清单和 ⑤ 的评测子集文件，把 200 件的几何特征重算了一遍'
        '（脚本 extract_features.py，面类型统计直接从 STEP 文本解析，不依赖几何内核）：')
    d.table(['项目', '数值', '对判定的意义'],
            [['评测集件数', '200（块状 32 / 薄板 18 / 细长 14 / 环套 1 / 其他 135）', '五类都有，但环套只有 1 件'],
             ['含圆柱面', f'{F["eval_with_cyl"]} 件（82.5%）', '孔、轴、回转壁是主要结构信号，判“结构”主要看它'],
             ['纯平面件', f'{F["eval_planar_only"]} 件（16.0%）', '没有圆柱面，只能靠外形轮廓判，用来检验系统“只看轮廓”的能力'],
             ['含圆锥面', f'{F["eval_with_cone"]} 件（9.0%）', '锥面是回转特征里的难点，容易与圆柱混淆'],
             ['含自由曲面（B 样条）', '0 件', '本批评测集无曲面件；判定口径可以完全按棱柱体 + 回转特征写'],
             ['面数', f'{F["eval_faces"]["min"]}–{F["eval_faces"]["max"]}，中位 {int(F["eval_faces"]["median"])}', '单件 20–50 面，人工目视 30 秒内能看完主要特征'],
             ['长/中比 L/M', '1.00–9.67', '跨度近 10 倍，外形档必须分档判，不能用“差多少算像”一句话'],
             ['中/短比 M/S', '1.00–14.60', '同上'],
             ['包围盒填充率', '0.025–0.979', '从薄壁框架到实心块，跨度 39 倍，是最强的“外形”信号']],
            [3.4, 6.6, 6.4], size=8.8, align=['l', 'l', 'l'], first_col_bold=True)

    d.h2('2.2 为什么“同一大类”不能当“相似”')
    d.p('④ 号分类的规则是外形阈值：薄板看 M/S ≥ 4，细长看 L/M ≥ 3，块状看 L/S ≤ 2.5 且填充率 ≥ 0.25，'
        '环套看同轴内外圆柱壁。这些阈值能快速分堆，但同一堆里的东西可以差得很远。最典型的是环套类：')
    d.table(['文件', '大类', '面数（平/柱）', 'L/M', 'M/S', '主半径', '它是什么'],
            [['00010632', '环套类', '6（3/3）', '6.28', '1.00', '0.16', '细长圆管'],
             ['00000480', '环套类', '4（2/2）', '1.11', '1.00', '0.90', '厚壁圆环'],
             ['00014239', '环套类', '4（2/2）', '1.00', '5.22', '1.00', '薄平垫圈']],
            [2.6, 1.9, 3.0, 1.5, 1.5, 1.7, 4.2], size=9, align=['l', 'c', 'c', 'c', 'c', 'c', 'l'])
    d.p('三件的面类型构成几乎一样（都是“两三个平面 + 两三个圆柱”），按拓扑看是同一族；'
        '但一根长 6 倍径的管子和一个平垫圈，在任何工程意义上都不可替换。**结论：类别与拓扑都只能提供先验，'
        '“相似”必须同时看外形比例、结构构成和特征尺度三件事。**')
    d.p('另一侧的证据是跨类相似：评测集里唯一那件环套件（00010632，细长圆管），本机池内最近的邻居是细长类的 00049183，'
        '而不是环套类——因为细长类里同样有大量回转体。跨类不等于不相似，这正是 A9 要检验的东西。')
    d.figure(FIG / '环套三联图.png', 15.5,
             '图 1　④ 号环套类实例：平垫圈（左，L/M 1.00、M/S 4.66）、厚壁圆环（中，M/S 1.28）、细长圆管（右，L/M 5.22）。'
             '三件同大类、同为“平面 + 圆柱”拓扑，但彼此不可替换——类别与拓扑只能提供先验。图源：④ 号技术附件。')

    d.h2('2.3 四级标准')
    d.p('级别按“能不能拿来用”定，不按“像不像”定。这样标注员之间的分歧会小很多，因为判据落在工程动作上：'
        '能不能顶替、要改多少。')
    d.table(['级', '名称', '判据（全部满足）', '业务语义', '增益'],
            [['3', '同族可替换', '外形同族 + 结构构成相同 + 主半径比 ≤1.25 + 细节几乎一致',
              '缺料可直接顶替，顶多改个别孔', '7'],
             ['2', '结构相似', '同一设计族：外形同族但结构有差，或结构相同但外形比例差 15%–50%',
              '改动中等，值得拿来看', '3'],
             ['1', '外形相似', '轮廓/比例接近，但特征构成明显不同', '看着像，不能替代，只能借鉴', '1'],
             ['0', '不相似', '其余', '—', '0']],
            [0.9, 2.6, 7.4, 4.0, 1.5], size=9, align=['c', 'c', 'l', 'l', 'c'])
    d.caption('表 2-1　四级判定与语义。增益 7/3/1 即 2^g−1，用于 nDCG，等价于“可替换”抵 7 件“不相似”。')

    d.h2('2.4 怎么判：三看一查')
    d.p('判定不是自由心证，是一条固定顺序。前三步各自给出“档”，第四步查矩阵，最后按修饰降级。'
        '这样两个人独立判同一对，走到同一个格子的概率高得多。')
    d.table(['步骤', '看什么', '怎么分档'],
            [['1 看外形', 'L/M、M/S、包围盒填充率三个数',
              '三项相对差都 ≤15% 且填充率差 ≤0.05 → 外形同族 S；都 ≤50% 且 ≤0.30 → 外形近 M；否则 外形异 D'],
             ['2 看结构', '平面/圆柱/锥面的构成比例与数量',
              '类型相同、数量差 ≤1、比例差 ≤30% → 结构同 S；数量差 2–4 或比例差 30%–60% → 结构中 M；否则 结构异 D'],
             ['3 查矩阵', '由上面两个档查出基础级', '见下表 2-2'],
             ['4 扣修饰', '主半径比、镜像、整体缩放', '主半径比 >2 降一级；1.25–2 封顶 L2；镜像封顶 L2；仅整体缩放不降级，备注“缩放”']],
            [1.9, 5.0, 9.5], size=8.8, align=['l', 'l', 'l'], first_col_bold=True)

    fills = {}
    lv_fill = {'L3': 'C6EFCE', 'L2': 'E2EFDA', 'L1': 'FFEB9C', 'L0': 'FFC7CE'}
    matrix = [['', '结构同 S', '结构中 M', '结构异 D'],
              ['外形同 S', 'L3', 'L2', 'L1'],
              ['外形近 M', 'L2', 'L2', 'L1'],
              ['外形异 D', 'L2', 'L1', 'L0']]
    sp = d.d.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(0)
    sp.paragraph_format.line_spacing = 1.0
    r = sp.add_run('')
    set_run(r, 6)
    t = d.table([''] + matrix[0][1:], matrix[1:], [2.8, 4.0, 4.0, 4.0], size=11,
                align=['c', 'c', 'c', 'c'], first_col_bold=True)
    for ri in range(1, 4):
        for ci in range(1, 4):
            val = matrix[ri][ci]
            shade(t.rows[ri].cells[ci], lv_fill[val])
    d.caption('表 2-2　外形档 × 结构档 → 基础等级。修饰规则只降不升。')

    d.p('矩阵里有几格值得解释：**外形异 + 结构同 = L2**，比如同一根管子的长短两个版本——比例差很大但结构完全同类，'
        '属于同族变体；**外形同 + 结构异 = L1**，比如一个实心块和一个同样轮廓但挖了六个孔的块——看着像，'
        '但功能已经不同；**外形异 + 结构异 = L0**。')

    d.h2('2.5 三个真实零件的推演')
    d.p('下面三对都是从本机 561 件里按特征距离挑出来的真实组合，数值来自 STEP 面类型统计与 ④ 的外形特征。'
        '等级是**按本草案推演的初判**，不是标注真值——它的作用是让人看到“三看一查”怎么落在一个具体数上。')
    d.table(['件', '大类', '面数（平/柱/锥）', 'L/M', 'M/S', '填充率', '主半径', '推演'],
            [['00031561', '块状', '43（37/6/0）', '1.16', '1.81', '0.292', '0.41', '查询件'],
             ['00060773', '块状', '28（23/5/0）', '1.10', '1.84', '0.303', '0.53', '外形同族、结构同 → 半径比 1.29 封顶 L2'],
             ['00025919', '其他', '44（41/3/0）', '2.93', '1.53', '0.174', '0.06', '查询件'],
             ['00072973', '其他', '38（35/2/0）', '2.93', '1.38', '0.125', '0.29', '外形同族、结构同 → 半径比 4.8 降一级 L2'],
             ['00010632', '环套', '6（3/3/0）', '6.28', '1.00', '0.557', '0.16', '查询件'],
             ['00049183', '细长', '9（5/4/0）', '3.87', '1.00', '0.467', '0.26', '外形异（差 62%）+ 结构同 → L2']],
            [1.9, 1.1, 3.2, 1.1, 1.1, 1.3, 1.2, 5.3], size=8.6,
            align=['l', 'c', 'c', 'c', 'c', 'c', 'c', 'l'])
    d.p('三对分别对应三种典型情形：**外形几乎一样、结构少一圈特征**（降 L2）；**轮廓重合、孔的大小差 5 倍**'
        '（降 L2，因为孔的尺度直接改功能）；**跨类但同为圆管**（L2，因为结构一致）。'
        '如果按“同大类就给 2”的土办法，第一对会被判 3、第三对会被判 0，两个都错。')

    d.h2('2.6 判定禁止项')
    d.p('四条禁令，写进标注培训的第一页：')
    d.bullets([
        '**不得用文件名、文件大小、SHA、压缩包路径、④ 的大类标签**作依据。这些是元数据，不是几何；'
        '用它们判相似等于用答案判答案。',
        '**不得因为“同一大类”就给 ≥2**。类只是先验，见 §2.2。',
        '**不得因为“候选池里没有更近的”就给 0**。池是采样的，不是全集。',
        '**拿不准一律记 ? 转仲裁**，禁止默认给 1。默认值会系统性污染中间档，而中间档正是 nDCG 的主要来源。',
    ])

    # ===================== 三 =====================
    d.h1('三、边界与例外的裁定')
    d.p('真实数据里总有一批“怎么判都说得通”的件。与其让两个标注员各自体会，不如事先把八种常见情形钉死。'
        '这张表是仲裁的主要依据。')
    d.table(['情形', '裁定', '说明'],
            [['镜像件（左右件）', '封顶 L2，备注“镜像”', '左右件不可互换，但设计复用价值高，必须被召回'],
             ['整体缩放（仅尺度不同）', '按结构同级判，可 L3，备注“缩放”', '全库多数已归一化，尺度差通常已不可见；遇到时不要当不相似'],
             ['布尔差 1 个孔 / 1 个倒角', 'L3，备注差异', '单特征级别的差异不改变“可顶替”判断'],
             ['布尔差 2–3 个特征', 'L2', '改动需要重出图，属于变体而非同件'],
             ['圆角/倒角版本差异', 'L3，备注', '工艺细节差异，不影响功能'],
             ['仅名称/图层/颜色不同', '同一件，直接排除，不进池', '这是重复件，不是相似件；字节重复已在 ④ 标出 47 件'],
             ['装配体 / 多实体', '单列标记“多实体”，不进主指标', '本库实体数多为 1；混入会污染单件检索的指标'],
             ['自由曲面件', '按同一口径判，但报告单列“曲面件”分层', '本批评测集 0 件；若 ⑧ 检索到，单独统计，不混算']],
            [4.2, 5.0, 7.2], size=8.8, align=['l', 'l', 'l'], first_col_bold=True)
    d.p('还有一条兜底：**判不了就记 ?**。? 不进指标分母，全部进仲裁；仲裁后的结论回填到标注表，并记录谁改的、为什么改。'
        '如果某一类 ? 的比例超过 15%，说明这类件的口径没写清，要回来改本文，而不是硬判。')

    # ===================== 四 =====================
    d.h1('四、预选评测查询件：50 件')
    d.h2('4.1 六条选取原则')
    d.numbered([
        '**五类全覆盖**，稀缺类不许漏：环套类评测集只有 1 件，就取这 1 件，宁可单点也不编造代表性。',
        '**类内分档**：每类都取“典型件（接近类中位）”“边界件（贴 ④ 阈值）”“结构特殊件（纯平面、锥面、多孔）”，'
        '分别考系统的常规召回、边界稳健性和结构判别力。',
        '**结构覆盖优先于数量平均**：50 件里纯平面 10 件、含锥面 10 件、多孔 11 件、薄壁 11 件，'
        '确保“没有圆柱面的件”不会被系统整类漏掉。',
        '**低线索件限额 7 件**（本机 561 件池内无 0.5 内近邻）：它们标注线索少，只能单独统计，不能占太多名额。',
        '**与实验集互斥**：50 件全部来自 ⑤ 评测子集，与算法实验 300 件、调试 61 件按文件名逐一比对，交集为 0。',
        '**可复现**：固定种子 20261117，按“哈希排序取前 N”选取，重跑脚本得到同一份清单。',
    ])

    d.h2('4.2 配额与理由')
    d.table(['大类', '评测集', '查询件', '占库比', '为什么是这个数'],
            [['块状类', '32', '12', '15.8%', '略超采样：块状与其他类混淆最重（最近邻同类率仅 62.5%），需要更多样本把弱项测出来'],
             ['薄板类', '18', '9', '9.1%', '含 2 件贴阈值（M/S 4.16 / 4.18）的边界件，专门考“薄板与块状”的分界'],
             ['细长类', '14', '8', '7.1%', '含 2 件纯平面长条、1 件高填充近方截面件，考“细长与其他”的分界'],
             ['环套类', '1', '1', '0.2%', '全库仅 226 件、评测集仅 1 件；只能冒烟，不能出统计结论（见 §9.1 风险 1）'],
             ['其他或待确认', '135', '20', '67.8%', '占库三分之二且内部异质，按结构档分摊：多孔 5、薄壁 5、锥面 4、长条 3、低线索 1，另 2 件补齐'],
             ['合计', '200', '50', '100%', '—']],
            [2.6, 1.4, 1.4, 1.4, 9.6], size=8.8, align=['l', 'c', 'c', 'c', 'l'], first_col_bold=True)

    d.h2('4.3 先跑 8 件校准件')
    d.p('50 件不一次做完。先取 8 件覆盖五类（块 2 / 薄 1 / 细 1 / 环 1 / 其他 3），做一轮完整盲标，'
        '算一致性、看 ? 的比例、找口径里没写清的地方。**这 8 件的作用是校准口径，不是攒指标**；'
        '口径改了就重标这 8 件，再进 42 件正式标注。')
    d.table(['校准件', '大类', '档', '为什么选它'],
            [['00031561', '块状', '边界', '面数多（43）、圆柱 6、半径 5 种，最能暴露“结构差多少算差”'],
             ['00009229', '块状', '典型', '纯平面、35 个平面，考“无圆柱面时怎么判结构”'],
             ['00074054', '薄板', '多孔', 'M/S 4.94 接近阈值、填充率 0.807，薄板里偏厚，边界感强'],
             ['00094910', '细长', '边界/纯平面', 'L/M 3.14 贴阈值、25 个平面、无圆柱面，两条边界叠在一起'],
             ['00010632', '环套', '稀缺', '评测集唯一环套件；同时是本机池内低线索件，双重极端'],
             ['00025919', '其他', '长条', 'L/M 2.93、填充率 0.174、孔半径仅 0.06，考“轮廓像但孔极小”'],
             ['00036396', '其他', '薄壁', '填充率 0.10 量级，薄壁框架的代表'],
             ['00048733', '其他', '锥面', '带锥面的回转组合件，考锥面与圆柱的区分']],
            [2.2, 1.4, 2.6, 10.2], size=8.8, align=['l', 'c', 'l', 'l'])

    d.h2('4.4 使用与替换规则')
    d.bullets([
        '**冻结即不改**：评审通过后 50 件连同 SHA 一起冻结；A9 跑分期间任何替换都必须记版本号。',
        '**允许替换 ≤5 件**，仅限三种理由：文件损坏读不出、与实验集重叠、目视发现是装配/多实体。替换须写明原编号、'
        '替换件、理由，并在报告里单列。',
        '**不得因为“这件太难/太容易”替换**。难度是评测的一部分，不是噪声。',
    ])
    d.p('50 件的完整清单（含外形特征、结构构成、选取理由、判定线索）见**附录 B**；'
        '机读版见交付包 附件/预选评测查询件_50件.csv。')

    # ===================== 五 =====================
    d.h1('五、真值怎么来')
    d.h2('5.1 判定单元与术语')
    d.table(['术语', '含义'],
            [['q / d', '查询件 query / 候选件 document；判定以 (q, d) 对为单位'],
             ['池 P_q', '为查询件 q 构造的候选集合，本文每 q 约 25–30 件（§5.2）'],
             ['g', '相似等级 3/2/1/0，一对一个值；? 表示转仲裁'],
             ['池内口径', '分母只算池内被判 g≥2 的件，不代表全库（§5.6）'],
             ['κ', '二次加权 Cohen kappa，衡量两人判级的一致性（§5.5）']],
            [3.2, 13.2], size=9, align=['l', 'l'], first_col_bold=True)

    d.h2('5.2 候选池：三源并集')
    d.p('池子怎么造，直接决定指标能不能信。只用系统结果会高估召回，只用随机样本会低估；'
        '所以三源并集，各管一段：')
    d.table(['来源', '每 q 件数', '作用', '怎么生成'],
            [['规则池', '15', '保证“按外形就该被排到前面”的件一定被评到，压 pool bias',
              '④ 全库外形特征（log L/M、log M/S、log 填充率、log(1+圆柱面数)）标准化后取近邻；已生成为 规则候选池_50x15.csv'],
             ['系统池', '10（各版本并集）', '保证“检索真的返回了”的件一定被评到', '⑧ 提供每个 q 的 top-50；取基线版与待评版 top-10 的并集'],
             ['随机池', '5（全库）', '估计“偶然相似”的基线，让精度有解释', '固定种子 20261117，在 99,801 件候选里抽，排除查询件自身与字节重复件']],
            [2.2, 2.4, 5.2, 6.5], size=8.8, align=['l', 'c', 'l', 'l'], first_col_bold=True)
    d.p('三源去重后按“规则池 → 系统池 → 随机池”的顺序补到 25–30 件封顶。'
        '为什么要封顶：判定是人力做的，池子越厚召回越准、成本越高。25–30 件是本文的取舍点。')
    d.p('规则池的距离分布可以作为池子质量的自检：50 个查询件里，第 1 名距离中位 0.10、第 15 名 0.20，'
        '池内与查询件同类的大约占 57%——说明池子既不全是同类（会漏跨类正例），也不全是异类（会白标）。')

    d.h2('5.3 判定预算')
    d.p(f'50 个查询 × 约 27 对 = **1,350 对**；双人各标一遍 = **2,700 次判定**。'
        f'按每对 10 秒（含看图、填表）约 **{F["workload"]["hours_at_10s_each"]:.1f} 小时/人**，'
        '再加仲裁 1–2 小时。这是两周排期里必须留出的固定成本（§8）。')

    d.h2('5.4 双人盲标与仲裁')
    d.numbered([
        '**盲标**：两人各拿一份同样的池子，独立判定，互不看对方的表。标注表用 xlsx 模板（含下拉与着色）。',
        '**仲裁**：所有不一致的对都进仲裁，不取平均、不取“高者为准”。仲裁由两人当面过一遍，'
        '能当场说服对方的改判并记录理由；说服不了的，按 §3 的裁定表处理。',
        '**依据码**：每对一个码——A 外形比例、B 结构构成、C 尺寸尺度、D 细节（孔位/倒角）、E 其他（备注写明）。'
        '依据码的分布本身是口径健康度指标：如果 80% 的判定都是 E，说明 §2 写得不够用。',
        '**留痕**：标注表记录判定编号、查询件、候选件、系统名次、来源、等级、依据码、人、时间；'
        '仲裁表单列，记录改动前后与理由。',
    ])

    d.h2('5.5 一致性门槛')
    d.p('口径不是写完就算，要用数据验。8 件校准件标完立刻算二次加权 κ（0–3 有序，允许差一级但扣分）：')
    d.table(['κ', '结论', '动作'],
            [['≥0.65', '口径可执行', '进入 42 件正式标注'],
             ['0.50–0.65', '口径偏模糊', '定位分歧集中的那一档（通常是 L1/L2 之间），补判据示例后重标校准件'],
             ['<0.50', '口径不可用', '停止标注，回炉重写 §2；不得“先标完再说”']],
            [2.4, 4.0, 10.0], size=9, align=['c', 'c', 'l'])
    d.p('κ 只衡量“两人是否用同一把尺”，不衡量“尺子准不准”——尺子准不准要靠 §3 的裁定表和依据码分布来查。'
        '另外记录 L1/L2 混淆矩阵：如果分歧集中在 1↔2，说明中间档的边界需要再切一刀。')

    d.h2('5.6 真值口径声明（必须写进报告）')
    d.p('10 万件里跟某件“相似”的到底有多少，客观不可知。所以：')
    d.bullets([
        '本文所有 **Recall 都是池内口径**：分母是池内被判 g≥2 的件数，不是全库相似件数。',
        '**Recall 只能用于版本间对比**（同一池、同一门槛、同一查询集），不能单独对外说“召回了 60%”。',
        '报告的固定句式：“在每查询 27 件的候选池内，池内召回 Recall@20 = X；全库召回未测。”',
        '若要把池做厚，两条路：每 q 扩到 50+（成本翻倍），或用已判正例再做一次检索补池（二次扩散，需要 ⑧ 支持）。',
    ])

    # ===================== 六 =====================
    d.h1('六、评测指标（⑨）')
    d.h2('6.1 九项指标')
    d.p('主指标只有一个：nDCG@10。其余八项要么解释它、要么给它兜底。指标太多会让人只看总分，'
        '而总分恰恰最容易被小类崩盘掩盖。')
    d.table(['编号', '指标', '定义', 'K', '用途', '门槛初值'],
            [['M1', 'nDCG@10', '分级真值的位置敏感总体质量：DCG/IDCG，增益 2^g−1', '10', '主指标', '≥0.70'],
             ['M2', 'Recall@20', '池内 g≥2 的件被排进前 20 的比例（池内口径）', '20', '覆盖能力', '≥0.60'],
             ['M3', 'P@10', '前 10 中 g≥2 的比例', '10', '前 10 可用率', '≥0.70'],
             ['M4', 'MRR@10', '首个 g=3 的倒数名次，无则记 0', '10', '第一眼可用', '≥0.75'],
             ['M5', 'L3@10 命中率', '前 10 至少 1 个 g=3 的查询比例', '10', '按查询平均的可用率', '≥70%'],
             ['M6', 'FPR@10', '前 10 中 g=0 的比例（按查询平均）', '10', '顶部误报', '≤20%'],
             ['M7', '分层 nDCG', '按五大类、三档、结构档分组重算 M1', '10', '定位弱项', '无门槛，必报'],
             ['M8', '稳定性', '同查询连跑 3 次，前 10 两两 Jaccard 最小值', '10', '索引与推理确定性', '≥0.95'],
             ['M9', '泄露率', '结果中查询件自身、字节重复件的条数', '—', '红线', '= 0']],
            [1.1, 2.5, 5.6, 0.8, 3.2, 1.9], size=8.6,
            align=['c', 'l', 'l', 'c', 'l', 'c'])
    d.caption('表 6-1　指标定义。门槛初值的含义见 §6.5：它只是“防明显不可用”的下限，不是目标值。')

    d.h2('6.2 为什么以 nDCG@10 为主')
    d.bullets([
        '**真值是分级的**，不是“相关/不相关”。用二值指标会把 L3 和 L1 当成一样好，正好丢掉“能不能顶替”这个业务区别。',
        '**位置敏感**：工程上真正被看的是前 10 屏，第 40 名排对没有价值。',
        '**不依赖穷举正例**：nDCG 的分母是理想排序，只用已判定的件就能算，不需要知道全库有多少相似件——这正好绕开“全库真值不可得”。',
        '**可分层**：同一套公式按类、按档、按结构分块重算，能直接指出“哪一类崩了”。',
    ])

    d.h2('6.3 五条红线')
    d.p('红线的意思是：只要有一条不满足，这次评测就作废，不许挑指标好看的几项汇报。')
    d.table(['编号', '红线', '判定与处理'],
            [['R1', '自身出现在自身结果中', '必须 = 0。A9 的“排除自身”就是这个意思；出现 1 条即判定管线漏了过滤，重跑'],
             ['R2', '字节重复件（同 SHA）出现在结果中', '必须 = 0。若系统无法排除，须在结果里标出并在指标里剔除，且报告写明'],
             ['R3', '查询件与 ⑤ 算法实验/调试集有交集', '必须 = 0。有交集说明实验数据污染评测，整套结果作废'],
             ['R4', '标注一致性 κ < 0.5', '真值不可信，指标再漂亮也不能用；回炉改口径'],
             ['R5', '未做随机负样本', '精度不可解释（不知道“偶然相似”的基线有多高）；补齐随机池后重算']],
            [1.1, 5.2, 10.1], size=8.8, align=['c', 'l', 'l'])

    d.h2('6.4 必须同时报的对照基线')
    d.p('一个孤立的 0.70 说明不了好坏。规则近邻（就是本文 §5.2 的规则池排序：四个外形特征、零训练、纯几何）'
        '是天然的下限对照——如果 HOOPS 的向量检索连它都赢不了，问题就不在“相似口径”，而在模型或数据。'
        '所以每份评测报告至少三行：**规则基线 / 待评系统 / 理论上限 1.0**。')

    d.h2('6.5 门槛怎么定')
    d.p('门槛分两层，两层同时满足才算通过：')
    d.numbered([
        '**绝对下限**（表 6-1 的初值）：防止明显不可用的系统过关。这组数字是按“前 10 里至少有一半能用”的直觉定的，'
        '**不是行业标准**，报告里必须原样保留这句话。',
        '**相对门槛**：A9 首跑后，用规则基线的同一指标校准——要求待评系统相对规则基线提升 ≥15%。'
        '这条比绝对值稳，因为它自动吸收了“这批数据本来就难”的因素。',
    ])
    d.p('两条都没过 → 不通过；只过一条 → 待定，须说明原因。**首跑之前不允许用表 6-1 的初值宣称“通过/不通过”。**')

    d.h2('6.6 汇总与分层')
    d.bullets([
        '**总体**：按库占比加权（块 15.8%、薄 9.1%、细 7.1%、环 0.2%、其他 67.8%），得到“这个库上的平均体验”。',
        '**分类**：五类各报一次，不合并。小类崩盘在加权总分里看不见，在分类报告里藏不住。',
        '**环套类**：只有 1 件，**只报数值不出结论**，并在报告里写明“单点样本，不足以代表 226 件环套件”。',
        '**三档**：典型 / 边界 / 低线索各报一次；边界档的分数低是正常的，它本来就更难。',
        '**结构档**：纯平面、多孔、锥面、薄壁各报一次，用来回答“系统是不是只会认孔”。',
    ])

    d.h2('6.7 ⑧ 需要给⑨的输出')
    d.p('为了让指标可算、可复查，⑧ 的结果文件至少要有这些列（CSV，UTF-8）：')
    d.p('query_id, rank, cand_id, score, is_self, index_version, run_id, elapsed_ms', size=9.5)
    d.p('要求：每 q 至少 top-50；is_self 必须由 ⑧ 显式标出（不要靠⑨猜）；'
        'index_version 要能对应到 A7 的索引存盘文件，否则“索引复用前后一致性”（M8）无法验证。')

    # ===================== 七 =====================
    d.h1('七、一次评测的八个步骤')
    d.table(['步', '动作', '责任', '产出', '前置'],
            [['S1', '冻结 50 件查询集与 SHA', 'A', 'query_set_v1.csv', '本文评审通过'],
             ['S2', '取 ⑧ 的每 q top-50 结果', 'B（对接⑧）', 'results_*.csv', 'A7 索引就绪'],
             ['S3', '三源池化、去重、封顶', 'B', 'pool_50x27.csv', 'S2 + 规则池'],
             ['S4', '8 件校准盲标 → κ → 42 件正式盲标', 'A、B 各自独立', '标注表 ×2', 'S3'],
             ['S5', '逐条仲裁分歧', 'A 主持、B 复核', '仲裁表', 'S4'],
             ['S6', '回填真值、算 κ 与混淆矩阵', 'B', 'truth_v1.csv、κ 报告', 'S5'],
             ['S7', '算 M1–M9、分层、红线自检', 'B', '指标表', 'S6'],
             ['S8', '出评测报告（含口径声明与三行对照）', 'B 起草、A 复核', '评测报告 v1', 'S7']],
            [1.0, 6.4, 2.8, 3.6, 2.6], size=8.6, align=['c', 'l', 'l', 'l', 'l'])

    d.h2('7.2 两人结对的分工')
    d.table(['角色', '主责', '共同事项'],
            [['A 标注负责人', '口径落地与培训、校准件标注、仲裁主持、标注表维护、替换审批', '两人各自独立盲标全部 2,700 次判定；仲裁当面过'],
             ['B 指标负责人', '池化脚本、指标与 κ 计算、分层报表、红线自检、报告起草', '口径评审；对 ? 的判定共同定夺']],
            [3.2, 8.2, 5.0], size=9, align=['l', 'l', 'l'], first_col_bold=True)

    # ===================== 八 =====================
    d.h1('八、工作量与排期')
    d.table(['周次', '工作', '产出', '依赖'],
            [['第 1 周前半', '口径评审（本文）；⑧ 确认结果字段；启动 S2', '评审意见、字段约定', '⑤ 子集、④ 分类'],
             ['第 1 周后半', 'S3 池化；S4 校准 8 件；算 κ', 'pool 表、κ 报告、口径修订记录', 'S2 结果'],
             ['第 2 周前半', 'S4 正式 42 件盲标（两人各约 5 小时）', '标注表 ×2', 'κ ≥0.65'],
             ['第 2 周后半', 'S5 仲裁；S6 真值；S7 指标；S8 报告', 'truth_v1、指标表、评测报告 v1', '标注表']],
            [2.2, 6.0, 4.6, 3.6], size=8.8, align=['l', 'l', 'l', 'l'])
    d.p('如果 ⑧ 的索引（A7）还没就绪，**不影响第 1 周**：规则池已经生成，可以先用“规则池 + 人工翻看”把 8 件校准件标完，'
        '把口径和 κ 先跑通；等索引好了再补系统池。这是本草案刻意设计的前后解耦。')

    # ===================== 九 =====================
    d.h1('九、风险与待决')
    d.h2('9.1 已知风险')
    d.table(['风险', '影响', '处置'],
            [['环套类评测集只有 1 件', '稀缺类无法出统计结论，而全库有 226 件', '单点冒烟 + 报告写明；建议 ⑤ 出 v1.2 补抽到 5–8 件'],
             ['“其他或待确认”占 67.8% 且内部异质', '单一总分掩盖弱项', '按结构档（多孔/薄壁/锥面/长条）分层报告，不合并'],
             ['本机没有几何渲染工具', '标注依赖 ⑧ 的界面或导出图', '要求 ⑧ 提供三视图缩略图导出（S2 的附件）；否则先标同类件'],
             ['池化偏差', '召回被高估', '三源并集 + 随机池 + §5.6 口径声明'],
             ['门槛初值主观', '“通过/不通过”有争议', '首跑后用规则基线校准相对门槛；初值只作下限'],
             ['HOOPS 通用权重未必适配零件相似', '分数低不等于数据差', '保留规则基线作对照；必要时接 A10 对照实验'],
             ['标注人力约 7.5 h/人', '排期风险', '先做 8 件校准；若 κ 低或时间不够，可压到 40 件（牺牲 10 件边界件）']],
            [5.4, 4.6, 6.4], size=8.6, align=['l', 'l', 'l'])

    d.h2('9.2 三项待拍板')
    d.table(['编号', '问题', '选项', '建议'],
            [['D1', '环套类是否要求 ⑤ 补抽到 5–8 件？', 'A 维持 1 件（省事，但稀缺类结论缺失）；B 出 v1.2 补抽（多 1 天）',
              '建议 B：226 件里抽 6 件成本很低，但能救回一整类结论'],
             ['D2', '查询集 50 件还是 40 件？', 'A 50 件（7.5 h/人）；B 40 件（6 h/人，少 10 件边界件）',
              '建议先按 50 件排期，校准后若 κ 与耗时都不达标再降'],
             ['D3', '规则基线是否进正式报告？', 'A 进（多 0.5 天，但结论有参照）；B 不进（只报系统绝对值）',
              '建议 A：没有基线，0.70 这个数没有解释力']],
            [1.1, 5.6, 6.2, 3.5], size=8.6, align=['c', 'l', 'l', 'l'])

    # ===================== 十 =====================
    d.h1('十、交付物与复现')
    d.table(['文件', '内容'],
            [['⑨评测口径草案_v0.1.docx', '本文'],
             ['⑨评测查询件与指标表_v0.1.xlsx', '①查询清单 50 件 ②分层与覆盖 ③标注表模板 ④口径速查 ⑤指标定义 ⑥规则候选池'],
             ['附件/预选评测查询件_50件.csv', '机读版查询清单（含 SHA、外形特征、结构构成、选取理由）'],
             ['附件/规则候选池_50x15.csv', '50 × 15 的外形特征近邻，池化种子'],
             ['脚本/extract_features.py', '从 561 个 STEP 抽面类型构成与圆柱半径'],
             ['脚本/select_queries.py', '按配额与哈希选 50 件；生成规则候选池'],
             ['脚本/facts.py、build_xlsx.py、build_docx.py', '文内所有数字、图表、清单的生成脚本']],
            [6.2, 10.2], size=9, align=['l', 'l'])
    d.p('复现：python scripts/extract_features.py && python scripts/select_queries.py && python scripts/facts.py，'
        '再跑两个 build 脚本即可重出本文与表。种子固定 20261117，两次运行结果应逐字节一致。')

    # ===================== 附录 A =====================
    d.h1('附录 A　标注速查卡')
    d.p('建议打印一页贴在显示器旁。判一对最多两分钟；判不了记 ?。')
    t = d.table(['问自己', '看什么', '怎么落级'],
                [['① 是同一件吗？', '文件名/SHA/是否字节重复', '是 → 排除，不进池（这不是相似判定）'],
                 ['② 外形像不像？', 'L/M、M/S、填充率三个数', '≤15%/≤0.05 → 同族 S；≤50%/≤0.30 → 近 M；否则 异 D'],
                 ['③ 结构像不像？', '平面/圆柱/锥面的构成与数量', '类型同、数量差 ≤1 → 同 S；差 2–4 → 中 M；否则 异 D'],
                 ['④ 查矩阵得几级？', 'S/M × S/M/D', '见 §2.4 表 2-2'],
                 ['⑤ 要扣修饰吗？', '主半径比、镜像、缩放', '半径比 >2 降一级；1.25–2 封顶 L2；镜像封顶 L2'],
                 ['⑥ 还拿不准？', '—', '记 ?，进仲裁；不许默认 1']],
                [4.0, 5.6, 6.8], size=8.8, align=['l', 'l', 'l'])
    d.p('判定口号：**先比外形，再比结构，最后看孔有多大；不能替代就不给 3。**', size=10, bold=True, color=NAVY)

    # ===================== 附录 B =====================
    sec = d.d.add_section(WD_SECTION.NEW_PAGE)
    shrink_break_paragraph(d.d)
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width = Cm(29.7)
    sec.page_height = Cm(21)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(1.8)
    sec.left_margin = Cm(2.0)
    sec.right_margin = Cm(2.0)

    d.h1('附录 B　50 件预选查询件清单')
    d.p('全部取自 ⑤ 评测子集，与算法实验、调试集零交集。“本机近邻”指在本机 561 件可判定池内、'
        '标准化特征距离 0.5 以内的件数，只用于抽样质控，**不是真值**。机读版见 CSV 附件。', size=8.5)
    rows = []
    for r in Q:
        rows.append([r['no'], r['file'], r['category'], short_tag(r),
                     f"{r['faces']}（{r['n_plane']}/{r['n_cyl']}/{r['n_cone']}）",
                     f"{float(r['lm']):.2f}", f"{float(r['ms']):.2f}", f"{float(r['fill']):.3f}",
                     f"{float(r['r_max']):.2f}" if r['r_max'] else '—',
                     r['pick']])
    d.table(['#', '文件', '大类', '档', '面数（平/柱/锥）', 'L/M', 'M/S', '填充率', '主半径', '选取理由与判定线索'],
            rows, [0.9, 2.5, 2.2, 1.4, 2.5, 1.3, 1.3, 1.6, 1.6, 9.8], size=7.4,
            align=['c', 'l', 'l', 'c', 'c', 'c', 'c', 'c', 'c', 'l'], header_size=7.8)

    # ===================== 附录 C =====================
    sec = d.d.add_section(WD_SECTION.NEW_PAGE)
    shrink_break_paragraph(d.d)
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.4)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.3)
    sec.right_margin = Cm(2.3)

    d.h1('附录 C　公式')
    d.p('**DCG@K** = Σ(i=1..K) (2^{g_i} − 1) / log2(i + 1)，g_i 为第 i 位的等级（3/2/1/0）。', size=9.5)
    d.p('**IDCG@K** = 把该查询池内所有已判件按等级降序排列后，用同一公式算到第 K 位。', size=9.5)
    d.p('**nDCG@K** = DCG@K / IDCG@K；若 IDCG@K = 0（池内无 g≥1），该查询不参与平均并单独计数。', size=9.5)
    d.p('**Recall@K（池内）** = |前 K 中 g≥2 的件| / |池内 g≥2 的件|。分母为 0 的查询不参与平均。', size=9.5)
    d.p('**P@K** = |前 K 中 g≥2 的件| / K。**MRR@10** = max(1 / rank(首个 g=3))，无则 0。', size=9.5)
    d.p('**L3@10 命中率** = 前 10 至少含 1 个 g=3 的查询数 / 参与统计的查询数。', size=9.5)
    d.p('**FPR@10** = 前 10 中 g=0 的件数 / 10，按查询平均。', size=9.5)
    d.p('**稳定性 Jaccard** = |A∩B| / |A∪B|，A、B 为同一查询两次运行的前 10 集合，取三次两两最小值。', size=9.5)
    d.p('**κ（二次加权）** = 1 − Σ w_ij·O_ij / Σ w_ij·E_ij，w_ij = ((i−j)/(K−1))²，等级 0–3（K=4）。', size=9.5)

    d.p('— 完 —', size=9, color=GREY, align='center')

    d.save(DOCX)
    print('saved', DOCX)


if __name__ == '__main__':
    build()


