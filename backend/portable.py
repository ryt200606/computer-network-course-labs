"""Private offline submissions. Imported grades retain separate provenance."""

import hashlib
import html
import io
import json
import time
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from .access import class_access, current_user, lookup, run_access, teacher
from .store import (
    artifacts,
    assignments,
    file_hash,
    ident,
    imports,
    obj,
    one,
    packed,
    rows,
    submissions,
    users,
)
from .teaching import Grade

router = APIRouter(prefix="/api")
FORMAT = "netlab-private-submission-v1"
MAX = 2 * 1024 * 1024


def render(view):
    def esc(value):
        return html.escape(str(value))

    rubric = "".join("<li>" + esc(s) + "</li>" for s in view["rubric"])
    refs = "".join(
        "<li>" + esc(r["name"]) + " · " + esc(r["sha256"]) + "</li>"
        for r in view["artifacts"]
    )
    return (
        f'<!doctype html><html lang="zh"><meta charset="utf-8"><h1>{esc(view["title"])}</h1>'
        f'<p>实验 {esc(view["lab_id"])} · {esc(view["mode"])} · {esc(view["student"])}</p>'
        f'<h2>题目</h2><p>{esc(view["question"])}</p><ul>{rubric}</ul>'
        f'<h2>预测</h2><p>{esc(view["prediction"])}</p><h2>作答</h2><p>{esc(view["answer"])}</p>'
        f'<h2>引用证据</h2><p>{esc(view["evidence"])}</p><ol>{refs}</ol>'
        f'<h2>原评阅</h2><p>{esc(view["source_grade"]["score"])} · {esc(view["source_grade"]["feedback"])}</p>'
        "<p>可在课程工作台导入本包并独立评阅。证据摘要可与原课程归档核对。</p></html>"
    )


@router.get("/submissions/{key}/export")
def export_submission(key: str, request: Request, user=Depends(current_user)):
    db = request.app.state.store
    with db.engine.connect() as c:
        item = obj(lookup(c, submissions, key))
        assignment = obj(lookup(c, assignments, item["assignment_id"]))
        if user["id"] != item["student_id"]:
            class_access(c, user, assignment["class_id"], edit=True)
        run = obj(run_access(c, user, item["run_id"]))
        student = lookup(c, users, item["student_id"])["username"]
        evidence = []
        for a in rows(
            c,
            select(artifacts)
            .where(artifacts.c.run_id == run["id"])
            .order_by(artifacts.c.name),
        ):
            path = db.blob(a["sha256"])
            if not path.is_file() or file_hash(path) != a["sha256"]:
                raise HTTPException(409, "原始证据完整性校验失败")
            evidence.append({k: a[k] for k in ("id", "name", "size", "sha256")})
    result = run["result"] or {}
    checks = [
        {"label": str(a.get("label", ""))[:500], "passed": a.get("passed") is True}
        for a in result.get("assertions", [])
        if isinstance(a, dict)
    ]
    metrics = [
        {k: m[k] for k in ("label", "unit", "value") if k in m}
        for m in result.get("metrics", [])
        if isinstance(m, dict) and type(m.get("value")) in (int, float)
    ]
    view = {
        "format": FORMAT,
        "submission_id": key,
        "assignment_id": assignment["id"],
        "student": student,
        "lab_id": run["lab_id"],
        "lab_version": assignment["snapshot"].get("version"),
        "title": assignment["title"],
        "question": assignment["snapshot"].get("question", ""),
        "rubric": assignment["snapshot"].get("rubric", []),
        "mode": run["mode"],
        "scenario": run["scenario"],
        "prediction": run["prediction"],
        "answer": item["answer"],
        "evidence": item["evidence"],
        "run_id": run["id"],
        "params": run["params"],
        "assertions": checks,
        "metrics": metrics,
        "artifacts": evidence,
        "source_grade": {"score": item["score"], "feedback": item["feedback"]},
    }
    data = packed(view).encode()
    if len(data) > MAX:
        raise HTTPException(413, "提交包超过大小上限")
    buf = io.BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        z.writestr("submission.json", data)
        z.writestr("sha256.txt", hashlib.sha256(data).hexdigest())
        z.writestr("index.html", render(view))
    return Response(
        buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="submission-{key}.zip"'},
    )


def read_package(raw):
    try:
        with ZipFile(io.BytesIO(raw)) as z:
            if sorted(z.namelist()) != ["index.html", "sha256.txt", "submission.json"]:
                raise ValueError("提交包目录不匹配")
            if (
                any(i.file_size > MAX for i in z.infolist())
                or z.getinfo("sha256.txt").file_size != 64
            ):
                raise ValueError("提交包大小异常")
            data = z.read("submission.json")
            checksum = hashlib.sha256(data).hexdigest()
            if z.read("sha256.txt").decode("ascii") != checksum:
                raise ValueError("提交包 SHA-256 校验失败")
            view = json.loads(data)
        if view["format"] != FORMAT:
            raise ValueError("提交包版本不匹配")
        for field in (
            "student",
            "lab_id",
            "title",
            "question",
            "run_id",
            "answer",
            "mode",
            "prediction",
        ):
            if not isinstance(view[field], str):
                raise ValueError("提交字段格式错误")
        if not isinstance(view["source_grade"], dict) or not isinstance(
            view["artifacts"], list
        ):
            raise ValueError("评阅或证据结构无效")
        if not isinstance(view["rubric"], list) or any(
            not isinstance(x, str) for x in view["rubric"]
        ):
            raise ValueError("评分点格式无效")
        return checksum, view
    except (
        KeyError,
        TypeError,
        BadZipFile,
        ValueError,
        UnicodeError,
        RuntimeError,
        RecursionError,
    ) as e:
        raise HTTPException(422, "无效的课程提交包") from e


@router.post("/imports")
async def import_submission(request: Request, user=Depends(current_user)):
    teacher(user)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX:
            raise HTTPException(413, "提交包超过大小上限")
        raw.extend(chunk)
    digest, view = read_package(raw)
    with request.app.state.store.engine.begin() as c:
        c.execute(
            update(users).where(users.c.id == user["id"]).values(role=users.c.role)
        )
        prior = one(
            c,
            select(imports).where(
                imports.c.reviewer_id == user["id"], imports.c.sha256 == digest
            ),
        )
        if prior:
            return obj(prior)
        key = ident()
        c.execute(
            imports.insert().values(
                id=key, reviewer_id=user["id"], sha256=digest, snapshot=packed(view)
            )
        )
        return obj(lookup(c, imports, key))


def allowed(key, user, c):
    teacher(user)
    view = lookup(c, imports, key)
    if view["reviewer_id"] != user["id"] and user["role"] != "admin":
        raise HTTPException(404, "导入记录不存在")
    return view


@router.get("/imports")
def list_imports(request: Request, user=Depends(current_user)):
    teacher(user)
    with request.app.state.store.engine.connect() as c:
        query = select(imports)
        if user["role"] != "admin":
            query = query.where(imports.c.reviewer_id == user["id"])
        return rows(c, query.order_by(imports.c.created_at.desc()))


@router.get("/imports/{key}")
def inspect(key: str, request: Request, user=Depends(current_user)):
    with request.app.state.store.engine.connect() as c:
        return obj(allowed(key, user, c))


@router.post("/imports/{key}/grade")
def grade_private(key: str, data: Grade, request: Request, user=Depends(current_user)):
    with request.app.state.store.engine.begin() as c:
        allowed(key, user, c)
        c.execute(
            update(imports)
            .where(imports.c.id == key)
            .values(score=data.score, feedback=data.feedback, graded_at=time.time())
        )
        return obj(lookup(c, imports, key))
