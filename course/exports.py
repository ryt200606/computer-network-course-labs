"""Render one immutable run snapshot. HTML, DOCX and PDF share one set of rows."""

import html
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def sections(run):
    lab = run.get("snapshot") or {}
    result = run.get("result") or {}
    rows = [
        (
            "运行信息",
            [
                ("运行编号", run.get("id", "")),
                ("执行方式", run.get("mode", "")),
                ("场景", run.get("scenario", "")),
                ("执行状态", run.get("status", "")),
                ("证据来源", result.get("source", "")),
                ("预测", run.get("prediction") or "未填写"),
            ],
        ),
        (
            "判定",
            [
                (
                    str(a.get("label", "")),
                    (
                        "通过"
                        if a.get("passed")
                        else "证据不足" if a.get("passed") is None else "未通过"
                    )
                    + "　"
                    + str(a.get("detail", "")),
                )
                for a in result.get("assertions", [])
            ],
        ),
        (
            "测量",
            [
                (
                    str(m.get("label", "")),
                    str(m.get("value", "")) + " " + str(m.get("unit", "")),
                )
                for m in result.get("metrics", [])
            ],
        ),
        (
            "原始样本",
            [
                (
                    str(s.get("group", "")) + " / " + str(s.get("attempt", "")),
                    str(s.get("value", ""))
                    + " "
                    + str(s.get("unit", ""))
                    + "　"
                    + str(s.get("source", ""))
                    + " 行 "
                    + str(s.get("line", "")),
                )
                for s in result.get("samples", [])
            ],
        ),
        (
            "证据定位",
            [
                (str(e.get("member", "")), str(e.get("sha256", "")))
                for e in result.get("evidence", [])
                if isinstance(e, dict)
            ],
        ),
    ]
    if result.get("note"):
        rows.append(("适用条件", [("", result["note"])]))
    return "实验 " + str(run.get("lab_id", "")) + "　" + str(
        lab.get("title", "课程运行报告")
    ), [(head, vals) for head, vals in rows if vals]


def render_html(title, sections):
    esc = lambda v: html.escape(str(v), quote=True)
    out = [
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>@page{size:A4;margin:20mm}body{font:15px/1.65 "Microsoft YaHei",sans-serif;color:#20373c;max-width:900px;margin:auto}h2{break-after:avoid}table{border-collapse:collapse;width:100%}td{padding:5px;border-bottom:1px solid #cdd;vertical-align:top;overflow-wrap:anywhere}tr{break-inside:avoid}td:first-child{width:31%}</style><title>'
        + esc(title)
        + "</title><h1>"
        + esc(title)
        + "</h1>"
    ]
    for head, items in sections:
        out.append(
            "<h2>"
            + esc(head)
            + "</h2><table>"
            + "".join(
                "<tr><td>" + esc(k) + "</td><td>" + esc(v) + "</td></tr>"
                for k, v in items
            )
            + "</table>"
        )
    return "".join(out).encode("utf-8")


def pdf_from_html(content):
    candidates = [
        os.environ.get("NETLAB_BROWSER"),
        shutil.which("chromium"),
        shutil.which("google-chrome"),
        os.path.join(
            os.environ.get("ProgramFiles(x86)", ""),
            "Microsoft",
            "Edge",
            "Application",
            "msedge.exe",
        ),
        os.path.join(
            os.environ.get("ProgramFiles", ""),
            "Google",
            "Chrome",
            "Application",
            "chrome.exe",
        ),
    ]
    binary = next((p for p in candidates if p and Path(p).is_file()), None)
    if not binary:
        raise RuntimeError(
            "PDF 导出需要本机 Edge 或 Chromium，可用 NETLAB_BROWSER 指定"
        )
    with tempfile.TemporaryDirectory(prefix="netlab-print-") as tmp:
        root = Path(tmp)
        source = root / "report.html"
        dest = root / "report.pdf"
        source.write_bytes(content)
        args = [
            binary,
            "--headless",
            "--disable-gpu",
            "--disable-extensions",
            "--disable-background-networking",
            "--no-first-run",
            "--no-pdf-header-footer",
            "--allow-file-access-from-files",
            "--user-data-dir=" + str(root / "profile"),
            "--print-to-pdf=" + str(dest),
            source.as_uri(),
        ]
        try:
            subprocess.run(
                args,
                timeout=45,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("浏览器未完成 PDF 导出") from exc
        if not dest.is_file():
            raise RuntimeError("浏览器没有生成 PDF")
        return dest.read_bytes()


def make_report(run, fmt):
    title, rows = sections(run)
    if fmt == "html":
        return render_html(title, rows)
    if fmt == "pdf":
        return pdf_from_html(render_html(title, rows))
    if fmt != "docx":
        raise ValueError("未知报告格式")
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    doc.add_heading(title, 0)
    for head, items in rows:
        doc.add_heading(head, 1)
        for key, value in items:
            p = doc.add_paragraph()
            p.add_run(str(key) + "　").bold = True
            p.add_run(str(value))
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
