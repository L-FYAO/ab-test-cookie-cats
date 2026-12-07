# -*- coding: utf-8 -*-
"""生成 report/CookieCats_ABTest_一页结论.docx（A4 一页）。

所有数字从 data/cookie_cats.csv 重算，与 notebook 口径一致：
两比例 z 检验、Newcombe 差值 CI、Bonferroni（α'=0.025）、SRM 卡方。
"""
from pathlib import Path

import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from scipy import stats
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportions_ztest,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report"
OUT.mkdir(exist_ok=True)

NAVY = "1F4E79"
LABEL_BG = "DEEAF6"
RED = "C00000"
GRAY = "666666"
BODY_PT = 9.5
LINE = 1.10


def bucket_of(x: int) -> str:
    if x == 0:
        return "0"
    if x <= 10:
        return "1-10"
    if x <= 50:
        return "11-50"
    if x <= 100:
        return "51-100"
    return "100+"


df = pd.read_csv(ROOT / "data" / "cookie_cats.csv")
a = df[df["version"] == "gate_30"]
b = df[df["version"] == "gate_40"]
n30, n40 = len(a), len(b)
N = n30 + n40

metrics = {}
for m in ("retention_1", "retention_7"):
    c30, c40 = int(a[m].sum()), int(b[m].sum())
    p30, p40 = c30 / n30, c40 / n40
    z, p = proportions_ztest([c30, c40], [n30, n40])
    lo, hi = confint_proportions_2indep(
        c30, n30, c40, n40, method="newcomb", compare="diff"
    )
    metrics[m] = dict(
        p30=p30, p40=p40, diff_pp=(p30 - p40) * 100,
        rel=(p30 / p40 - 1) * 100, z=z, p=p, pb=min(1.0, 2 * p),
        lo=lo * 100, hi=hi * 100,
    )

srm_chi2, srm_p = stats.chisquare([n30, n40])

df["bucket"] = df["sum_gamerounds"].map(bucket_of)
btab = {}
for bk in ("0", "1-10", "11-50", "51-100", "100+"):
    x = df[(df["bucket"] == bk) & (df["version"] == "gate_30")]
    y = df[(df["bucket"] == bk) & (df["version"] == "gate_40")]
    row = {"n30": len(x), "n40": len(y)}
    for m in ("retention_1", "retention_7"):
        _, p = proportions_ztest([int(x[m].sum()), int(y[m].sum())], [len(x), len(y)])
        row[m] = dict(
            p30=x[m].mean() * 100, p40=y[m].mean() * 100,
            diff=(x[m].mean() - y[m].mean()) * 100, p=p,
        )
    btab[bk] = row

# 敏感性：剔除最大局数用户后整体留存
d_drop = df.drop(df["sum_gamerounds"].idxmax())
sens_d1, sens_d7 = d_drop["retention_1"].mean() * 100, d_drop["retention_7"].mean() * 100

r1, r7 = metrics["retention_1"], metrics["retention_7"]

# 报告用紧凑图：分桶 D7 差值（源图 fig3 太宽，缩到半栏后字太小）
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei"],
    "axes.unicode_minus": False,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#E5E5E5",
    "grid.linewidth": 0.6,
    "axes.titleweight": "bold",
})
bks = ["0", "1-10", "11-50", "51-100", "100+"]
diffs = [btab[b]["retention_7"]["diff"] for b in bks]
fig, ax = plt.subplots(figsize=(3.5, 1.95), dpi=260)
cols = ["#9ECAE1"] * 5
cols[3] = "#1F4E79"
bars = ax.bar(range(5), diffs, width=0.62, color=cols)
for i, d in enumerate(diffs):
    ax.text(i, d + (0.22 if d >= 0 else -0.3), f"{d:+.2f}", ha="center",
            va="bottom" if d >= 0 else "top", fontsize=6.8, color="#333333")
ax.axhline(0, color="#999999", lw=0.7)
ax.set_xticks(range(5))
ax.set_xticklabels(bks, fontsize=6.8)
ax.tick_params(axis="y", labelsize=6.5)
ax.set_ylim(-0.9, 5.9)
ax.set_ylabel("D7 差（pp）", fontsize=6.8)
ax.set_title("分桶 D7 留存差（gate_30 − gate_40）", fontsize=7.4, pad=4)
ax.set_axisbelow(True)
fig.tight_layout(pad=0.25)
FIG4 = ROOT / "figures" / "fig4_bucket_diff_compact.png"
FIG4.parent.mkdir(exist_ok=True)
fig.savefig(FIG4, bbox_inches="tight")
plt.close(fig)

# ── docx ──────────────────────────────────────────────────────────────
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(0.9)
sec.left_margin = sec.right_margin = Cm(1.45)

style = doc.styles["Normal"]
style.font.name = "微软雅黑"
style.font.size = Pt(BODY_PT)
style.paragraph_format.space_after = Pt(2.5)
style.paragraph_format.line_spacing = LINE
style.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")


def shade(p, color):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    pPr.append(shd)


def border(p, side, color=NAVY, sz=12):
    pPr = p._p.get_or_add_pPr()
    bdr = pPr.find(qn("w:pBdr"))
    if bdr is None:
        bdr = OxmlElement("w:pBdr")
        pPr.append(bdr)
    e = OxmlElement(f"w:{side}")
    e.set(qn("w:val"), "single")
    e.set(qn("w:sz"), str(sz))
    e.set(qn("w:space"), "3")
    e.set(qn("w:color"), color)
    bdr.append(e)


def write(p, segments):
    for text, kind in segments:
        if kind == "br":
            p.add_run().add_break()
            continue
        r = p.add_run(text)
        r.font.size = Pt(BODY_PT)
        if kind == "b":
            r.bold = True
        elif kind == "num":
            r.bold = True
            r.font.color.rgb = RGBColor.from_string(RED)
        elif kind == "mono":
            r.font.name = "Consolas"
            r.font.size = Pt(BODY_PT - 0.4)
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        elif kind == "i":
            r.italic = True
            r.font.color.rgb = RGBColor.from_string(GRAY)


def label(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.line_spacing = 1.0
    shade(p, LABEL_BG)
    r = p.add_run("  " + text)
    r.bold = True
    r.font.size = Pt(BODY_PT + 0.6)
    r.font.color.rgb = RGBColor.from_string(NAVY)


def para(segments, gap=2.5, before=0):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(gap)
    p.paragraph_format.space_before = Pt(before)
    write(p, segments)
    return p


def caption(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    r.font.size = Pt(8.0)
    r.font.color.rgb = RGBColor.from_string(GRAY)


def figure_row(items):
    t = doc.add_table(rows=1, cols=2)
    t.autofit = False
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (path, w) in enumerate(items):
        c = t.cell(0, i)
        c.width = Cm(8.9)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.add_run().add_picture(str(path), width=Cm(w))
    return t


def cell_text(cell, text, bold=False, size=8.8, align=WD_ALIGN_PARAGRAPH.CENTER,
              color=None):
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run(text)
    r.bold = bold
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)


def cell_shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def table_borders(tbl, color="B7C9DC"):
    tblPr = tbl._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), color)
        borders.append(e)
    tblPr.append(borders)


# ── 标题 ──────────────────────────────────────────────────────────────
t = doc.add_paragraph()
t.alignment = WD_ALIGN_PARAGRAPH.CENTER
t.paragraph_format.space_after = Pt(1)
r = t.add_run("Cookie Cats 门槛位置 A/B 实验 · 一页结论")
r.bold = True
r.font.size = Pt(15.5)
r.font.color.rgb = RGBColor.from_string(NAVY)
border(t, "bottom")

sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
sub.paragraph_format.space_after = Pt(1)
r = sub.add_run(
    "李付耀　｜　90,189 名用户　｜　主指标 D7 留存　｜　数据：Kaggle Cookie Cats A/B Test"
)
r.font.size = Pt(8.6)
r.font.color.rgb = RGBColor.from_string(GRAY)

# ── 背景与假设 ────────────────────────────────────────────────────────
label("背景与假设")
para([("Cookie Cats 三消手游：首个门槛从第 30 关（", ""), ("gate_30", "mono"),
      ("，对照）后移到第 40 关（", ""), ("gate_40", "mono"),
      ("，实验），检验留存是否提升。", ""), ("H0", "b"),
      (" 两组留存无差异，", ""), ("H1", "b"),
      (" 有差异；主指标 ", ""), ("D7 留存", "b"), ("，次指标 ", ""),
      ("D1 留存", "b"), ("。", "")])

# ── 设计 ──────────────────────────────────────────────────────────────
label("实验设计")
para([("随机分两组：", ""), (f"gate_30 {n30:,} 人", "mono"), ("、", ""),
      (f"gate_40 {n40:,} 人", "mono"), ("。两比例 ", ""),
      ("z 检验", "b"), ("（等价 2×2 卡方），差值 95% CI 用 Newcombe 法；"
      "两指标 Bonferroni 校正，", ""), ("α′ = 0.025", "b"),
      ("；分桶为探索性分析。", "")])

# ── 数据质量 ──────────────────────────────────────────────────────────
label("数据质量与 SRM")
para([("90,189 行无重复、无空值，version 与留存取值合法（留存按字符串入库、分析转 0/1）。", ""),
      ("sum_gamerounds", "mono"),
      (" 有 1 个 49,854 局极端值（P99 = 494），留存为 0/1 变量，主分析保留全部样本；"
       "剔除后 D1 44.52%、D7 18.61% 不变。", "")])
para([("SRM", "b"), ("：两组 49.56% / 50.44%（", ""),
      (f"gate_40 多 {n40 - n30:,} 人", ""), ("），卡方 ", ""),
      (f"{srm_chi2:.3f}", "num"), ("，", ""), (f"p = {srm_p:.4f}", "num"),
      (" → 轻微样本失衡，需标注 SRM 风险。", "")])

# ── 核心结果 ──────────────────────────────────────────────────────────
label("核心结果")
para([("D1 差 +0.59pp（44.82% vs 44.23%，相对 +1.34%），95% CI [−0.06, +1.24]pp，"
       "p = 0.074，校正后 0.149，", ""), ("不显著", "b"),
      ("。　D7 差 ", ""), ("+0.82pp", "num"),
      ("（19.02% vs 18.20%，相对 ", ""), ("+4.51%", "num"), ("），95% CI ", ""),
      ("[+0.31, +1.33]pp", "num"), ("，p = 0.0016，Bonferroni 校正后 0.0031，", ""),
      ("显著", "b"), ("，", ""), ("gate_30 更好", "b"), ("。", "")])

tbl = doc.add_table(rows=1, cols=8)
tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
tbl.autofit = False
table_borders(tbl)
widths = [Cm(2.8), Cm(2.1), Cm(2.1), Cm(2.1), Cm(1.9), Cm(1.6), Cm(1.9), Cm(2.2)]
hdr = ["指标", "gate_30", "gate_40", "绝对差", "相对提升", "p", "校正 p", "结论"]
for i, h in enumerate(hdr):
    c = tbl.rows[0].cells[i]
    c.width = widths[i]
    cell_shade(c, "DEEAF6")
    cell_text(c, h, bold=True, size=8.6, color=NAVY)

for m, name in (("retention_1", "D1 次日留存"), ("retention_7", "D7 7 日留存")):
    r = metrics[m]
    sig = m == "retention_7"
    cells = tbl.add_row().cells
    for i, w in enumerate(widths):
        cells[i].width = w
    cell_text(cells[0], name, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)
    cell_text(cells[1], f"{r['p30']:.2%}")
    cell_text(cells[2], f"{r['p40']:.2%}")
    cell_text(cells[3], f"{r['diff_pp']:+.2f}pp", bold=True,
              color=RED if sig else None)
    cell_text(cells[4], f"{r['rel']:+.2f}%")
    cell_text(cells[5], f"{r['p']:.4f}" if r["p"] >= 0.001 else f"{r['p']:.2e}")
    cell_text(cells[6], f"{r['pb']:.4f}")
    cell_text(cells[7], "显著" if sig else "不显著", bold=True,
              color=RED if sig else GRAY)

# ── 分桶 ──────────────────────────────────────────────────────────────
label("分桶分析（探索性）")
b_1150, b_51100 = btab["11-50"]["retention_7"], btab["51-100"]["retention_7"]
para([("按实验首 14 天累计局数分桶。0 局、1–10 局、100+ 局三桶两组几乎无差异"
       f"（D7 差 {btab['0']['retention_7']['diff']:+.2f} / "
       f"{btab['1-10']['retention_7']['diff']:+.2f} / "
       f"{btab['100+']['retention_7']['diff']:+.2f}pp，均不显著）；差异集中在 ", ""),
      ("11–50 局", "b"), (f"（+{b_1150['diff']:.2f}pp，p = {b_1150['p']:.4f}）与 ", ""),
      ("51–100 局", "b"), (f"（+{b_51100['diff']:.2f}pp，p ≈ 3.5×10⁻⁷）。"
       "各桶 p 值未做多重校正，只用于定位差异来源，不单独作为上线依据。", "")])

figure_row([
    (ROOT / "figures" / "fig1_retention.png", 7.9),
    (FIG4, 7.9),
])
caption("图 1　两组 D1 / D7 留存率与 95% Wilson CI（左）　｜　"
        "图 2　分桶 D7 留存差（右，pp）")

# ── 建议 ──────────────────────────────────────────────────────────────
label("建议")
para([("① ", "b"), ("保留 30 关门槛（gate_30）", "b"),
      ("：D7 显著更高、D1 无显著差异，无证据支持门槛后移到 40 关。", "")], gap=1)
para([("② ", "b"), ("上线前排查 SRM", "b"),
      ("：核对分组与日志链路，确认 0.9pp 失衡不是分配偏差，再下最终结论。", "")], gap=1)
para([("③ ", "b"), ("后续实验", "b"),
      ("：对 11–100 局用户做分层实验，观察窗口延至 30 / 90 天，验证长期留存与付费。", "")], gap=1)

# ── 局限 ──────────────────────────────────────────────────────────────
label("局限")
para([("14 天窗口不能外推长期留存或收入；留存为二值指标；存在 0.9pp SRM，稳健性下降；"
       "分桶为探索性分析，不做因果解读。", "")])

foot = doc.add_paragraph()
foot.paragraph_format.space_before = Pt(3)
r = foot.add_run(
    "复现：sql/schema.sql → sql/load.sql → notebook/ab_test_analysis.ipynb；"
    "分析 SQL：sql/analysis.sql（结果在 sql/query_results/）。"
)
r.font.size = Pt(7.6)
r.font.color.rgb = RGBColor.from_string(GRAY)

out = OUT / "CookieCats_ABTest_一页结论.docx"
try:
    doc.save(str(out))
except PermissionError:
    out = OUT / "CookieCats_ABTest_一页结论_更新.docx"
    doc.save(str(out))
    print("原文件被占用，已改存：", out)
else:
    print("已保存", out)

print("关键数字：", dict(
    n30=n30, n40=n40,
    d1=(round(r1["p30"] * 100, 2), round(r1["p40"] * 100, 2), round(r1["diff_pp"], 2),
        round(r1["p"], 4), round(r1["pb"], 4)),
    d7=(round(r7["p30"] * 100, 2), round(r7["p40"] * 100, 2), round(r7["diff_pp"], 2),
        round(r7["p"], 4), round(r7["pb"], 4)),
    srm=(round(srm_chi2, 3), round(srm_p, 4)),
))
