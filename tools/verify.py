"""Offline checks for the published report, experimental records and exercises."""

import hashlib
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
PAGES = (5, 7, 9, 12, 15, 16, 17, 18, 20, 22, 23, 25, 27, 29, 31, 33, 34, 38, 40, 44)
SECTIONS = ("一、实验目的", "二、实验仪器与环境", "三、实验过程与结果", "四、实验思考题", "五、实验中遇到的问题及其解决过程")
DOCS = (
    "README.md", "backend/README.md", "course/README.md", "delivery/README.md",
    "delivery/frames/README.md", "docs/README.md", "docs/report.md", "docs/复现实验.md",
    "experiments/README.md", "experiments/wireless/rate_control/README.md",
    "frontend/README.md", "network/README.md",
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def report():
    body = read("docs/report.md")
    labs = json.loads(read("course/labs.json"))
    ids = [f"{i:02}" for i in range(1, 20)]
    require([lab["id"] for lab in labs] == ids, "课程清单与报告题号不符")
    rows = re.findall(r"^\| (\d{2}) \| \[.+?\]\(#lab-(\d{2})\) \| (\d+) \|", body, re.M)
    require(rows == [(k, k, str(pg)) for k, pg in zip(ids, PAGES)], "目录题号或起始页不符")
    parts = re.split(r'<a name="(?:lab-\d\d|discussion)"></a>', body)
    require(len(parts) == 21 and "综合讨论与结论" in parts[-1], "实验或综合讨论缺失")
    for number, section in zip(ids, parts[1:-1]):
        require(section.strip().startswith("### " + number), f"题号顺序不符 {number}")
        headings = re.findall(r"^#### ([一二三四五]、.+)$", section, re.M)
        require(tuple(headings) == SECTIONS, f"实验 {number} 的五个栏目不完整")
    figures = re.findall(r"!\[[^\]]*\]\((figures/fig-[\d-]+\.png)\)", body)
    require(len(set(figures)) == len(figures) == 35 and "图 17-4" in body, "图表目录不符")
    expected = {"docs/report.pdf", *("docs/" + fig for fig in figures)}
    assets = set()
    for line in read("delivery/report.sha256").splitlines():
        digest, name = line.split("  ", 1)
        require(name in expected and name not in assets, f"清单路径不符 {name}")
        assets.add(name)
        require(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, f"文件摘要不符 {name}")
    require(assets == expected, "报告文件校验清单不全")
    print("报告  19 项实验、95 个栏目、20 处目录跳转、公开 PDF 和 35 幅插图")


def links():
    documents = {name: read(name) for name in DOCS}
    count = 0
    for src, text in documents.items():
        for url in re.findall(r"\]\(([^)\s]+)\)", text):
            item = urlsplit(url)
            if item.scheme in {"http", "https", "mailto"}:
                continue
            path = posixpath.normpath(posixpath.join(posixpath.dirname(src), unquote(item.path))) if item.path else src
            require(not path.startswith(("/", "..")) and not item.scheme and not item.netloc, f"{src} 路径异常 {url}")
            require((ROOT / path).exists(), f"{src} 缺少目标 {url}")
            anchor = unquote(item.fragment)
            if anchor:
                lines = re.fullmatch(r"L(\d+)(?:-L(\d+))?", anchor)
                if lines:
                    last = int(lines[2] or lines[1])
                    require(1 <= int(lines[1]) <= last <= len(read(path).splitlines()), f"{src} 行号越界 {url}")
                else:
                    require(f'name="{anchor}"' in documents.get(path, ""), f"{src} 缺少章节 {url}")
            count += 1
    print(f"索引  {len(documents)} 份文档，{count} 处相对路径、章节或源码行号")


def run(*args):
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", *args], cwd=ROOT,
        capture_output=True, encoding="utf-8", timeout=120, check=False,
    )
    if result.returncode:
        raise ValueError(f"{' '.join(args)} 退出码 {result.returncode}\n{result.stdout}{result.stderr}")
    return result.stdout.strip()


def main():
    report()
    links()
    print(run("delivery/frames/check.py"))
    print(run("tools/verify_evidence.py"))
    replay = json.loads(run("-m", "course.check"))
    require([r["lab"] for r in replay] == [f"{k:02}" for k in range(1, 20)], "回放清单题号不符")
    require(all(r["passed"] is True for r in replay), "有练习样例未通过")
    print("工作台  19 项回放通过。01–13 使用独立练习样例，与上面的实测字段分开检验。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"核验失败　{exc}")
