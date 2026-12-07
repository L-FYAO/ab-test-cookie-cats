# -*- coding: utf-8 -*-
"""生成 Power BI Project（.pbip）：TMDL 语义模型 + PBIR 三页报告。

用法：
    python scripts/build_pbip.py test   # 只生成第 1 页的少量视觉对象，用于验证格式
    python scripts/build_pbip.py full   # 生成完整的 3 页看板
"""
import hashlib
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DASH = ROOT / "dashboard"
NAME = "CookieCats_ABTest"
REPORT = DASH / f"{NAME}.Report"
MODEL = DASH / f"{NAME}.SemanticModel"
STAGE = sys.argv[1] if len(sys.argv) > 1 else "test"

SCHEMA_PBIP = "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json"
SCHEMA_PBIR = "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json"
SCHEMA_PBISM = "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json"
SCHEMA_VERSION = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json"
SCHEMA_REPORT = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.2.0/schema.json"
SCHEMA_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.7.0/schema.json"


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def oid(label: str) -> str:
    return hashlib.md5(label.encode("utf-8")).hexdigest()[:16]


def guid() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------- semantic model
DATA_PATH = (ROOT / "data" / "cookie_cats.csv").as_posix()

COLUMNS = [
    ("userid", "int64", "0", "userid"),
    ("version", "string", None, "version"),
    ("sum_gamerounds", "int64", "0", "sum_gamerounds"),
    ("retention_1", "boolean", None, "retention_1"),
    ("retention_7", "boolean", None, "retention_7"),
]

MEASURES = [
    ("用户数", "COUNTROWS(cookie_cats)", "#,0"),
    ("gate_30 用户数", 'CALCULATE([用户数], cookie_cats[version] = "gate_30")', "#,0"),
    ("gate_40 用户数", 'CALCULATE([用户数], cookie_cats[version] = "gate_40")', "#,0"),
    ("D1 留存人数", "CALCULATE([用户数], cookie_cats[retention_1] = TRUE())", "#,0"),
    ("D7 留存人数", "CALCULATE([用户数], cookie_cats[retention_7] = TRUE())", "#,0"),
    ("D1 留存率", "DIVIDE([D1 留存人数], [用户数])", "0.00%"),
    ("D7 留存率", "DIVIDE([D7 留存人数], [用户数])", "0.00%"),
    ("D1 gate_30", 'CALCULATE([D1 留存率], cookie_cats[version] = "gate_30")', "0.00%"),
    ("D1 gate_40", 'CALCULATE([D1 留存率], cookie_cats[version] = "gate_40")', "0.00%"),
    ("D7 gate_30", 'CALCULATE([D7 留存率], cookie_cats[version] = "gate_30")', "0.00%"),
    ("D7 gate_40", 'CALCULATE([D7 留存率], cookie_cats[version] = "gate_40")', "0.00%"),
    ("D1 差(pp)", "([D1 gate_30] - [D1 gate_40]) * 100", "+0.00;-0.00;0.00"),
    ("D7 差(pp)", "([D7 gate_30] - [D7 gate_40]) * 100", "+0.00;-0.00;0.00"),
]

CALC_COLUMNS = [
    (
        "局数分桶",
        "SWITCH(TRUE(), cookie_cats[sum_gamerounds] = 0, \"0\", "
        "cookie_cats[sum_gamerounds] <= 10, \"1-10\", "
        "cookie_cats[sum_gamerounds] <= 50, \"11-50\", "
        "cookie_cats[sum_gamerounds] <= 100, \"51-100\", \"100+\")",
        "string",
        "局数分桶排序",
    ),
    (
        "局数分桶排序",
        "SWITCH(TRUE(), cookie_cats[sum_gamerounds] = 0, 1, "
        "cookie_cats[sum_gamerounds] <= 10, 2, "
        "cookie_cats[sum_gamerounds] <= 50, 3, "
        "cookie_cats[sum_gamerounds] <= 100, 4, 5)",
        "int64",
        None,
    ),
    (
        "局数区间",
        "MIN(FLOOR(cookie_cats[sum_gamerounds], 25), 500)",
        "int64",
        None,
    ),
]


def tmdl_database() -> str:
    return (
        "database ab_test\n"
        "\tcompatibilityLevel: 1604\n"
        "\tcompatibilityMode: powerBI\n"
        "\tlanguage: 1033\n"
    )


def tmdl_model() -> str:
    return (
        "model Model\n"
        "\tculture: zh-CN\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tdiscourageImplicitMeasures\n"
        "\tsourceQueryCulture: zh-CN\n"
        "\n"
        '\tannotation PBI_QueryOrder = ["cookie_cats"]\n'
        "\n"
        "ref table cookie_cats\n"
    )


def tmdl_table() -> str:
    lines = ["table cookie_cats", f"\tlineageTag: {guid()}", ""]
    for name, dtype, fmt, src in COLUMNS:
        lines.append(f"\tcolumn {name}")
        lines.append(f"\t\tdataType: {dtype}")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tlineageTag: {guid()}")
        lines.append("\t\tsummarizeBy: none")
        lines.append(f"\t\tsourceColumn: {src}")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = Automatic")
        lines.append("")
    for name, dax, dtype, sort_by in CALC_COLUMNS:
        lines.append(f"\tcolumn '{name}' = {dax}")
        lines.append(f"\t\tdataType: {dtype}")
        lines.append(f"\t\tlineageTag: {guid()}")
        if sort_by:
            lines.append(f"\t\tsortByColumn: {sort_by}")
        lines.append("\t\tsummarizeBy: none")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = Automatic")
        lines.append("")

    for name, dax, fmt in MEASURES:
        lines.append(f"\tmeasure '{name}' = {dax}")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tlineageTag: {guid()}")
        lines.append("")

    lines.append("\tpartition cookie_cats = m")
    lines.append("\t\tmode: import")
    lines.append("\t\tsource =")
    lines.append("\t\t\t\tlet")
    lines.append(
        '\t\t\t\t\tSource = Csv.Document(File.Contents("'
        + DATA_PATH
        + '"), [Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),'
    )
    lines.append(
        "\t\t\t\t\tPromoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),"
    )
    lines.append(
        "\t\t\t\t\tTyped = Table.TransformColumnTypes(Promoted, "
        '{{"userid", Int64.Type}, {"version", type text}, '
        '{"sum_gamerounds", Int64.Type}, {"retention_1", type logical}, '
        '{"retention_7", type logical}})'
    )
    lines.append("\t\t\t\tin")
    lines.append("\t\t\t\t\tTyped")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- report helpers
def field_col(prop):
    return {
        "Column": {
            "Expression": {"SourceRef": {"Entity": "cookie_cats"}},
            "Property": prop,
        }
    }


def field_measure(name):
    return {
        "Measure": {
            "Expression": {"SourceRef": {"Entity": "cookie_cats"}},
            "Property": name,
        }
    }


def proj_col(prop, active=False):
    proj = {
        "field": field_col(prop),
        "queryRef": f"cookie_cats.{prop}",
        "nativeQueryRef": prop,
    }
    if active:
        proj["active"] = True
    return proj


def proj_measure(name):
    return {
        "field": field_measure(name),
        "queryRef": f"cookie_cats.{name}",
        "nativeQueryRef": name,
    }


def run(text, size=10, bold=False, color="#374151"):
    return {
        "value": text,
        "textStyle": {
            "fontSize": f"{size}pt",
            "fontWeight": "bold" if bold else "normal",
            "color": color,
        },
    }


def textbox(label, x, y, w, h, paragraphs):
    """paragraphs: list of dict(runs=[...], align=..., space=?)"""
    paras = []
    for p in paragraphs:
        para = {"textRuns": p["runs"]}
        align = p.get("align")
        if align:
            para["horizontalTextAlignment"] = align
        paras.append(para)
    return {
        "name": oid(label),
        "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0},
        "visual": {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": paras}}]},
            "drillFilterOtherVisuals": True,
        },
    }


def card(label, x, y, w, h, measure):
    return {
        "name": oid(label),
        "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0},
        "visual": {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [proj_measure(measure)]}}},
            "drillFilterOtherVisuals": True,
        },
    }


def bar_chart(label, x, y, w, h, category, measures, series=None, chart="barChart"):
    state = {"Category": {"projections": [proj_col(category, active=True)]},
             "Y": {"projections": [proj_measure(m) for m in measures]}}
    if series:
        state["Series"] = {"projections": [proj_col(series, active=True)]}
    return {
        "name": oid(label),
        "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0},
        "visual": {
            "visualType": chart,
            "query": {"queryState": state},
            "drillFilterOtherVisuals": True,
        },
    }


def table_visual(label, x, y, w, h, columns, measures):
    projections = [proj_col(c) for c in columns] + [proj_measure(m) for m in measures]
    return {
        "name": oid(label),
        "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0},
        "visual": {
            "visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": projections}}},
            "drillFilterOtherVisuals": True,
        },
    }


def page(name, display, visuals):
    return {
        "name": name,
        "displayName": display,
        "displayOption": "FitToPage",
        "height": 720,
        "width": 1280,
        "_visuals": visuals,
    }


# ---------------------------------------------------------------- page content
def page1(test=False):
    v = [
        textbox("p1-title", 24, 16, 900, 44, [
            {"runs": [run("Cookie Cats 门槛位置 A/B 实验 · 总览", 22, True, "#111827")]}
        ]),
        textbox("p1-sub", 24, 60, 1232, 24, [
            {"runs": [run(
                "gate_30（30 关，对照） vs gate_40（40 关，实验）｜样本 90,189 人｜"
                "α = 0.05，两指标 Bonferroni α' = 0.025", 10.5, False, "#6B7280")]}
        ]),
        card("p1-k1", 24, 96, 296, 116, "用户数"),
        card("p1-k2", 336, 96, 296, 116, "gate_30 用户数"),
        card("p1-k3", 648, 96, 296, 116, "gate_40 用户数"),
        textbox("p1-srm", 960, 96, 296, 116, [
            {"runs": [run("SRM 检验", 10, True, "#92400E")]},
            {"runs": [run("p = 0.0086", 18, True, "#B45309")]},
            {"runs": [run("轻微失衡，需排查分群链路", 9, False, "#92400E")]},
        ]),
    ]
    if test:
        v += [
            card("p1-k4", 24, 196, 296, 92, "D7 gate_30"),
            textbox("p1-note", 336, 196, 920, 92, [
                {"runs": [run("测试版：验证 TMDL / PBIR 格式是否可打开", 14, False, "#374151")]}
            ]),
            bar_chart("p1-chart", 24, 300, 600, 330, "version",
                      ["D1 留存率", "D7 留存率"]),
            textbox("p1-concl", 648, 300, 608, 330, [
                {"runs": [run("检验结论", 14, True, "#111827")]},
                {"runs": [run("D1 +0.59pp，p = 0.074 → 不显著", 11, False, "#374151")]},
                {"runs": [run("D7 +0.82pp，p = 0.0016 → 显著", 11, True, "#047857")]},
            ]),
            textbox("p1-foot", 24, 690, 1232, 20, [
                {"runs": [run("数据：Cookie Cats 90,189 名用户｜MySQL 8.0 + Python", 9, False, "#9CA3AF")]}
            ]),
        ]
        return page(oid("page-p1"), "P1 实验总览", v)

    v += [
        card("p1-d1-30", 24, 222, 296, 116, "D1 gate_30"),
        card("p1-d1-40", 336, 222, 296, 116, "D1 gate_40"),
        card("p1-d7-30", 648, 222, 296, 116, "D7 gate_30"),
        card("p1-d7-40", 960, 222, 296, 116, "D7 gate_40"),
        textbox("p1-chart-title", 24, 352, 600, 24, [
            {"runs": [run("两组留存率对比", 12, True, "#111827")]}
        ]),
        bar_chart("p1-chart", 24, 378, 600, 278, "version",
                  ["D1 留存率", "D7 留存率"], chart="clusteredBarChart"),
        textbox("p1-concl-title", 648, 352, 608, 24, [
            {"runs": [run("检验结论（两比例 z 检验 + Bonferroni）", 12, True, "#111827")]}
        ]),
        textbox("p1-concl", 648, 378, 608, 278, [
            {"runs": [run("D1 次日留存 ", 10.5, False, "#374151"),
                      run("+0.59pp", 11, True, "#111827"),
                      run("，p = 0.074 → ", 10.5, False, "#374151"),
                      run("不显著", 10.5, True, "#6B7280")]},
            {"runs": [run("D7 7日留存 ", 10.5, False, "#374151"),
                      run("+0.82pp（相对 +4.5%）", 11, True, "#111827"),
                      run("，p = 0.0016 → ", 10.5, False, "#374151"),
                      run("显著", 10.5, True, "#047857")]},
            {"runs": [run("D7 差值 95% CI：[+0.31, +1.33]pp，不含 0", 10.5, False, "#374151")]},
            {"runs": [run("Bonferroni 校正后 D7 仍显著（α' = 0.025）", 10.5, False, "#374151")]},
            {"runs": [run("SRM：44,700 vs 45,489，p = 0.0086 → 分配轻度失衡，"
                          "上线前先排查；结论按“方向 + 风险”解读", 10.5, False, "#B45309")]},
        ]),
        textbox("p1-foot", 24, 690, 1232, 20, [
            {"runs": [run("数据：Cookie Cats / 90,189 名用户｜SQL: MySQL 8.0｜统计口径见 README", 9, False, "#9CA3AF")]}
        ]),
    ]
    return page(oid("page-p1"), "P1 实验总览", v)


def page2():
    v = [
        textbox("p2-title", 24, 16, 900, 44, [
            {"runs": [run("分桶分析 · 提升来自哪类用户", 22, True, "#111827")]}
        ]),
        textbox("p2-sub", 24, 60, 1232, 24, [
            {"runs": [run("按实验首 14 天累计游戏局数分桶：0 / 1–10 / 11–50 / 51–100 / 100+；"
                          "分桶检验为探索性分析，未做多重校正", 10.5, False, "#6B7280")]}
        ]),
        textbox("p2-t1", 24, 92, 620, 24, [
            {"runs": [run("各桶 D7 留存率", 12, True, "#111827")]}
        ]),
        bar_chart("p2-chart-bucket", 24, 118, 620, 322, "局数分桶",
                  ["D7 留存率"], series="version", chart="clusteredColumnChart"),
        textbox("p2-t2", 660, 92, 596, 24, [
            {"runs": [run("游戏局数分布（0–500+，按 25 局分箱）", 12, True, "#111827")]}
        ]),
        bar_chart("p2-chart-dist", 660, 118, 596, 196, "局数区间",
                  ["用户数"], chart="columnChart"),
        textbox("p2-t3", 660, 322, 596, 24, [
            {"runs": [run("分桶明细", 12, True, "#111827")]}
        ]),
        table_visual("p2-table", 660, 348, 596, 232,
                     ["局数分桶"],
                     ["gate_30 用户数", "gate_40 用户数", "D1 差(pp)", "D7 差(pp)"]),
        textbox("p2-insight", 24, 452, 620, 150, [
            {"runs": [run("发现", 13, True, "#111827")]},
            {"runs": [run("• D7 提升集中在 11–100 局：51–100 桶 +4.78pp（z ≈ 5.1），"
                          "11–50 桶 +1.21pp", 10.5, False, "#374151")]},
            {"runs": [run("• 0 局与 1–10 局桶两组几乎无差异，100+ 桶也接近 0", 10.5, False, "#374151")]},
            {"runs": [run("• D1 的差异较小（+0.59pp），同样主要来自 51–100 桶（+1.60pp）",
                          10.5, False, "#374151")]},
            {"runs": [run("结论：门槛位置主要影响“中度参与”用户的 7 日回访，"
                          "而非完全不玩或重度用户。", 10.5, True, "#047857")]},
        ]),
        textbox("p2-foot", 24, 690, 1232, 20, [
            {"runs": [run("分桶口径：sum_gamerounds 为实验首 14 天累计局数；"
                          "p 值来自两比例 z 检验", 9, False, "#9CA3AF")]}
        ]),
    ]
    return page(oid("page-p2"), "P2 分桶分析", v)


def page3():
    v = [
        textbox("p3-title", 24, 16, 900, 44, [
            {"runs": [run("结论与建议", 22, True, "#111827")]}
        ]),
        textbox("p3-banner", 24, 76, 1232, 56, [
            {"runs": [run("建议：保留 gate_30（30 关门槛），但先排查 SRM 再全量上线",
                          19, True, "#047857")]}
        ]),
        textbox("p3-c1", 24, 152, 392, 210, [
            {"runs": [run("结论", 14, True, "#111827")]},
            {"runs": [run("D1 次日留存两组差异不显著（+0.59pp，p = 0.074）。",
                          10.5, False, "#374151")]},
            {"runs": [run("D7 7日留存 gate_30 显著更高：19.02% vs 18.20%，"
                          "+0.82pp（相对 +4.5%），p = 0.0016。", 10.5, False, "#374151")]},
            {"runs": [run("方向与业务假设一致：更早的门槛（30 关）留住更多 7 日用户。",
                          10.5, False, "#374151")]},
        ]),
        textbox("p3-c2", 436, 152, 392, 210, [
            {"runs": [run("证据", 14, True, "#111827")]},
            {"runs": [run("两比例 z 检验，Bonferroni 校正（α' = 0.025）后 D7 仍显著。",
                          10.5, False, "#374151")]},
            {"runs": [run("D7 差值 95% CI [+0.31, +1.33]pp，不含 0。",
                          10.5, False, "#374151")]},
            {"runs": [run("分桶：提升集中在 11–100 局用户，51–100 桶 D7 +4.78pp；"
                          "0 局与 100+ 桶几乎无差。", 10.5, False, "#374151")]},
        ]),
        textbox("p3-c3", 848, 152, 408, 210, [
            {"runs": [run("行动", 14, True, "#111827")]},
            {"runs": [run("1. 保留 30 关门槛，不做 40 关改动。", 10.5, False, "#374151")]},
            {"runs": [run("2. 上线前核查分流日志：44,700 vs 45,489（p = 0.0086）"
                          "的 SRM 来源。", 10.5, False, "#374151")]},
            {"runs": [run("3. 复跑一轮实验，延长观察窗口并加入付费/时长指标。",
                          10.5, False, "#374151")]},
        ]),
        textbox("p3-limit", 24, 386, 1232, 230, [
            {"runs": [run("局限", 14, True, "#111827")]},
            {"runs": [run("• 单个游戏、14 天窗口：不能外推到长期留存或收入。", 10.5, False, "#374151")]},
            {"runs": [run("• 留存为 0/1 变量，无法区分回访频次与游戏时长。", 10.5, False, "#374151")]},
            {"runs": [run("• 存在轻微 SRM（p = 0.0086），分配或日志链路可能有细节问题，"
                          "结论稳健性下降。", 10.5, False, "#B45309")]},
            {"runs": [run("• 分桶为探索性分析，未做多重比较校正；应作为定位线索，"
                          "不作为独立结论。", 10.5, False, "#374151")]},
            {"runs": [run("复现：MySQL 建库导入 → SQL 分组/分桶/SRM → Notebook z 检验与 CI → "
                          "Power BI 看板；步骤见 README。", 10, False, "#6B7280")]},
        ]),
        textbox("p3-foot", 24, 690, 1232, 20, [
            {"runs": [run("Cookie Cats A/B Test · 个人分析项目｜数据仅用于学习", 9, False, "#9CA3AF")]}
        ]),
    ]
    return page(oid("page-p3"), "P3 结论", v)


# ---------------------------------------------------------------- build
def build():
    DASH.mkdir(parents=True, exist_ok=True)

    # 清理旧的报告页面（保留 StaticResources 等）
    pages_dir = REPORT / "definition" / "pages"
    if pages_dir.exists():
        import shutil
        shutil.rmtree(pages_dir)

    write_json(DASH / f"{NAME}.pbip", {
        "$schema": SCHEMA_PBIP,
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True},
    })

    write_json(REPORT / "definition.pbir", {
        "$schema": SCHEMA_PBIR,
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}},
    })
    write_json(REPORT / "definition" / "version.json", {
        "$schema": SCHEMA_VERSION, "version": "2.0.0",
    })
    write_json(REPORT / "definition" / "report.json", {
        "$schema": SCHEMA_REPORT,
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": {
                    "visual": "2.7.0",
                    "page": "2.1.0",
                    "report": "3.2.0",
                },
                "type": "SharedResources",
            }
        },
        "objects": {
            "section": [{"properties": {"verticalAlignment": {"expr": {"Literal": {"Value": "'Top'"}}}}}],
        },
        "resourcePackages": [
            {
                "name": "SharedResources",
                "type": "SharedResources",
                "items": [
                    {
                        "name": "CY24SU10",
                        "path": "BaseThemes/CY24SU10.json",
                        "type": "BaseTheme",
                    }
                ],
            }
        ],
        "settings": {
            "allowChangeFilterTypes": True,
            "useStylableVisualContainerHeader": True,
            "exportDataMode": "AllowSummarized",
            "defaultDrillFilterOtherVisuals": True,
            "useEnhancedTooltips": True,
            "useDefaultAggregateDisplayName": True,
        },
    })

    pages = [page1(test=(STAGE == "test"))]
    if STAGE != "test":
        pages += [page2(), page3()]

    order = [p["name"] for p in pages]
    write_json(REPORT / "definition" / "pages" / "pages.json", {
        "$schema": SCHEMA_PAGES,
        "pageOrder": order,
        "activePageName": order[0],
    })
    for p in pages:
        pid = p["name"]
        write_json(REPORT / "definition" / "pages" / pid / "page.json", {
            "$schema": SCHEMA_PAGE,
            "name": pid,
            "displayName": p["displayName"],
            "displayOption": "FitToPage",
            "height": p["height"],
            "width": p["width"],
        })
        for vis in p["_visuals"]:
            write_json(
                REPORT / "definition" / "pages" / pid / "visuals" / vis["name"] / "visual.json",
                {"$schema": SCHEMA_VISUAL, **vis},
            )

    write_json(MODEL / "definition.pbism", {
        "$schema": SCHEMA_PBISM, "version": "4.0", "settings": {"qnaEnabled": False},
    })
    (MODEL / "definition" / "tables").mkdir(parents=True, exist_ok=True)
    (MODEL / "definition" / "database.tmdl").write_text(tmdl_database(), encoding="utf-8")
    (MODEL / "definition" / "model.tmdl").write_text(tmdl_model(), encoding="utf-8")
    (MODEL / "definition" / "tables" / "cookie_cats.tmdl").write_text(tmdl_table(), encoding="utf-8")

    print("built", DASH / f"{NAME}.pbip", "stage=", STAGE,
          "pages=", len(pages), "visuals=", sum(len(p["_visuals"]) for p in pages))


if __name__ == "__main__":
    build()
