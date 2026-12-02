"""FastAPI routes for the local workstation and authenticated class service."""

from contextlib import asynccontextmanager
import hashlib
import io
import ipaddress
import json
import os
from pathlib import PurePosixPath
import secrets
import threading
import time
from urllib.parse import urlsplit
from uuid import UUID
from zipfile import ZipFile, ZIP_DEFLATED

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.exc import IntegrityError

from course.catalog import labs
from .access import (
    Credentials,
    Input,
    current_user,
    lookup,
    run_access,
    visible_classes,
    visible_runs,
)
from .store import (
    ROOT,
    Store,
    add_event,
    artifacts,
    classes,
    events,
    file_hash,
    ident,
    obj,
    one,
    packed,
    rows,
    runs,
    sessions,
    users,
    verify_password,
)
from .teaching import lesson, router
from .worker import ACTIVE, TOPOLOGY_SCENARIOS, Worker, validate_input


class StartRun(Input):
    lab_id: str = Field(min_length=2, max_length=2)
    mode: str = Field(default="replay", pattern="^(replay|live)$")
    scenario: str = Field(default="", max_length=40)
    params: dict = Field(default_factory=dict)
    prediction: str = Field(default="", max_length=6000)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


def loopback(value):
    if value in {"localhost", "testclient", "testserver"}:
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except (ValueError, TypeError):
        return False


def application(store=None, run_worker=None):
    db = store or Store()
    if run_worker is None:
        run_worker = os.environ.get("NETLAB_WORKER", "1") == "1"

    @asynccontextmanager
    async def lifespan(_app):
        db.initialize()
        worker = Worker(db) if run_worker else None
        if worker:
            worker.thread.start()
        try:
            yield
        finally:
            if worker:
                worker.stop.set()
                worker.thread.join(timeout=8)
            db.engine.dispose()

    app = FastAPI(title="计网课程实验工作台", version="1.0", lifespan=lifespan)
    app.state.store = db
    app.include_router(router)
    from .portable import router as portable_router

    app.include_router(portable_router)
    failures, login_lock = {}, threading.Lock()

    @app.middleware("http")
    async def access_boundary(req: Request, call_next):
        if db.mode == "local" and not (
            req.client and loopback(req.client.host) and loopback(req.url.hostname)
        ):
            return JSONResponse({"detail": "个人配置仅允许回环访问"}, 403)
        origin = req.headers.get("origin")
        if (
            origin
            and req.method not in {"GET", "HEAD", "OPTIONS"}
            and (
                urlsplit(origin).netloc.lower() != req.url.netloc.lower()
                or urlsplit(origin).scheme not in {"http", "https"}
            )
        ):
            return JSONResponse({"detail": "拒绝跨来源写入"}, 403)
        response = await call_next(req)
        response.headers["X-Content-Type-Options"] = "nosniff"
        if req.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/health")
    def health():
        with db.engine.connect() as c:
            c.execute(select(1))
        return {"ok": True, "mode": db.mode, "database": db.engine.dialect.name}

    @app.post("/api/login")
    def login(data: Credentials, request: Request, response: Response):
        address = request.client.host if request.client else "local"
        now = time.time()
        with login_lock:
            recent = [t for t in failures.get(address, []) if t > now - 60]
            if len(recent) >= 20:
                raise HTTPException(429, "请稍后再试")
            failures[address] = recent + [now]
        with db.engine.begin() as c:
            account = one(c, select(users).where(users.c.username == data.username))
            if not account or not verify_password(
                data.password, account["password_hash"]
            ):
                raise HTTPException(401, "用户名或密码错误")
            token = secrets.token_urlsafe(32)
            c.execute(delete(sessions).where(sessions.c.expires_at <= now))
            c.execute(
                sessions.insert().values(
                    token=hashlib.sha256(token.encode()).hexdigest(),
                    user_id=account["id"],
                    expires_at=now + 8 * 3600,
                )
            )
        with login_lock:
            failures.pop(address, None)
        response.set_cookie(
            "netlab_session",
            token,
            httponly=True,
            samesite="strict",
            secure=request.url.scheme == "https" or os.getenv("NETLAB_HTTPS") == "1",
            max_age=8 * 3600,
        )
        return obj(account)

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        token = request.cookies.get("netlab_session", "")
        with db.engine.begin() as c:
            c.execute(
                delete(sessions).where(
                    sessions.c.token == hashlib.sha256(token.encode()).hexdigest()
                )
            )
        response.delete_cookie("netlab_session")
        return {"ok": True}

    @app.get("/api/me")
    def me(user=Depends(current_user)):
        return {**user, "mode": db.mode}

    @app.get("/api/labs")
    def catalog(user=Depends(current_user)):
        return labs()

    @app.get("/api/labs/{key}")
    def lab(key: str, user=Depends(current_user)):
        return lesson(key)

    @app.get("/api/dashboard")
    def dashboard(user=Depends(current_user)):
        with db.engine.connect() as c:
            visible = visible_runs(user).subquery()
            counts = dict(
                c.execute(
                    select(visible.c.status, func.count()).group_by(visible.c.status)
                ).all()
            )
            return {
                "labs": len(labs()),
                "runs": sum(counts.values()),
                "by_status": counts,
                "classes": c.scalar(
                    select(func.count())
                    .select_from(classes)
                    .where(classes.c.id.in_(visible_classes(user)))
                ),
            }

    @app.post("/api/runs")
    def start(data: StartRun, user=Depends(current_user)):
        lab = lesson(data.lab_id)
        if data.mode == "live" and data.scenario not in lab["scenarios"]:
            raise HTTPException(422, "此实验未启用所选现场场景")
        try:
            scenario = validate_input(
                data.lab_id, data.mode, data.scenario, data.params
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        with db.engine.begin() as c:
            # Serialize per-owner quota and idempotency decisions across workers and DB dialects.
            c.execute(
                update(users).where(users.c.id == user["id"]).values(role=users.c.role)
            )
            if data.idempotency_key:
                prior = one(
                    c,
                    select(runs).where(
                        runs.c.user_id == user["id"],
                        runs.c.idempotency_key == data.idempotency_key,
                    ),
                )
                if prior:
                    if (
                        prior["lab_id"],
                        prior["mode"],
                        prior["scenario"],
                        prior["params"],
                        prior["prediction"],
                    ) != (
                        data.lab_id,
                        data.mode,
                        scenario,
                        packed(data.params),
                        data.prediction,
                    ):
                        raise HTTPException(409, "相同请求编号已绑定其他输入")
                    return obj(prior)
            active = c.scalar(
                select(func.count())
                .select_from(runs)
                .where(runs.c.user_id == user["id"], runs.c.status.in_(ACTIVE))
            )
            if active >= 4:
                raise HTTPException(429, "该账户已有四个排队或执行中的任务")
            used = (
                c.scalar(
                    select(func.sum(artifacts.c.size))
                    .select_from(artifacts.join(runs))
                    .where(runs.c.user_id == user["id"])
                )
                or 0
            )
            if used >= int(os.getenv("NETLAB_USER_QUOTA_BYTES", 1024**3)):
                raise HTTPException(429, "账户归档配额已用完")
            key = ident()
            unavailable = (
                db.mode == "class"
                and scenario in TOPOLOGY_SCENARIOS
                and os.environ.get("NETLAB_TOPOLOGY_ENABLED") != "1"
            )
            c.execute(
                runs.insert().values(
                    id=key,
                    user_id=user["id"],
                    lab_id=data.lab_id,
                    mode=data.mode,
                    scenario=scenario,
                    params=packed(data.params),
                    snapshot=packed(lab),
                    prediction=data.prediction,
                    idempotency_key=data.idempotency_key,
                    status="blocked" if unavailable else "queued",
                    error="班级部署尚未启用独立拓扑执行器" if unavailable else None,
                    finished_at=time.time() if unavailable else None,
                )
            )
            add_event(
                c,
                key,
                "blocked" if unavailable else "queued",
                "缺少隔离拓扑执行器" if unavailable else "已固定题目版本和运行参数",
            )
            return obj(lookup(c, runs, key))

    @app.get("/api/runs")
    def history(user=Depends(current_user), limit: int = 100, offset: int = 0):
        if not 1 <= limit <= 200 or offset < 0:
            raise HTTPException(422, "分页参数无效")
        with db.engine.connect() as c:
            columns = [
                col
                for col in runs.columns
                if col.name not in {"snapshot", "result", "lease"}
            ]
            query = (
                visible_runs(user)
                .with_only_columns(*columns)
                .order_by(runs.c.created_at.desc())
            )
            return rows(c, query.limit(limit).offset(offset))

    @app.get("/api/runs/{key}")
    def run(key: str, user=Depends(current_user)):
        with db.engine.connect() as c:
            return obj(run_access(c, user, key))

    @app.get("/api/runs/{key}/events")
    def timeline(key: str, after: UUID | None = None, user=Depends(current_user)):
        with db.engine.connect() as c:
            run_access(c, user, key)
            query = select(events).where(events.c.run_id == key)
            if after is not None:
                anchor = one(
                    c,
                    select(events.c.created_at, events.c.id).where(
                        events.c.run_id == key, events.c.id == str(after)
                    ),
                )
                if not anchor:
                    raise HTTPException(422, "事件游标不属于本次运行")
                query = query.where(
                    tuple_(events.c.created_at, events.c.id)
                    > (anchor["created_at"], anchor["id"])
                )
            return rows(c, query.order_by(events.c.created_at, events.c.id))

    @app.post("/api/runs/{key}/cancel")
    def cancel(key: str, user=Depends(current_user)):
        with db.engine.begin() as c:
            row = run_access(c, user, key)
            if row["user_id"] != user["id"] and user["role"] != "admin":
                raise HTTPException(403, "只可取消本人的运行")
            for before, after in (("queued", "cancelled"), ("running", "cancelling")):
                changed = c.execute(
                    update(runs)
                    .where(runs.c.id == key, runs.c.status == before)
                    .values(
                        status=after,
                        finished_at=time.time() if before == "queued" else None,
                    )
                )
                if changed.rowcount:
                    add_event(c, key, after, "已请求取消")
                    break
            return obj(lookup(c, runs, key))

    @app.get("/api/runs/{key}/artifacts")
    def files(key: str, user=Depends(current_user)):
        with db.engine.connect() as c:
            run_access(c, user, key)
            return rows(
                c,
                select(artifacts)
                .where(artifacts.c.run_id == key)
                .order_by(artifacts.c.name),
            )

    @app.get("/api/runs/{key}/artifacts/{artifact_id}")
    def download(
        key: str, artifact_id: str, preview: bool = False, user=Depends(current_user)
    ):
        with db.engine.connect() as c:
            run_access(c, user, key)
            file = one(
                c,
                select(artifacts).where(
                    artifacts.c.id == artifact_id, artifacts.c.run_id == key
                ),
            )
        if not file:
            raise HTTPException(404, "证据不存在")
        path = db.blob(file["sha256"])
        if not path.is_file() or file_hash(path) != file["sha256"]:
            raise HTTPException(409, "证据完整性校验失败")
        text_file = PurePosixPath(file["name"]).suffix.lower() in {
            ".json",
            ".jsonl",
            ".txt",
            ".csv",
            ".log",
            ".md",
        }
        return FileResponse(
            path,
            filename=PurePosixPath(file["name"]).name,
            media_type=(
                "text/plain; charset=utf-8" if text_file else "application/octet-stream"
            ),
            content_disposition_type=(
                "inline" if preview and text_file else "attachment"
            ),
            headers={
                "Content-Security-Policy": "sandbox; default-src 'none'",
                "X-Evidence-SHA256": file["sha256"],
            },
        )

    @app.get("/api/runs/{key}/share")
    def share(key: str, user=Depends(current_user)):
        from .maintenance import public_bundle

        with db.engine.connect() as c:
            row = obj(run_access(c, user, key))
            if row["status"] in ACTIVE:
                raise HTTPException(409, "运行仍在执行")
            try:
                content = public_bundle(db, c, row)
            except ValueError as exc:
                raise HTTPException(409, str(exc))
        return Response(
            content,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="lab-{row["lab_id"]}-summary.zip"'
            },
        )

    def evidence_check(c, key):
        checked = []
        for file in c.execute(
            select(artifacts).where(artifacts.c.run_id == key)
        ).mappings():
            path = db.blob(file["sha256"])
            verified = path.is_file() and file_hash(path) == file["sha256"]
            checked.append(
                {"id": file["id"], "name": file["name"], "verified": verified}
            )
        return checked

    @app.post("/api/runs/{key}/verify")
    def verify_files(key: str, user=Depends(current_user)):
        with db.engine.connect() as c:
            row = run_access(c, user, key)
            if row["status"] in ACTIVE:
                raise HTTPException(409, "请等待运行结束")
            checked = evidence_check(c, key)
        return {
            "verified": bool(checked) and all(x["verified"] for x in checked),
            "files": checked,
        }

    @app.get("/api/runs/{key}/report.{fmt}")
    def report(key: str, fmt: str, user=Depends(current_user)):
        types = {
            "html": "text/html; charset=utf-8",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "pdf": "application/pdf",
        }
        if fmt not in types:
            raise HTTPException(404, "未知报告格式")
        with db.engine.connect() as c:
            row = obj(run_access(c, user, key))
            if row["status"] in ACTIVE:
                raise HTTPException(409, "运行仍在执行")
            if any(not f["verified"] for f in evidence_check(c, key)):
                raise HTTPException(409, "证据完整性校验失败")
        try:
            from course.exports import make_report

            data = make_report(row, fmt)
        except (FileNotFoundError, ImportError, RuntimeError, OSError) as exc:
            raise HTTPException(503, "本机报告生成工具暂不可用") from exc
        return Response(
            data,
            media_type=types[fmt],
            headers={
                "Content-Disposition": f'attachment; filename="lab-{row["lab_id"]}-{key}.{fmt}"',
                "Content-Security-Policy": "sandbox; default-src 'none'",
            },
        )

    dist = ROOT / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


def create_app():
    return application()


# Uvicorn factory: python -m uvicorn backend.main:create_app --factory
