"""Portable, versioned backups and privacy-preserving offline summary bundles."""

from datetime import datetime, timezone
import hashlib
import html
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from sqlalchemy import func, select
from .store import (
    artifacts,
    assignments,
    classes,
    events,
    file_hash,
    ident,
    imports,
    members,
    packed,
    runs,
    submissions,
    users,
)
from .worker import ACTIVE

# Logins expire on migration. Account password hashes are private backup data.
TABLES = (
    users,
    classes,
    members,
    assignments,
    runs,
    events,
    artifacts,
    submissions,
    imports,
)
FORMAT = "netlab-private-backup-v1"


def public_bundle(store, connection, run):
    result = run.get("result") or {}
    refs = []
    for index, item in enumerate(
        connection.execute(
            select(artifacts)
            .where(artifacts.c.run_id == run["id"])
            .order_by(artifacts.c.name)
        ).mappings(),
        1,
    ):
        path = store.blob(item["sha256"])
        if not path.is_file() or file_hash(path) != item["sha256"]:
            raise ValueError("证据完整性校验失败")
        refs.append({"index": index, "sha256": item["sha256"], "size": item["size"]})
    # The public format is an allowlist. User prose, log text, network identifiers,
    # raw filenames, credentials, addresses and raw captures never enter it.
    checks = [
        {"index": i, "passed": a.get("passed") is True}
        for i, a in enumerate(result.get("assertions", []), 1)
        if isinstance(a, dict)
    ]
    metrics = [
        {"index": i, "value": m["value"]}
        for i, m in enumerate(result.get("metrics", []), 1)
        if isinstance(m, dict) and type(m.get("value")) in (float, int)
    ]
    view = {
        "format": "netlab-public-summary-v1",
        "lab_id": run["lab_id"],
        "mode": run["mode"],
        "scenario": run["scenario"],
        "status": run["status"],
        "assertions": checks,
        "metrics": metrics,
        "artifacts": refs,
    }
    row_html = "".join(
        f'<tr><td>{a["index"]}</td><td>{"通过" if a["passed"] else "未通过"}</td></tr>'
        for a in checks
    )
    title = f'实验 {html.escape(run["lab_id"])} · 离线结果摘要'
    page = (
        f'<!doctype html><html lang="zh"><meta charset="utf-8"><title>{title}</title>'
        f'<h1>{title}</h1><p>方式 {html.escape(run["mode"])}，状态 {html.escape(run["status"])}</p>'
        f"<table><thead><tr><th>断言</th><th>判定</th></tr></thead><tbody>{row_html}</tbody></table>"
        f"<p>{len(refs)} 项证据已核对，摘要与 SHA-256 见 summary.json。</p></html>"
    )
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as z:
        z.writestr("summary.json", packed(view))
        z.writestr("index.html", page.encode("utf8"))
    return buffer.getvalue()


def backup(store, target, include_course=False):
    target = Path(target).resolve()
    if target.exists():
        raise ValueError("目标文件已存在")
    target.parent.mkdir(parents=True, exist_ok=True)
    store.initialize(local=False)
    stage = target.with_name(ident() + ".partial")
    try:
        with store.engine.connect() as connection:
            if store.engine.dialect.name == "postgresql":
                connection = connection.execution_options(
                    isolation_level="REPEATABLE READ"
                )
            with connection.begin():
                if store.engine.dialect.name == "sqlite":
                    connection.exec_driver_sql("BEGIN")
                data = {
                    t.name: [
                        dict(row) for row in connection.execute(select(t)).mappings()
                    ]
                    for t in TABLES
                }
        sums = {r["sha256"] for r in data["artifacts"]}
        with ZipFile(stage, "w", ZIP_DEFLATED, compresslevel=3) as z:
            for digest in sorted(sums):
                path = store.blob(digest)
                if not path.is_file() or file_hash(path) != digest:
                    raise ValueError("证据完整性校验失败：" + digest)
                z.write(path, "blobs/" + digest)
            archive_sha = None
            if include_course:
                from course.archive import ARCHIVE_SHA256, archive_path

                path = store.home / "course.zip"
                if not path.exists():
                    path = archive_path()
                archive_sha = file_hash(path)
                if archive_sha != ARCHIVE_SHA256:
                    raise ValueError("冻结包完整性校验失败")
                z.write(path, "course.zip")
            encoded = packed(data).encode()
            z.writestr("records.json", encoded)
            z.writestr(
                "manifest.json",
                packed(
                    {
                        "format": FORMAT,
                        "sha256": hashlib.sha256(encoded).hexdigest(),
                        "course_sha256": archive_sha,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    }
                ),
            )
        # Both paths are in the same directory. Link creation refuses to overwrite a competing backup.
        os.link(stage, target)
    finally:
        stage.unlink(missing_ok=True)
    return {
        "path": str(target),
        "runs": len(data["runs"]),
        "artifacts": len(sums),
        "course": bool(archive_sha),
    }


def restore(store, source):
    store.initialize(local=False)
    if (store.home / "course.zip").exists() or (store.home / "blobs").exists():
        raise ValueError("还原需要新的证据目录")
    with store.engine.begin() as connection, ZipFile(source) as z:
        if any(connection.scalar(select(func.count()).select_from(t)) for t in TABLES):
            raise ValueError("只允许还原到空数据库")
        names = z.namelist()
        if (
            len(names) != len(set(names))
            or z.getinfo("records.json").file_size > 256 * 1024**2
        ):
            raise ValueError("备份目录或大小异常")
        info = json.loads(z.read("manifest.json"))
        encoded = z.read("records.json")
        if (
            info.get("format") != FORMAT
            or hashlib.sha256(encoded).hexdigest() != info["sha256"]
        ):
            raise ValueError("备份元数据校验失败")
        data = json.loads(encoded)
        if set(data) != {t.name for t in TABLES}:
            raise ValueError("备份表集合错误")
        sizes = {a["sha256"]: a["size"] for a in data["artifacts"]}
        expected = {"manifest.json", "records.json"} | {"blobs/" + d for d in sizes}
        if info.get("course_sha256"):
            from course.archive import ARCHIVE_SHA256

            if info["course_sha256"] != ARCHIVE_SHA256:
                raise ValueError("冻结包版本不匹配")
            expected.add("course.zip")
        if set(names) != expected:
            raise ValueError("备份含未声明的文件或缺少数据")
        with TemporaryDirectory(dir=store.home) as directory:
            temp = Path(directory)
            import shutil

            for digest, size in sizes.items():
                store.blob(
                    digest
                )  # validates digest syntax before any filesystem writes
                entry = z.getinfo("blobs/" + digest)
                if entry.file_size != size or size > 256 * 1024**2:
                    raise ValueError("证据大小不匹配")
                with z.open(entry) as src, (temp / digest).open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                if file_hash(temp / digest) != digest:
                    raise ValueError("证据哈希不匹配：" + digest)
            if info.get("course_sha256"):
                with z.open("course.zip") as src, (temp / "course.zip").open(
                    "wb"
                ) as dst:
                    shutil.copyfileobj(src, dst)
                if file_hash(temp / "course.zip") != info["course_sha256"]:
                    raise ValueError("冻结包散列不匹配")
            for run in data["runs"]:
                if run["status"] in ACTIVE:
                    run.update(
                        status="interrupted",
                        lease=None,
                        error="从运行中备份还原，请重新执行",
                    )
            for t in TABLES:
                if data[t.name]:
                    connection.execute(t.insert(), data[t.name])
            # Only publish validated data after database constraints have been checked.
            for digest in sizes:
                store.publish(temp / digest)
            if info.get("course_sha256"):
                os.replace(temp / "course.zip", store.home / "course.zip")
    return {
        "runs": len(data["runs"]),
        "artifacts": len(sizes),
        "course": bool(info.get("course_sha256")),
    }
