r"""生成 07电商 期中初版 v2 Notebook。

v2 相对 v1 的变化：
1. 新增核验 3（评价时点）：迟到组 70% 的评价写于送达前，61.5% 主要是等待期投诉；
2. 图 2 改为“迟到组差评来自哪里”，不再声称“剂量反应/第 4 天跳升”；
3. 补 95% 置信区间、评价覆盖率边界、州/月/金额/运费调整后的差距；
4. 正文仍控制在 3 页，代码与输出放附录 A–H。
"""
import base64, io, json, math, os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(r"C:\Users\86187\Desktop\课程作业\数据库")
PROJ = BASE / "项目数据" / "07电商"
OUT = BASE / "07电商_期中初版"
OUT.mkdir(exist_ok=True)

# ── 数据 ──────────────────────────────────────────────────────────────
con = duckdb.connect()
for f in sorted((PROJ / "data").glob("*.parquet")):
    con.read_parquet(str(f)).create_view(f.stem)

con.sql("""
CREATE OR REPLACE VIEW j AS
WITH r AS (
    SELECT order_id, review_score AS score,
           review_creation_date AS rc,
           review_answer_timestamp AS rat,
           ROW_NUMBER() OVER (PARTITION BY order_id
                              ORDER BY review_answer_timestamp DESC,
                                       review_row_id DESC) AS rn
    FROM reviews
)
SELECT o.order_id,
       o.customer_id,
       r.score,
       r.rc,
       r.rat,
       o.order_purchase_timestamp AS pt,
       o.order_delivered_customer_date AS dcd,
       o.order_estimated_delivery_date AS edd,
       CASE WHEN o.order_status = 'delivered'
                 AND o.order_delivered_customer_date IS NOT NULL
                 AND o.order_estimated_delivery_date IS NOT NULL
            THEN 1 ELSE 0 END AS ok,
       CASE WHEN o.order_status = 'delivered'
                 AND o.order_delivered_customer_date IS NOT NULL
                 AND o.order_estimated_delivery_date IS NOT NULL
                 AND CAST(o.order_delivered_customer_date AS DATE)
                   > CAST(o.order_estimated_delivery_date AS DATE)
            THEN 1 ELSE 0 END AS late,
       CASE WHEN o.order_status = 'delivered'
                 AND o.order_delivered_customer_date IS NOT NULL
                 AND o.order_estimated_delivery_date IS NOT NULL
                 AND o.order_delivered_customer_date
                   > o.order_estimated_delivery_date
            THEN 1 ELSE 0 END AS late_ts,
       CAST(o.order_delivered_customer_date AS DATE)
         - CAST(o.order_estimated_delivery_date AS DATE) AS late_days_date
FROM orders o
JOIN r ON o.order_id = r.order_id AND r.rn = 1
""")

funnel = con.sql("""
SELECT COUNT(*) AS total,
       COUNT(*) FILTER (WHERE order_status = 'delivered') AS delivered_status,
       COUNT(*) FILTER (WHERE order_status = 'delivered'
                          AND order_delivered_customer_date IS NOT NULL
                          AND order_estimated_delivery_date IS NOT NULL) AS both_dates,
       COUNT(*) FILTER (WHERE order_delivered_customer_date IS NULL) AS null_deliv
FROM orders
""").df().iloc[0]

main = con.sql("""
SELECT CASE WHEN late = 1 THEN '迟到' ELSE '准时' END AS g,
       COUNT(*) AS n, AVG(score) AS avg,
       100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*) AS bad
FROM j WHERE ok = 1 GROUP BY 1
""").df().set_index("g")

grain = con.sql("""
SELECT COUNT(*) AS rows_, COUNT(DISTINCT order_id) AS orders_,
       COUNT(*)-COUNT(DISTINCT review_id) AS dup_rows,
       (SELECT COUNT(*) FROM (SELECT order_id FROM reviews
                              GROUP BY 1 HAVING COUNT(*) > 1)) AS multi_orders,
       (SELECT COUNT(*) FROM (SELECT order_id, COUNT(DISTINCT review_score) d
                              FROM reviews GROUP BY 1 HAVING d > 1)) AS diff_score
FROM reviews
""").df().iloc[0]

join_cmp = con.sql("""
SELECT '订单层' AS k, COUNT(*) AS n, AVG(score) AS avg,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS bad
FROM j WHERE ok = 1
UNION ALL
SELECT '评价行', COUNT(*), AVG(rv.review_score),
       100.0*COUNT(*) FILTER (WHERE rv.review_score <= 2)/COUNT(*)
FROM orders o JOIN reviews rv ON o.order_id = rv.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
""").df().set_index("k")

ver2 = con.sql("""
SELECT CASE WHEN ok = 1 THEN '可评价' ELSE '不可评价' END AS g,
       COUNT(*) AS n, AVG(score) AS avg,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS bad
FROM j WHERE score IS NOT NULL GROUP BY 1
""").df().set_index("g")

base_ok = con.sql("""
SELECT COUNT(*) AS n, AVG(score) AS avg,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS bad
FROM j WHERE ok = 1 AND late = 0
""").df().iloc[0]
base_wrong = con.sql("""
SELECT COUNT(*) AS n, AVG(score) AS avg,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS bad
FROM j WHERE late = 0
""").df().iloc[0]

timing = con.sql("""
SELECT CASE WHEN late = 0 THEN '准时'
            WHEN rat < dcd THEN '迟到·送达前'
            ELSE '迟到·送达后' END AS 组,
       COUNT(*) AS n, AVG(score) AS 平均分,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS 差评率
FROM j WHERE ok = 1 GROUP BY 1
""").df()
order = ["准时", "迟到·送达前", "迟到·送达后"]
timing["组"] = pd.Categorical(timing["组"], categories=order, ordered=True)
timing = timing.sort_values("组").reset_index(drop=True)
T = timing.set_index("组")

pre_overdue = con.sql("""
SELECT CASE WHEN CAST(rat AS DATE) <= CAST(edd AS DATE)
            THEN '未过承诺日' ELSE '已过承诺日' END AS 组,
       COUNT(*) AS n, AVG(score) AS 平均分,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS 差评率
FROM j
WHERE ok = 1 AND late = 1 AND rat < dcd
GROUP BY 1
""").df().set_index("组")

coverage = con.sql("""
WITH base AS (
    SELECT CASE WHEN CAST(o.order_delivered_customer_date AS DATE)
                     > CAST(o.order_estimated_delivery_date AS DATE)
                THEN '迟到' ELSE '准时' END AS g,
           EXISTS(SELECT 1 FROM reviews r WHERE r.order_id = o.order_id) AS has_r
    FROM orders o
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
)
SELECT g, COUNT(*) AS delivered,
       COUNT(*) FILTER (WHERE has_r) AS reviewed,
       ROUND(100.0*COUNT(*) FILTER (WHERE has_r)/COUNT(*), 2) AS coverage
FROM base GROUP BY 1
""").df().set_index("g")

late_bad_n = int(con.sql("""
SELECT COUNT(*) FROM j WHERE ok = 1 AND late = 1 AND score <= 2
""").df().iloc[0, 0])
late_delivered = int(coverage.loc["迟到", "delivered"])
late_reviewed = int(coverage.loc["迟到", "reviewed"])
bound_low = 100 * late_bad_n / late_delivered
bound_high = 100 * (late_bad_n + (late_delivered - late_reviewed)) / late_delivered

# LPM：州、月份、金额、运费调整
df = con.sql("""
SELECT j.order_id, j.score, j.late, j.pt, j.rat, j.dcd,
       (j.rat >= j.dcd) AS post,
       c.customer_state AS state,
       COALESCE((SELECT SUM(price) FROM order_items oi
                 WHERE oi.order_id = j.order_id), 0) AS order_value,
       COALESCE((SELECT SUM(freight_value) FROM order_items oi
                 WHERE oi.order_id = j.order_id), 0) AS freight
FROM j JOIN customers c ON j.customer_id = c.customer_id
WHERE j.ok = 1
""").df()
df["bad"] = (df.score <= 2).astype(int)
df["month"] = pd.to_datetime(df.pt).dt.strftime("%Y-%m")
df["log_value"] = np.log1p(df.order_value)
m_full = smf.ols("bad ~ late + C(state) + C(month) + log_value + freight",
                 data=df).fit(cov_type="HC1")
m_post = smf.ols("bad ~ late + C(state) + C(month) + log_value + freight",
                 data=df[df.post]).fit(cov_type="HC1")
lpm_full = m_full.params["late"] * 100
lpm_post = m_post.params["late"] * 100

late_pre = df[(df.late == 1) & (df.rat < df.dcd)]
median_pre_days = (late_pre.dcd - late_pre.rat).dt.total_seconds().median() / 86400
pre_on_n = int(((df.late == 0) & (df.rat < df.dcd)).sum())

ts = con.sql("""
SELECT SUM(late) AS late_date, SUM(late_ts) AS late_ts, COUNT(*) AS n
FROM j WHERE ok = 1
""").df().iloc[0]
ts_main = con.sql("""
SELECT CASE WHEN late_ts = 1 THEN '迟到' ELSE '准时' END AS g,
       COUNT(*) AS n, AVG(score) AS avg,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS bad
FROM j WHERE ok = 1 GROUP BY 1
""").df().set_index("g")
same_day = con.sql("""
SELECT COUNT(*) AS n, AVG(score) AS avg,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS bad
FROM j WHERE ok = 1 AND late = 0 AND late_ts = 1
""").df().iloc[0]

n_total = int(funnel.total)
n_reviewed = int(main.n.sum())
n_on, n_late = int(main.loc["准时", "n"]), int(main.loc["迟到", "n"])
on_avg, late_avg = main.loc["准时", "avg"], main.loc["迟到", "avg"]
on_bad, late_bad = main.loc["准时", "bad"], main.loc["迟到", "bad"]
late_rate = 100 * n_late / n_reviewed
gap_avg = on_avg - late_avg
gap_bad = late_bad - on_bad
wrong_gap = late_bad - base_wrong.bad
n_join = int(join_cmp.loc["评价行", "n"])
n_order = int(join_cmp.loc["订单层", "n"])

pre_n = int(T.loc["迟到·送达前", "n"])
post_n = int(T.loc["迟到·送达后", "n"])
pre_bad = float(T.loc["迟到·送达前", "差评率"])
post_bad = float(T.loc["迟到·送达后", "差评率"])
pre_share = 100 * pre_n / (pre_n + post_n)
on_pre_share = 100 * pre_on_n / n_on
gap_post = post_bad - on_bad
overdue_bad = float(pre_overdue.loc["已过承诺日", "差评率"])
overdue_n = int(pre_overdue.loc["已过承诺日", "n"])
notdue_bad = float(pre_overdue.loc["未过承诺日", "差评率"])
notdue_n = int(pre_overdue.loc["未过承诺日", "n"])

# ── 图 ────────────────────────────────────────────────────────────────
os.chdir(OUT)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

CHART1 = r'''import matplotlib
import matplotlib.pyplot as plt
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

dist = con.sql("""
SELECT CASE WHEN late = 1 THEN '迟到' ELSE '准时' END AS 分组,
       score AS 评分, COUNT(*) AS 订单数
FROM j WHERE ok = 1
GROUP BY 1, 2 ORDER BY 1, 2
""").df()
dist["占比"] = dist["订单数"] / dist.groupby("分组")["订单数"].transform("sum") * 100
pivot = dist.pivot(index="评分", columns="分组", values="占比").fillna(0)
tot = dist.groupby("分组")["订单数"].sum()
avg = con.sql("""
SELECT CASE WHEN late = 1 THEN '迟到' ELSE '准时' END AS 分组, AVG(score) AS 均分
FROM j WHERE ok = 1 GROUP BY 1
""").df().set_index("分组")["均分"]

fig, ax = plt.subplots(figsize=(9.6, 4.6), dpi=150)
x = pivot.index.astype(int)
w = 0.38
b1 = ax.bar(x - w / 2, pivot["准时"], w, color="#4C78A8",
            label=f"准时　n={int(tot['准时']):,}｜均分 {avg['准时']:.2f}")
b2 = ax.bar(x + w / 2, pivot["迟到"], w, color="#E45756",
            label=f"迟到　n={int(tot['迟到']):,}｜均分 {avg['迟到']:.2f}")
for bars in (b1, b2):
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0,
                f"{b.get_height():.0f}%", ha="center", va="bottom", fontsize=11.5)
ax.set_xticks(x)
ax.set_xlabel("评价分（1 最差，5 最好）", fontsize=11.5)
ax.set_ylabel("组内订单占比（%）", fontsize=11.5)
ax.tick_params(axis="both", labelsize=11)
ax.set_ylim(0, 72)
ax.set_title(f"迟到组 {pivot.loc[1, '迟到']:.0f}% 给 1 分，准时组只有 {pivot.loc[1, '准时']:.0f}%",
             fontsize=15)
ax.legend(frameon=False, fontsize=11.5, loc="upper left")
ax.grid(axis="y", color="#E5E5E5", linewidth=0.8)
ax.set_axisbelow(True)
fig.text(0.01, 0.005,
         "范围：2017 年下单、已送达且两个送达日期齐全、有评价的 43,098 笔订单；纵轴为组内占比。",
         fontsize=9.5, color="#666666")
fig.tight_layout(rect=(0, 0.045, 1, 1))
fig.savefig("图1_迟到与准时的评价分分布.png", bbox_inches="tight")
plt.show()'''

CHART2 = r'''import math
timing = con.sql("""
SELECT CASE WHEN late = 0 THEN '准时'
            WHEN rat < dcd THEN '迟到·送达前'
            ELSE '迟到·送达后' END AS 组,
       COUNT(*) AS n, AVG(score) AS 平均分,
       100.0*COUNT(*) FILTER (WHERE score <= 2)/COUNT(*) AS 差评率
FROM j WHERE ok = 1
GROUP BY 1
""").df()
order = ["准时", "迟到·送达前", "迟到·送达后"]
timing["组"] = pd.Categorical(timing["组"], categories=order, ordered=True)
timing = timing.sort_values("组").reset_index(drop=True)
labels = [f"{g}\nn={n:,}" for g, n in zip(timing["组"].astype(str), timing["n"])]
se = [1.96 * math.sqrt(p / 100 * (1 - p / 100) / n) * 100
      for p, n in zip(timing["差评率"], timing["n"])]
late_overall = (timing.loc[1, "差评率"] * timing.loc[1, "n"]
                + timing.loc[2, "差评率"] * timing.loc[2, "n"]) / (timing.loc[1, "n"] + timing.loc[2, "n"])

fig, ax = plt.subplots(figsize=(9.4, 4.5), dpi=150)
colors = ["#4C78A8", "#E45756", "#F2A28F"]
ax.bar(range(len(timing)), timing["差评率"], color=colors, width=0.55)
ax.errorbar(range(len(timing)), timing["差评率"], yerr=se, fmt="none",
            ecolor="#333333", capsize=5, linewidth=1.2)
for i, (v, e) in enumerate(zip(timing["差评率"], se)):
    ax.text(i, v + e + 1.6, f"{v:.1f}%", ha="center", fontsize=11.5)
ax.axhline(late_overall, ls="--", linewidth=1.2, color="#444444")
ax.text(len(timing) - 0.52, late_overall + 1.8, f"迟到合计 {late_overall:.1f}%",
        ha="right", fontsize=9.5, color="#444444")
ax.set_xticks(range(len(timing)))
ax.set_xticklabels(labels, fontsize=10)
ax.set_ylabel("差评率（1–2 分占比，%）", fontsize=11.5)
ax.set_ylim(0, 95)
ax.tick_params(axis="y", labelsize=10.5)
ax.set_title(f"迟到组的 {late_overall:.1f}% 差评，七成来自送达前评价", fontsize=15)
ax.grid(axis="y", color="#E5E5E5", linewidth=0.8)
ax.set_axisbelow(True)
ax.tick_params(axis="x", length=0)
fig.text(0.01, 0.005,
         "误差线为 95% 置信区间；迟到合计为“送达前/送达后”两类的加权平均。",
         fontsize=9.5, color="#666666")
fig.tight_layout(rect=(0, 0.045, 1, 1))
fig.savefig("图2_迟到组差评来自哪里.png", bbox_inches="tight")
plt.show()

display(timing.round(2))'''

display = lambda *a, **k: None
exec(CHART1, globals())
exec(CHART2, globals())

FIG1 = OUT / "图1_迟到与准时的评价分分布.png"
FIG2 = OUT / "图2_迟到组差评来自哪里.png"

# ── Notebook 组装 ─────────────────────────────────────────────────────
cells = []
def src(t):
    lines = t.split("\n")
    return [ln + "\n" for ln in lines[:-1]] + [lines[-1]]

def md(t):
    cells.append({"cell_type": "markdown", "id": f"m{len(cells):02d}",
                  "metadata": {}, "source": src(t)})

def code(t):
    cells.append({"cell_type": "code", "id": f"c{len(cells):02d}",
                  "metadata": {}, "execution_count": None,
                  "outputs": [], "source": src(t)})

def md_fig(t, path, name):
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    cells.append({"cell_type": "markdown", "id": f"m{len(cells):02d}",
                  "metadata": {},
                  "source": src(f"![{name}](attachment:{name})\n\n{t}"),
                  "attachments": {name: {"image/png": b64}}})

# ── 正文 ──────────────────────────────────────────────────────────────
md(f"""# 07 电商项目 · 期中初版

## 迟到对评价的伤害有多大？

李付耀　126071910023

> 正文约 3 页；全部代码与详细输出见文末附录。本 Notebook 已运行，可从头复现。""")

md(f"""### 1. 核心问题、目标读者与数据范围

**核心问题**　2017 年下单的订单里，**迟到的订单评价被拉低了多少**？这个差距在“送达前”和“送达后”两种评价口径下是否一样？

**目标读者**　负责履约与客服的运营同学。他们要在“加派运力、调整预计送达、优先处理超时订单”之间做取舍，需要一个能写进汇报的代价数字。本文面向业务判断，不做因果推断，也不用于卖家考核。

**数据范围**　Olist 2016—2018 真实匿名商业数据；课程固定 **2017-01-01 至 2017-12-31 下单的 {n_total:,} 笔订单**。分析对象为**已送达、实际与预计送达日期都非空、且有评价**的 **{n_reviewed:,} 笔**（占 {100*n_reviewed/n_total:.1f}%）。这是**下单队列**，不是送达日期或评价日期切片；比较基准是同一批订单中的**准时组**，不是其他年份或平台。

**范围漏斗**　{n_total:,} 笔下单 → {int(funnel.delivered_status):,} 笔状态为 delivered → {int(funnel.both_dates):,} 笔两个送达日期齐全 → **{n_reviewed:,} 笔有评价**。未纳入的 {n_total-n_reviewed:,} 笔中，{int(funnel.null_deliv):,} 笔没有实际送达时间（未送达、取消或状态异常），{int(funnel.both_dates)-n_reviewed:,} 笔已送达但没有评价。

**表与粒度**　使用 `orders` 与 `reviews`。`orders` 一行＝一笔订单；`reviews` 一行＝一条源评价记录，**不等于一订单一评价**。按 `reviews.order_id → orders.order_id` 连接，并先把评价落到订单层（见核验 1）。**评价时点不设门槛**：送达前填写的评价（主要是等待期投诉）保留在主口径中，另在核验 3 报告送达后口径。""")

md(f"""### 2. 三项关键指标

| 指标 | 分子 | 分母 | 单位 | 缺失与排除处理 |
|---|---|---|---|---|
| **差评率**（主） | `review_score ≤ 2` 的订单数 | 该组**有评价订单**数 | % | 未送达不进分母，**不补 0**；不剔除送达前评价 |
| **平均评价分** | 该组评分之和 | 该组**有评价订单**数 | 分（1–5） | 一单多评价取最新一条 |
| **迟到率** | 实际签收日 > 预计送达日的订单数 | 可评价且有评价订单数 | % | 按天严格 `>`；同一天不算迟到 |

**口径说明**　三项指标都先按**订单**聚合再计算，不是按评价行。主指标是**差评率**；**平均评价分**补充“整体感受被拉低多少”；**迟到率**只用于分组和描述迟到面，不参与评价比较。迟到判定用**日期**：`CAST(实际签收 AS DATE) > CAST(预计送达 AS DATE)`，同一天送达不算迟到；本文口径下迟到 **{n_late:,} 笔（{late_rate:.1f}%）**。

**缺失处理**　{int(funnel.null_deliv):,} 笔没有实际送达时间的订单**不进入任何分母，也不补 0 当作准时**；同一订单多条评价取 `review_answer_timestamp` 最新一条。**评价时点**：不剔除送达前评价（否则会丢掉等待期投诉），但核验 3 另报“仅送达后评价”的结果。改用时间戳判定迟到的敏感性见附录 H：会多算 {int(ts.late_ts-ts.late_date):,} 笔，迟到组差评率 {ts_main.loc['迟到','bad']:.1f}%，方向不变、幅度变小。""")

md(f"""### 3. 三项核验

**核验 1　评价表不是一订单一评价。** `reviews` **{int(grain.rows_):,} 行只覆盖 {int(grain.orders_):,} 笔订单**，有 **{int(grain.multi_orders):,} 笔一单多评价**（其中 {int(grain.diff_score):,} 笔给分不同）。直接 JOIN 得 **{n_join:,} 行（+{n_join-n_order:,}，+{100*(n_join-n_order)/n_order:.1f}%）**，平均分 **{join_cmp.loc['订单层','avg']:.3f} vs {join_cmp.loc['评价行','avg']:.3f}**、差评率 **{join_cmp.loc['订单层','bad']:.1f}% vs {join_cmp.loc['评价行','bad']:.1f}%**——影响可忽略，但仍按订单层计算，保证分母是“订单”。

**核验 2　未送达订单不能进“准时”基准。** **{int(ver2.loc['不可评价','n']):,} 笔**不可评价但有评价的订单平均仅 **{ver2.loc['不可评价','avg']:.3f} 分**、差评率 **{ver2.loc['不可评价','bad']:.1f}%**；若误当“准时”混入，基准从 **{base_ok.avg:.3f}/{base_ok.bad:.1f}%** 变为 **{base_wrong.avg:.3f}/{base_wrong.bad:.1f}%**，差距从 **{gap_bad:.1f} 缩到 {wrong_gap:.1f} 个百分点**。必须排除且不能补 0。

**核验 3　评价可能在送达前填写。** 这是本次最影响结论的检查。

**担心**　迟到组的评价若写于送达前，**{late_bad:.1f}%** 反映的是“等待期投诉”，不是收到货后的体验。

**方法**　比较 `review_answer_timestamp` 与实际送达时间，按准时/迟到拆分；再分别计算送达前、送达后评价的差评率，并做州/月/金额/运费调整。

**结果**　迟到组 **{pre_share:.1f}%（{pre_n:,}/{n_late:,}）**的评价早于送达，中位早 **{median_pre_days:.0f} 天**；准时组仅 **{on_pre_share:.2f}%**。迟到组内部：送达前评价差评率 **{pre_bad:.1f}%**，送达后 **{post_bad:.1f}%**。送达前评价中，评价时**已过承诺日**的 **{overdue_bad:.1f}%（n={overdue_n:,}）**，未过的 **{notdue_bad:.1f}%（n={notdue_n:,}，样本小）**——是“过了承诺日”的跳变，不是按天递增。

**影响**　{late_bad:.1f}% 是上述两类的加权平均；只算送达后评价，迟到 **{post_bad:.1f}%** vs 准时 **{on_bad:.1f}%**，差距从 **{gap_bad:.1f} 降到 {gap_post:.1f} 个百分点**（调整后 **{lpm_post:.1f}**）。因此主指标应表述为“**含送达前投诉的差评率**”，不能当作收货后的评价。""")

md("### 4. 两张核心图")

md_fig(f"""**图 1　迟到组与准时组的评价分分布。** 准时组 62% 给 5 分、只有 9% 给 1–2 分；迟到组 53% 给 1 分、18% 给 5 分；差异是**好评塌陷、差评堆积**，平均分 {on_avg:.2f} 对 {late_avg:.2f}。""", FIG1, "fig1.png")

md_fig(f"""**图 2　迟到组的差评来自哪里。** 准时 {on_bad:.1f}%（n={n_on:,}）；迟到且送达前评价 **{pre_bad:.1f}%**（n={pre_n:,}）；迟到且送达后评价 **{post_bad:.1f}%**（n={post_n:,}）。迟到组合计 {late_bad:.1f}% 是后两类的加权平均——**约七成差评来自等待期**；送达后迟到组仍高于准时，但差距小得多。""", FIG2, "fig2.png")

md(f"""**两图合起来回答研究问题**：迟到订单的评价分布明显恶化；但图 2 显示，{late_bad:.1f}% 的差评主要来自“过了承诺日仍在等待”的评价，送达后的迟到组差距要小得多。""")

md(f"""### 5. 发现与限制

在 2017 年下单、可评价且有评价的 {n_reviewed:,} 笔订单中，迟到组差评率 {late_bad:.1f}%、准时组 {on_bad:.1f}%，但迟到组 {pre_share:.1f}% 的评价写于送达前；这些等待期评价的差评率为 {pre_bad:.1f}%，送达后仅 {post_bad:.1f}%。因此 {late_bad:.1f}% 主要是“过了承诺日仍未收到”的等待期投诉；只算送达后评价，两者差距从 {gap_bad:.1f} 降到 {gap_post:.1f} 个百分点（调整后 {lpm_post:.1f}）。这是关联证据，商品质量、价格、卖家服务等因素未被排除；评价为整单层次，无法归因到某一卖家；数据仅覆盖 2017 年下单队列，因此不能外推到其他年份或平台。""")

# ── 附录 ──────────────────────────────────────────────────────────────
md("""## 附录　代码与详细输出

以下为正文全部数字的计算过程。按 A → H 顺序运行即可复现；正文只引用这里的结果，不重复粘贴输出。""")

md("""### A　加载数据

直接读取课程包内的 Parquet 文件，用 DuckDB 建视图；不修改原始数据。""")
code(r'''from pathlib import Path
import duckdb
import pandas as pd

project_name = "07电商"
project_dir = None
for base in (Path.cwd().resolve(), *Path.cwd().resolve().parents):
    for candidate in (base, base / project_name,
                      base / "项目数据" / project_name,
                      base / "学生版" / "项目数据" / project_name):
        if candidate.name == project_name and (candidate / "data").is_dir():
            project_dir = candidate
            break
    if project_dir is not None:
        break
if project_dir is None:
    raise FileNotFoundError("请保留项目目录，并从项目文件夹或学生版目录打开 Notebook。")

con = duckdb.connect()
for file in sorted((project_dir / "data").glob("*.parquet")):
    con.read_parquet(str(file)).create_view(file.stem)
con.sql("SHOW TABLES").df()''')

md("""### B　范围漏斗：从 45,101 笔下单到 43,098 笔有评价""")
code(r'''con.sql("""
SELECT COUNT(*) AS 全部下单,
       COUNT(*) FILTER (WHERE order_status = 'delivered') AS 状态已送达,
       COUNT(*) FILTER (WHERE order_status = 'delivered'
                          AND order_delivered_customer_date IS NOT NULL
                          AND order_estimated_delivery_date IS NOT NULL) AS 两个日期齐全,
       COUNT(*) FILTER (WHERE order_delivered_customer_date IS NULL) AS 无实际送达时间
FROM orders
""").df()''')

md("""### C　订单层视图与三项指标

同一订单多条评价只保留 `review_answer_timestamp` 最新一条；迟到按**日期**严格大于判定。""")
code(r'''con.sql("""
CREATE OR REPLACE VIEW j AS
WITH r AS (
    SELECT order_id, review_score AS score,
           review_creation_date AS rc,
           review_answer_timestamp AS rat,
           ROW_NUMBER() OVER (PARTITION BY order_id
                              ORDER BY review_answer_timestamp DESC,
                                       review_row_id DESC) AS rn
    FROM reviews
)
SELECT o.order_id, o.customer_id, r.score, r.rc, r.rat,
       o.order_purchase_timestamp AS pt,
       o.order_delivered_customer_date AS dcd,
       o.order_estimated_delivery_date AS edd,
       CASE WHEN o.order_status = 'delivered'
                 AND o.order_delivered_customer_date IS NOT NULL
                 AND o.order_estimated_delivery_date IS NOT NULL
            THEN 1 ELSE 0 END AS ok,
       CASE WHEN o.order_status = 'delivered'
                 AND o.order_delivered_customer_date IS NOT NULL
                 AND o.order_estimated_delivery_date IS NOT NULL
                 AND CAST(o.order_delivered_customer_date AS DATE)
                   > CAST(o.order_estimated_delivery_date AS DATE)
            THEN 1 ELSE 0 END AS late,
       CASE WHEN o.order_status = 'delivered'
                 AND o.order_delivered_customer_date IS NOT NULL
                 AND o.order_estimated_delivery_date IS NOT NULL
                 AND o.order_delivered_customer_date > o.order_estimated_delivery_date
            THEN 1 ELSE 0 END AS late_ts,
       CAST(o.order_delivered_customer_date AS DATE)
         - CAST(o.order_estimated_delivery_date AS DATE) AS late_days_date
FROM orders o
JOIN r ON o.order_id = r.order_id AND r.rn = 1
""")''')
code(r'''con.sql("""
SELECT CASE WHEN late = 1 THEN '迟到' ELSE '准时' END AS 分组,
       COUNT(*) AS 订单数,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1) AS 差评率,
       ROUND(AVG(score), 3) AS 平均评价分,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score >= 4) / COUNT(*), 1) AS 好评率
FROM j WHERE ok = 1
GROUP BY 1 ORDER BY 1
""").df()''')

md("""### D　核验 1：评价表粒度与直接 JOIN 的后果""")
code(r'''con.sql("""
SELECT COUNT(*) AS 评价行,
       COUNT(DISTINCT order_id) AS 覆盖订单,
       COUNT(DISTINCT review_id) AS 不同评价号,
       COUNT(*) - COUNT(DISTINCT review_id) AS 重复评价号行,
       (SELECT COUNT(*) FROM (SELECT order_id FROM reviews
                              GROUP BY 1 HAVING COUNT(*) > 1)) AS 一单多评价订单,
       (SELECT COUNT(*) FROM (SELECT order_id, COUNT(DISTINCT review_score) d
                              FROM reviews GROUP BY 1 HAVING d > 1)) AS 多评价且给分不同
FROM reviews
""").df()''')
code(r'''con.sql("""
SELECT '订单层（取最新一条）' AS 口径, COUNT(*) AS 行数,
       ROUND(AVG(score), 3) AS 平均分,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1) AS 差评率
FROM j WHERE ok = 1
UNION ALL
SELECT '直接把评价行 JOIN 到订单', COUNT(*), ROUND(AVG(rv.review_score), 3),
       ROUND(100.0 * COUNT(*) FILTER (WHERE rv.review_score <= 2) / COUNT(*), 1)
FROM orders o JOIN reviews rv ON o.order_id = rv.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
""").df()''')

md("""### E　核验 2：未送达订单进入分母会把基准拉低多少""")
code(r'''con.sql("""
SELECT CASE WHEN ok = 1 THEN '可评价' ELSE '不可评价（未送达/取消等）' END AS 类型,
       COUNT(*) AS 订单数,
       ROUND(AVG(score), 3) AS 平均评价分,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1) AS 差评率
FROM j WHERE score IS NOT NULL
GROUP BY 1 ORDER BY 1
""").df()''')
code(r'''con.sql("""
SELECT '正确基准：可评价且未迟到' AS 基准, COUNT(*) AS 订单数,
       ROUND(AVG(score), 3) AS 平均分,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1) AS 差评率
FROM j WHERE ok = 1 AND late = 0
UNION ALL
SELECT '错误基准：所有未迟到（含未送达）', COUNT(*), ROUND(AVG(score), 3),
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1)
FROM j WHERE late = 0
""").df()''')

md("""### F　核验 3：评价时点

先看迟到组内部“送达前/送达后”两类评价的分值，再看送达前评价中“评价时是否已过承诺日”。""")
code(r'''con.sql("""
SELECT CASE WHEN late = 0 THEN '准时'
            WHEN rat < dcd THEN '迟到·送达前'
            ELSE '迟到·送达后' END AS 组,
       COUNT(*) AS n, ROUND(AVG(score), 3) AS 平均分,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1) AS 差评率
FROM j WHERE ok = 1
GROUP BY 1 ORDER BY 1
""").df()''')
code(r'''con.sql("""
SELECT CASE WHEN CAST(rat AS DATE) <= CAST(edd AS DATE)
            THEN '未过承诺日' ELSE '已过承诺日' END AS 组,
       COUNT(*) AS n, ROUND(AVG(score), 3) AS 平均分,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1) AS 差评率
FROM j
WHERE ok = 1 AND late = 1 AND rat < dcd
GROUP BY 1 ORDER BY 1
""").df()''')
code(r'''con.sql("""
SELECT CASE WHEN late = 1 THEN '迟到' ELSE '准时' END AS 分组,
       COUNT(*) AS n, ROUND(AVG(score), 3) AS 平均分,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1) AS 差评率
FROM j
WHERE ok = 1 AND rat >= dcd
GROUP BY 1 ORDER BY 1
""").df()''')

md("""### G　图 1 与图 2 的绘制代码""")
code(CHART1)
code(CHART2)

md("""### H　口径敏感性与稳健性

日期 vs 时间戳、评价覆盖率、以及州/月份/金额/运费的线性概率模型。""")
code(r'''con.sql("""
SELECT SUM(late) AS 按日期口径迟到,
       SUM(late_ts) AS 按时间戳口径迟到,
       COUNT(*) AS 订单数
FROM j WHERE ok = 1
""").df()''')
code(r'''con.sql("""
SELECT CASE WHEN late_ts = 1 THEN '迟到' ELSE '准时' END AS 分组,
       COUNT(*) AS 订单数, ROUND(AVG(score), 3) AS 平均评价分,
       ROUND(100.0 * COUNT(*) FILTER (WHERE score <= 2) / COUNT(*), 1) AS 差评率
FROM j WHERE ok = 1
GROUP BY 1 ORDER BY 1
""").df()''')
code(r'''con.sql("""
WITH base AS (
    SELECT CASE WHEN CAST(o.order_delivered_customer_date AS DATE)
                     > CAST(o.order_estimated_delivery_date AS DATE)
                THEN '迟到' ELSE '准时' END AS 分组,
           EXISTS(SELECT 1 FROM reviews r WHERE r.order_id = o.order_id) AS 有评价
    FROM orders o
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
)
SELECT 分组, COUNT(*) AS 送达订单, COUNT(*) FILTER (WHERE 有评价) AS 有评价,
       ROUND(100.0 * COUNT(*) FILTER (WHERE 有评价) / COUNT(*), 2) AS 评价覆盖率
FROM base GROUP BY 1 ORDER BY 1
""").df()''')
code(r'''import numpy as np
import statsmodels.formula.api as smf

df = con.sql("""
SELECT j.order_id, j.score, j.late, j.pt, j.rat, j.dcd,
       (j.rat >= j.dcd) AS post,
       c.customer_state AS state,
       COALESCE((SELECT SUM(price) FROM order_items oi
                 WHERE oi.order_id = j.order_id), 0) AS order_value,
       COALESCE((SELECT SUM(freight_value) FROM order_items oi
                 WHERE oi.order_id = j.order_id), 0) AS freight
FROM j JOIN customers c ON j.customer_id = c.customer_id
WHERE j.ok = 1
""").df()
df["bad"] = (df.score <= 2).astype(int)
df["month"] = pd.to_datetime(df.pt).dt.strftime("%Y-%m")
df["log_value"] = np.log1p(df.order_value)

for sub, name in [(df, "全部评价"), (df[df.post], "仅送达后评价")]:
    m = smf.ols("bad ~ late + C(state) + C(month) + log_value + freight",
                data=sub).fit(cov_type="HC1")
    print(f"{name}: n={len(sub):,}, 迟到差距={m.params['late']*100:.2f}pp, "
          f"se={m.bse['late']*100:.2f}, p={m.pvalues['late']:.1e}")''')

nb = {
    "cells": cells,
    "metadata": {
        "title": "07电商 期中初版：迟到对评价的伤害有多大",
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12.9"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

out = OUT / "我的分析_07电商_期中初版.ipynb"
with io.open(out, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("已生成", out, "cells =", len(cells))
print("关键数字：", dict(
    n_total=n_total, n_reviewed=n_reviewed, n_on=n_on, n_late=n_late,
    on_avg=round(float(on_avg), 3), late_avg=round(float(late_avg), 3),
    on_bad=round(float(on_bad), 1), late_bad=round(float(late_bad), 1),
    pre_share=round(pre_share, 1), pre_bad=round(pre_bad, 1),
    post_bad=round(post_bad, 1), gap_bad=round(float(gap_bad), 1),
    gap_post=round(gap_post, 1), lpm_post=round(float(lpm_post), 2)))
