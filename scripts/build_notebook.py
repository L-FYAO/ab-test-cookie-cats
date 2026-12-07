# -*- coding: utf-8 -*-
"""生成 notebook/ab_test_analysis.ipynb（再交给 nbconvert --execute 执行）。"""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "notebook" / "ab_test_analysis.ipynb"

nb = nbf.v4.new_notebook()
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Cookie Cats 门槛位置 A/B 实验分析

**背景**：Cookie Cats 是一款三消手游。实验把第一个门槛从第 30 关（`gate_30`，对照）移到第 40 关（`gate_40`，实验），检验门槛位置是否影响留存。

**假设**：H0 两组留存率无差异；H1 有差异。
**指标**：主指标 D7 留存（7 日内回访），次指标 D1 留存（次日回访）。
**检验口径**：两比例 z 检验（等价于 2×2 卡方），双侧 α=0.05；两个指标做 Bonferroni 校正，单指标阈值 α'=0.025。
**数据**：`data/cookie_cats.csv`，90,189 名用户。
""")

code(r"""
import numpy as np
import pandas as pd
from pathlib import Path

import matplotlib.pyplot as plt
from scipy import stats
from statsmodels.stats.proportion import (
    proportions_ztest,
    proportion_confint,
    confint_proportions_2indep,
)

plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei"],
    "axes.unicode_minus": False,
    "figure.dpi": 130,
    "savefig.dpi": 220,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "axes.titleweight": "bold",
})

ROOT = Path.cwd().parent if Path.cwd().name == "notebook" else Path.cwd()
DATA = ROOT / "data" / "cookie_cats.csv"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
C30, C40 = "#2F6DB4", "#E07B39"
print("数据文件:", DATA.resolve())
""")

md("## 1. 读取数据")

code(r"""
df = pd.read_csv(DATA)
print(f"原始数据：{df.shape[0]:,} 行 × {df.shape[1]} 列")
df.head()
""")

md(r"""
## 2. 数据质量检查

任务要求检查重复、空值、取值域，并做 SRM（Sample Ratio Mismatch，样本比例失衡）检验。
""")

code(r"""
n = len(df)
dup = int(df["userid"].duplicated().sum())
nulls = int(df.isna().sum().sum())
bad = {
    "version 取值异常": int((~df["version"].isin(["gate_30", "gate_40"])).sum()),
    "retention_1 取值异常": int((~df["retention_1"].isin([True, False])).sum()),
    "retention_7 取值异常": int((~df["retention_7"].isin([True, False])).sum()),
    "sum_gamerounds < 0": int((df["sum_gamerounds"] < 0).sum()),
}
print(f"重复 userid：{dup}")
print(f"空值总数：{nulls}")
for k, v in bad.items():
    print(f"{k}：{v}")
""")

code(r"""
n30 = int((df["version"] == "gate_30").sum())
n40 = int((df["version"] == "gate_40").sum())
N = n30 + n40
srm_chi2, srm_p = stats.chisquare([n30, n40])

print(f"gate_30：{n30:,} 人    gate_40：{n40:,} 人")
print(f"实际占比：gate_30 {n30 / N:.2%} / gate_40 {n40 / N:.2%}")
print(f"SRM 卡方检验（H0 = 50/50）：chi2 = {srm_chi2:.3f}, p = {srm_p:.4f}")
print("→ p < 0.01，存在轻微样本比例失衡，需要在结论中标注 SRM 风险。")
""")

md(r"""
## 3. 异常值与分布

`sum_gamerounds` 有一个 49,854 局的极端用户，其余用户 P99 只有 494 局。
**处理决定**：留存是 0/1 变量，单个用户的极端局数不会改变留存率；主分析**保留全部样本**，分布图在 P99 处截断显示。下面用「剔除该用户」做敏感性核对。
""")

code(r"""
rounds = df["sum_gamerounds"]
p50, p90, p99, p999 = rounds.quantile([0.5, 0.9, 0.99, 0.999])
mx = df.loc[rounds.idxmax()]
print(f"sum_gamerounds：最小 {rounds.min()}，中位数 {p50:.0f}，P90 {p90:.0f}，"
      f"P99 {p99:.0f}，P99.9 {p999:,.0f}，最大 {rounds.max():,}")
print(f"0 局用户：{(rounds == 0).sum():,} 人")
print(f"最大异常值：userid={mx.userid}, version={mx.version}, "
      f"局数={mx.sum_gamerounds:,}, D1={mx.retention_1}, D7={mx.retention_7}")
""")

code(r"""
sens = []
for label, d in [
    ("全部用户", df),
    ("剔除局数最大 1 人", df.drop(rounds.idxmax())),
]:
    a = d[d["version"] == "gate_30"]
    b = d[d["version"] == "gate_40"]
    sens.append({
        "样本": label,
        "gate_30 n": len(a),
        "gate_40 n": len(b),
        "gate_30 D1": a["retention_1"].mean(),
        "gate_40 D1": b["retention_1"].mean(),
        "gate_30 D7": a["retention_7"].mean(),
        "gate_40 D7": b["retention_7"].mean(),
    })
sens = pd.DataFrame(sens)
sens.style.format({
    "gate_30 D1": "{:.4%}", "gate_40 D1": "{:.4%}",
    "gate_30 D7": "{:.4%}", "gate_40 D7": "{:.4%}",
})
""")

code(r"""
clip = int(round(p99))
bins = np.arange(0, clip + 5, 5)
fig, ax = plt.subplots(figsize=(7.4, 3.9))
n_above = int((df["sum_gamerounds"] > clip).sum())
for v, c in [("gate_30", C30), ("gate_40", C40)]:
    vals = df.loc[(df["version"] == v) & (df["sum_gamerounds"] <= clip), "sum_gamerounds"]
    ax.hist(vals, bins=bins, histtype="step", lw=1.8, color=c,
            label=f"{v}（n={int((df['version'] == v).sum()):,}）")
ax.set_yscale("log")
ax.set_xlabel(f"实验首 14 天累计游戏局数（仅显示 ≤ P99 = {clip}）")
ax.set_ylabel("用户数（对数轴）")
ax.set_title("两组游戏局数分布（对数纵轴）")
ax.legend(frameon=False)
ax.text(0.99, 0.93, f"另有 {n_above:,} 人局数 > {clip}，未显示（含 1 人 49,854 局）",
        transform=ax.transAxes, ha="right", fontsize=8, color="#666")
fig.tight_layout()
fig.savefig(FIG / "fig2_gamerounds_dist.png", bbox_inches="tight")
plt.show()
""")

md(r"""
## 4. 核心指标与显著性检验

对 D1、D7 分别计算：两组留存率、绝对差（pp）、相对提升、两比例 z 检验、差值 95% 置信区间（Newcombe），并用 Bonferroni 校正判断显著性。
""")

code(r"""
results = {}
for metric, label in [("retention_1", "D1 次日留存"), ("retention_7", "D7 7日留存")]:
    a = df.loc[df["version"] == "gate_30", metric]
    b = df.loc[df["version"] == "gate_40", metric]
    c30, c40 = int(a.sum()), int(b.sum())
    p30, p40 = c30 / len(a), c40 / len(b)
    z, p = proportions_ztest([c30, c40], [len(a), len(b)])
    lo, hi = confint_proportions_2indep(
        c30, len(a), c40, len(b), method="newcomb", compare="diff"
    )
    results[metric] = {
        "label": label,
        "gate_30": p30, "gate_40": p40,
        "diff_pp": (p30 - p40) * 100,
        "rel_lift_pct": (p30 / p40 - 1) * 100,
        "z": z, "p": p,
        "ci_low_pp": lo * 100, "ci_high_pp": hi * 100,
        "n30": len(a), "n40": len(b),
    }

ALPHA = 0.05
M_TESTS = 2
alpha_bonf = ALPHA / M_TESTS
for m in ["retention_1", "retention_7"]:
    r = results[m]
    p_adj = min(1.0, r["p"] * M_TESTS)
    sig = "显著" if p_adj < ALPHA else "不显著"
    print(
        f"{r['label']}：gate_30 {r['gate_30']:.2%} vs gate_40 {r['gate_40']:.2%}，"
        f"差 {r['diff_pp']:+.2f}pp（相对 {r['rel_lift_pct']:+.2f}%），"
        f"z={r['z']:.3f}，p={r['p']:.4f}，"
        f"95%CI [{r['ci_low_pp']:+.2f}, {r['ci_high_pp']:+.2f}]pp；"
        f"Bonferroni 校正后 p={p_adj:.4f}（α'={alpha_bonf:.3f}）→ {sig}"
    )
""")

code(r"""
fig, ax = plt.subplots(figsize=(7.4, 4.2))
metrics = ["retention_1", "retention_7"]
labels = ["D1 次日留存", "D7 7日留存"]
x = np.arange(len(metrics))
w = 0.34
for i, (v, c) in enumerate([("gate_30", C30), ("gate_40", C40)]):
    vals, los, his = [], [], []
    for m in metrics:
        r = results[m]
        nv = r["n30"] if v == "gate_30" else r["n40"]
        lo, hi = proportion_confint(r[v] * nv, nv, method="wilson")
        vals.append(r[v] * 100)
        los.append(lo * 100)
        his.append(hi * 100)
    vals = np.array(vals)
    err = np.array([vals - los, his - vals])
    bars = ax.bar(x + (i - 0.5) * w, vals, w, color=c, label=v,
                  yerr=err, capsize=4, error_kw={"lw": 1, "ecolor": "#444"})
    ax.bar_label(bars, fmt="%.2f%%", padding=6, fontsize=9)

for j, m in enumerate(metrics):
    r = results[m]
    verdict = "显著" if min(1, r["p"] * M_TESTS) < ALPHA else "不显著"
    ax.text(x[j], 56, f"差 {r['diff_pp']:+.2f}pp\np={r['p']:.4f}（{verdict}）",
            ha="center", va="center", fontsize=9)
ax.set_xticks(x, labels)
ax.set_ylim(0, 62)
ax.set_ylabel("留存率（%）")
ax.set_title("两组留存率与 95% Wilson 置信区间")
ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=9)
fig.tight_layout()
fig.savefig(FIG / "fig1_retention.png", bbox_inches="tight")
plt.show()
""")

md(r"""
## 5. 分桶分析

按实验首 14 天累计局数分桶：0、1–10、11–50、51–100、100+，检查两组留存差异是否集中在某类用户。
> 分桶检验为**探索性分析**，各桶 p 值未做多重校正，只用于定位差异来源。
""")

code(r"""
def bucket_of(x):
    if x == 0:
        return "0"
    if x <= 10:
        return "1-10"
    if x <= 50:
        return "11-50"
    if x <= 100:
        return "51-100"
    return "100+"

df["bucket"] = df["sum_gamerounds"].map(bucket_of)
order = ["0", "1-10", "11-50", "51-100", "100+"]
rows = []
for b in order:
    a = df[(df["bucket"] == b) & (df["version"] == "gate_30")]
    c = df[(df["bucket"] == b) & (df["version"] == "gate_40")]
    d1_z, d1_p = proportions_ztest([a["retention_1"].sum(), c["retention_1"].sum()], [len(a), len(c)])
    d7_z, d7_p = proportions_ztest([a["retention_7"].sum(), c["retention_7"].sum()], [len(a), len(c)])
    rows.append({
        "桶": b, "gate_30 n": len(a), "gate_40 n": len(c),
        "D1 gate_30": a["retention_1"].mean(), "D1 gate_40": c["retention_1"].mean(),
        "D1 差(pp)": (a["retention_1"].mean() - c["retention_1"].mean()) * 100,
        "D7 gate_30": a["retention_7"].mean(), "D7 gate_40": c["retention_7"].mean(),
        "D7 差(pp)": (a["retention_7"].mean() - c["retention_7"].mean()) * 100,
        "D7 p": d7_p,
    })
btab = pd.DataFrame(rows)
btab.style.format({
    "D1 gate_30": "{:.2%}", "D1 gate_40": "{:.2%}", "D1 差(pp)": "{:+.2f}",
    "D7 gate_30": "{:.2%}", "D7 gate_40": "{:.2%}", "D7 差(pp)": "{:+.2f}",
    "D7 p": "{:.4f}",
})
""")

code(r"""
fig, axes = plt.subplots(1, 2, figsize=(11, 4.0), gridspec_kw={"width_ratios": [1.15, 1]})
x = np.arange(len(order))
w = 0.36

ax = axes[0]
v30 = btab["D7 gate_30"] * 100
v40 = btab["D7 gate_40"] * 100
b1 = ax.bar(x - w / 2, v30, w, color=C30, label="gate_30")
b2 = ax.bar(x + w / 2, v40, w, color=C40, label="gate_40")
ax.bar_label(b1, fmt="%.1f", padding=2, fontsize=8)
ax.bar_label(b2, fmt="%.1f", padding=2, fontsize=8)
ax.set_xticks(x, order)
ax.set_ylabel("D7 留存率（%）")
ax.set_title("分桶 D7 留存")
ax.legend(frameon=False)

ax = axes[1]
d1d = btab["D1 差(pp)"]
d7d = btab["D7 差(pp)"]
b1 = ax.bar(x - w / 2, d1d, w, color="#7FA8D9", label="D1")
b2 = ax.bar(x + w / 2, d7d, w, color="#F0A56B", label="D7")
fmt = lambda v: "0.0" if abs(v) < 0.05 else f"{v:+.1f}"
ax.bar_label(b1, labels=[fmt(v) for v in d1d], padding=2, fontsize=8)
ax.bar_label(b2, labels=[fmt(v) for v in d7d], padding=2, fontsize=8)
ax.axhline(0, color="#333", lw=0.8)
ax.set_xticks(x, order)
ax.set_ylabel("gate_30 − gate_40（pp）")
ax.set_title("分桶留存差")
ax.legend(frameon=False)

fig.suptitle("分桶分析：差异集中在 11–100 局用户", fontweight="bold")
fig.tight_layout()
fig.savefig(FIG / "fig3_bucket_retention.png", bbox_inches="tight")
plt.show()
""")

md(r"""
## 6. 结论与限制

**结论（基于本数据）**
1. **D1 次日留存**：gate_30 44.82% vs gate_40 44.23%，差 +0.59pp，p≈0.074；Bonferroni 校正后不显著。
2. **D7 7日留存**：gate_30 19.02% vs gate_40 18.20%，差 +0.82pp（相对 +4.5%），p≈0.0016；即使按 α'=0.025 也显著，方向是 **gate_30（30 关门槛）更好**。
3. **差异来源**：提升集中在 11–100 局的中度参与用户，尤其 51–100 局桶（D7 +4.78pp）；0 局与 100+ 局桶几乎无差异。
4. **SRM**：两组 44,700 / 45,489（49.56% / 50.44%），卡方 p≈0.009，存在轻微失衡，需在报告中标注。

**限制**
- 单个游戏的 14 天观察窗口，不能外推到长期留存或付费。
- 留存是 0/1 变量，无法区分回访频次与时长。
- 存在 SRM，说明分配或日志可能有细微问题，结论稳健性下降；上线前应先排查分群链路。
- 分桶结果为探索性分析（未做多重校正），解释时应保守。
""")

code(r"""
print("复现核对：")
print(f"  样本量 {N:,}（gate_30 {n30:,} / gate_40 {n40:,}），SRM p={srm_p:.4f}")
for m in ["retention_1", "retention_7"]:
    r = results[m]
    print(f"  {r['label']}: {r['gate_30']:.2%} vs {r['gate_40']:.2%}, "
          f"diff={r['diff_pp']:+.2f}pp, p={r['p']:.4f}")
print("  51-100 桶 D7 差 = "
      f"{btab.loc[btab['桶'] == '51-100', 'D7 差(pp)'].iloc[0]:+.2f}pp")
print("  → 结论：保留 gate_30，但先排查 SRM；D7 提升主要来自 11–100 局用户。")
""")

nb["cells"] = cells
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nb.metadata["language_info"] = {"name": "python"}
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, OUT)
print("written", OUT)
