import hashlib
import secrets
import time

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select

from .store import (
    assignments,
    classes,
    members,
    obj,
    one,
    runs,
    sessions,
    submissions,
    users,
)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Input):
    username: str = Field(min_length=1, max_length=64, pattern=r"^[\w.-]+$")
    password: str = Field(min_length=1, max_length=256)


def lookup(conn, table, key):
    item = one(conn, select(table).where(table.c.id == key))
    if not item:
        raise HTTPException(404, "记录不存在")
    return item


def current_user(request: Request):
    store = request.app.state.store
    token = request.cookies.get("netlab_session", "")
    with store.engine.connect() as conn:
        if token:
            user = one(
                conn,
                select(users)
                .join(sessions)
                .where(
                    sessions.c.token == hashlib.sha256(token.encode()).hexdigest(),
                    sessions.c.expires_at > time.time(),
                ),
            )
            if user:
                return obj(user)
        if store.mode == "local":
            local = one(conn, select(users).where(users.c.username == "local"))
            if local:
                return obj(local)
    raise HTTPException(401, "请先登录")


def teacher(user):
    if user["role"] not in ("teacher", "admin"):
        raise HTTPException(403, "需要教师权限")


def visible_classes(user):
    if user["role"] == "admin":
        return select(classes.c.id)
    return select(classes.c.id).where(
        or_(
            classes.c.teacher_id == user["id"],
            classes.c.id.in_(
                select(members.c.class_id).where(members.c.student_id == user["id"])
            ),
        )
    )


def class_access(conn, user, class_id, edit=False):
    item = lookup(conn, classes, class_id)
    if user["role"] == "admin" or item["teacher_id"] == user["id"]:
        return item
    if not edit and one(
        conn,
        select(members).where(
            members.c.class_id == class_id, members.c.student_id == user["id"]
        ),
    ):
        return item
    raise HTTPException(404, "班级不存在或不可访问")


def visible_runs(user):
    if user["role"] == "admin":
        return select(runs)
    permitted = runs.c.user_id == user["id"]
    if user["role"] == "teacher":
        shared = (
            select(submissions.c.run_id)
            .select_from(
                submissions.join(
                    assignments, submissions.c.assignment_id == assignments.c.id
                ).join(classes, assignments.c.class_id == classes.c.id)
            )
            .where(classes.c.teacher_id == user["id"])
        )
        permitted = or_(permitted, runs.c.id.in_(shared))
    return select(runs).where(permitted)


def run_access(conn, user, run_id):
    item = one(conn, visible_runs(user).where(runs.c.id == run_id))
    if not item:
        raise HTTPException(404, "运行不存在或不可访问")
    return item
