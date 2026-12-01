"""把 ④ 号的环套类 3×2 拼图裁成一条三联图：平垫圈 / 厚壁圆环 / 长管。

原图由 ④ 的 render_examples.py 生成：1200×905，3 列 2 行，
每格 360×360，列起点 x = 20/420/820，行起点 y = 55/475，格下两行文字在 y+350 与 y+376。
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / 'raw' / 'd4' / '④号零件分类提交版_20261117' / '技术附件' / '分类示例图' / '环套类.png'
OUT = ROOT.parent / 'figs' / '环套三联图.png'

# (列, 行)：左上平垫圈、右上厚壁圆环、右下长管
PICKS = [(0, 0), (2, 0), (2, 1)]
CELL_W, CELL_H = 380, 400
COL_X = [20, 420, 820]
ROW_Y = [55, 475]

src = Image.open(SRC).convert('RGB')
panels = []
for col, row in PICKS:
    x = COL_X[col]
    y = ROW_Y[row]
    panels.append(src.crop((x, y, x + CELL_W, y + CELL_H)))

w = CELL_W * len(panels)
canvas = Image.new('RGB', (w, CELL_H), 'white')
for i, p in enumerate(panels):
    canvas.paste(p, (i * CELL_W, 0))
canvas.save(OUT)
print('saved', OUT, canvas.size)

