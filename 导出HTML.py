r"""把已运行的 Notebook 导出为便于阅读/打印的 HTML（单文件，图片内嵌）。"""
import re
from pathlib import Path
import nbformat
from nbconvert import HTMLExporter

HERE = Path(__file__).resolve().parent
NB = HERE / "我的分析_07电商_期中初版.ipynb"
OUT = HERE / "作业_07电商_期中初版.html"

CSS = """
<style>
:root { --ink:#1f2328; --muted:#57606a; --line:#d0d7de; --navy:#1F4E79; }
html { font-size: 16px; }
body {
  font-family: -apple-system, "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
  color: var(--ink); max-width: 900px; margin: 0 auto; padding: 28px 20px 80px;
  line-height: 1.8; background: #fff;
}
.jp-Notebook { padding: 0 !important; }
h1 { font-size: 30px; line-height: 1.3; margin: 0 0 6px; color: var(--navy); }
h2 { font-size: 23px; line-height: 1.4; margin: 8px 0 22px; color: var(--navy); }
h3 { font-size: 19px; margin: 38px 0 12px; color: var(--navy);
     border-bottom: 1.5px solid #c9d8ea; padding-bottom: 5px; }
h4 { font-size: 16.5px; margin: 26px 0 8px; color: #243b53; }
p { margin: 0.55em 0; }
strong { color: #12263a; }
blockquote { border-left: 4px solid #c9d8ea; background: #f6f9fc;
             margin: 14px 0; padding: 8px 16px; color: #444; }
blockquote p { margin: 0; }
table { border-collapse: collapse; width: 100%; font-size: 14px; margin: 14px 0; }
th, td { border: 1px solid var(--line); padding: 6px 9px; text-align: left;
         vertical-align: top; line-height: 1.6; }
th { background: #eef4fb; font-weight: 600; }
img { max-width: 100%; height: auto; display: block; margin: 10px auto 6px; }
hr { border: none; border-top: 1px solid var(--line); margin: 24px 0; }
.jp-InputArea-editor, pre { font-size: 12.5px !important; line-height: 1.5 !important; }
.jp-InputArea-editor pre, .jp-OutputArea pre, .jp-RenderedText pre {
  white-space: pre-wrap !important; overflow-wrap: anywhere;
}
.jp-InputPrompt, .jp-OutputPrompt { font-size: 11px !important; color: var(--muted) !important; }
.jp-Cell { margin-bottom: 14px; }
.jp-RenderedHTMLCommon { padding-right: 0 !important; }
@media print {
  @page { size: A4; margin: 14mm 15mm; }
  body { max-width: none; padding: 0; }
  .jp-RenderedHTMLCommon { font-size: 12.7px !important; line-height: 1.5 !important; }
  .jp-RenderedHTMLCommon h1 { font-size: 19pt !important; margin: 0 0 4pt !important; }
  .jp-RenderedHTMLCommon h2 { font-size: 14.5pt !important; margin: 2pt 0 8pt !important; }
  .jp-RenderedHTMLCommon h3 { font-size: 12.5pt !important; margin: 9pt 0 3pt !important; }
  .jp-RenderedHTMLCommon h4 { font-size: 11pt !important; margin: 7pt 0 2pt !important; }
  .jp-RenderedHTMLCommon p { margin: 0.1em 0 !important; }
  table { font-size: 8.5pt; margin: 5pt 0; }
  th, td { padding: 4px 7px; }
  img { max-height: 6.0cm; }
  .pb { display: none; }
  pre { font-size: 8pt !important; line-height: 1.45 !important; }
  .jp-OutputArea { page-break-inside: avoid; }
  .jp-RenderedHTMLCommon table, .jp-RenderedHTMLCommon img { page-break-inside: avoid; }
  .jp-MarkdownCell:has(img) { page-break-inside: avoid; break-inside: avoid; }
  h3, h4 { page-break-after: avoid; }
  a { color: inherit; text-decoration: none; }
}
</style>
"""

nb = nbformat.read(NB, as_version=4)
exporter = HTMLExporter(template_name="lab")
body, _ = exporter.from_notebook_node(nb)
html = body.replace("</head>", CSS + "\n</head>", 1)
# 去掉 CDN 脚本，保证离线打开不依赖网络（本文无公式/控件）
html = re.sub(r'<script src="https://cdnjs\.cloudflare\.com[^>]*>\s*</script>\s*', "", html)
OUT.write_text(html, encoding="utf-8")
print("已导出", OUT, f"{OUT.stat().st_size/1024:.0f} KB")
