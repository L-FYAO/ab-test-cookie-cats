# Cookie Cats 门槛位置 A/B 实验分析

> 用 MySQL + Python + Power BI 完成一次完整的 A/B 实验：从建库、数据质量检查、显著性检验到分桶归因与上线建议。

**关键词**：A/B 实验 · 留存分析 · 假设检验 · 置信区间 · 分桶归因 · MySQL · Python · Power BI

数据：Kaggle *Cookie Cats A/B Test*，90,189 名用户；指标为 D1（次日）与 D7（第 7 日）留存。

![两组留存率](figures/fig1_retention.png)

## 项目亮点

- **先做 SRM，再谈显著**：发现两组 49.56% / 50.44% 的轻微失衡（p=0.0086），在结论中标注风险，而不是直接下“显著/不显著”的判断。
- **不只看整体**：按首 14 天局数分桶，定位差异集中在 51–100 局的中度参与用户（D7 +4.78pp），0 局与 100+ 局几乎无差异。
- **结论可执行**：D7 留存 gate_30 显著更高，建议保留 30 关门槛，并在上线前排查分组与日志链路。

## 30 秒速览

| 指标 | gate_30 | gate_40 | 绝对差 | 相对提升 | 95% CI（pp） | p | Bonferroni p |
|---|---|---|---|---|---|---|---|
| D1 次日留存 | **44.82%** | 44.23% | +0.59pp | +1.34% | [−0.06, +1.24] | 0.0744 | 0.1488（不显著） |
| D7 7 日留存 | **19.02%** | 18.20% | **+0.82pp** | **+4.51%** | **[+0.31, +1.33]** | 0.0016 | **0.0031（显著）** |

- **D7 留存显著更高的是 gate_30**：+0.82pp（相对 +4.51%），即使按 Bonferroni 校正后的 α′=0.025 也显著。
- **D1 差异不显著**：+0.59pp，校正后 p=0.1488，置信区间跨 0。
- **差异集中在 11–100 局的中度参与用户**：51–100 局 D7 差 +4.78pp，11–50 局 +1.21pp；0 局、1–10 局、100+ 局几乎无差异。
- **存在轻微 SRM**：两组 44,700 / 45,489 人（49.56% / 50.44%），卡方 6.902，p=0.0086，上线前需排查分组与日志链路。
- **建议保留 30 关门槛（gate_30）**，不建议把门槛后移到 40 关。

完整一页结论：[report/CookieCats_ABTest_一页结论.pdf](report/CookieCats_ABTest_一页结论.pdf)

## 一页结论预览

![一页结论预览](figures/report_preview.png)

## 我的工作

- 独立完成 MySQL 建库与导入、数据质量检查、A/B 检验、分桶归因、Python 图表、Power BI 三页看板与一页结论。
- 先定义口径再计算：留存 0/1、异常值处理、未送达 / 多评价规则写入 SQL 与报告，保证结论可复核。
- 报告与图表不手抄数字：`scripts/build_report.py` 从 `data/cookie_cats.csv` 重算全部指标，notebook 重新生成图表。

## 关键图

![分桶留存](figures/fig3_bucket_retention.png)

![局数分布](figures/fig2_gamerounds_dist.png)

## 分析方法

- **检验**：两比例 z 检验（等价于 2×2 卡方），双侧 α=0.05；两个指标做 Bonferroni 校正，单指标阈值 α′=0.025。
- **置信区间**：两组留存率用 Wilson 区间，组间差值用 Newcombe 法。
- **异常值**：`sum_gamerounds` 有一个 49,854 局的极端用户（P99=494）。留存是 0/1 变量，该用户不改变留存率，主分析保留全部样本；剔除后 D1 44.52%、D7 18.61% 不变。
- **分桶**：按实验首 14 天累计局数分为 0、1–10、11–50、51–100、100+ 五桶。分桶为探索性分析，p 值未做多重校正，只用于定位差异来源。

## 仓库结构

```
ab-test-cookie-cats/
├── data/cookie_cats.csv          # 原始数据（90,189 行）
├── sql/
│   ├── schema.sql                # 建库建表（MySQL 8.0）
│   ├── load.sql                  # LOAD DATA LOCAL INFILE 导入
│   ├── data_quality.sql          # 重复 / 空值 / 取值域 / SRM 检查
│   ├── analysis.sql              # 分组留存、差值、CI、分桶
│   └── query_results/            # SQL 实际运行输出
├── notebook/
│   └── ab_test_analysis.ipynb    # Python 分析：z 检验、CI、Bonferroni、图表
├── figures/                      # 报告与 README 用图
├── report/
│   ├── CookieCats_ABTest_一页结论.docx
│   └── CookieCats_ABTest_一页结论.pdf
├── scripts/
│   ├── build_notebook.py         # 重建 notebook
│   ├── build_report.py           # 生成一页报告（数字从 CSV 重算）
│   └── docx_to_pdf.ps1           # Word COM 导出 PDF 并核对页数
└── dashboard/                    # Power BI Project 源文件
```

## 复现步骤

环境：MySQL 8.0、Python 3.12（依赖见 `requirements.txt`）。

**1. 建库并导入**

```bash
# 在项目根目录执行；load.sql 中的相对路径以当前目录为准
mysql -u root -p < sql/schema.sql
mysql -u root -p --local-infile=1 < sql/load.sql

# 导入校验：应为 90189 / 44700 / 45489
mysql -u root -p -t < sql/data_quality.sql
mysql -u root -p -t < sql/analysis.sql
```

> `LOAD DATA LOCAL INFILE` 需要在服务端开启 `SET GLOBAL local_infile = 1;`，客户端连接时加 `--local-infile=1`。

**2. 运行 Python 分析**

```bash
pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --inplace notebook/ab_test_analysis.ipynb
```

notebook 会重新计算全部指标、输出检验结果并覆盖 `figures/` 下的图。

**3. 重新生成一页报告**

```bash
python scripts/build_report.py
powershell -ExecutionPolicy Bypass -File scripts/docx_to_pdf.ps1 ^
  -Docx report/CookieCats_ABTest_一页结论.docx ^
  -Pdf  report/CookieCats_ABTest_一页结论.pdf
```

`build_report.py` 不手抄任何数字，全部从 `data/cookie_cats.csv` 重算；PDF 导出脚本同时用 Word 统计页数，用于确认报告保持一页。

## Power BI 看板

`dashboard/CookieCats_ABTest.pbip` 是 Power BI Project，三页均已生成：

- **P1 实验总览**：样本量、D1/D7、提升 pp、p 值、SRM 警示。
- **P2 分桶分析**：各桶留存对比 + 局数分布。
- **P3 结论页**：建议保留 gate_30，注明 SRM 风险。

打开方式：Power BI Desktop → 打开 `dashboard/CookieCats_ABTest.pbip`；如提示数据源权限，允许访问项目内 `data/cookie_cats.csv` 后点“刷新”。

> 工程说明：`.pbip` 使用 PBIR 定义（`report/3.2.0` + `visualContainer/2.7.0`），已在本机 Power BI Desktop 逐页打开验证。

## 局限

- 14 天观察窗口，不能外推到长期留存或收入。
- 留存是 0/1 变量，不区分回访频次与时长。
- 存在 0.9pp 的 SRM，说明分组或日志链路可能有细微问题，结论稳健性下降。
- 分桶为探索性分析，未做多重校正，不做因果解读。

## 数据来源

Kaggle：Cookie Cats A/B Test（Tactile Games 公开数据，90,189 名玩家）。
