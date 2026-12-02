"""Class, assignment, submission and grading routes."""

import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from course.catalog import labs
from .access import (
    Credentials,
    Input,
    class_access,
    current_user,
    lookup,
    run_access,
    teacher,
    visible_classes,
)
from .store import (
    artifacts,
    assignments,
    classes,
    ident,
    members,
    obj,
    one,
    packed,
    password_hash,
    rows,
    submissions,
    users,
)

router = APIRouter(prefix="/api")


def lesson(key):
    for lab in labs():
        if key == lab["id"]:
            return lab
    raise HTTPException(404, "未知实验编号")


class ClassInput(Input):
    name: str = Field(min_length=1, max_length=120)


class Assignment(Input):
    title: str = Field(min_length=1, max_length=160)
    lab_id: str
    mode: str = Field(default="replay", pattern="^(live|replay)$")
    prompt: str = Field(default="", max_length=4000)
    rubric: list[str] = Field(default_factory=list, max_length=32)


class Submission(Input):
    run_id: str = Field(max_length=36)
    answer: str = Field(default="", max_length=12000)
    evidence: str | list[str] = ""


class Grade(Input):
    score: int = Field(ge=0, le=100)
    feedback: str = Field(default="", max_length=6000)


@router.get("/classes")
def list_classes(request: Request, user=Depends(current_user)):
    with request.app.state.store.engine.connect() as c:
        return rows(
            c,
            select(classes)
            .where(classes.c.id.in_(visible_classes(user)))
            .order_by(classes.c.created_at),
        )


@router.post("/classes")
def create_class(data: ClassInput, request: Request, user=Depends(current_user)):
    teacher(user)
    with request.app.state.store.engine.begin() as c:
        key = ident()
        c.execute(
            classes.insert().values(id=key, name=data.name, teacher_id=user["id"])
        )
        return obj(lookup(c, classes, key))


@router.get("/classes/{key}/students")
def list_students(key: str, request: Request, user=Depends(current_user)):
    with request.app.state.store.engine.connect() as c:
        class_access(c, user, key, edit=True)
        return rows(
            c,
            select(users.c.id, users.c.username, users.c.role)
            .join(members)
            .where(members.c.class_id == key),
        )


@router.post("/classes/{key}/students")
def create_student(
    key: str, data: Credentials, request: Request, user=Depends(current_user)
):
    with request.app.state.store.engine.begin() as c:
        class_access(c, user, key, edit=True)
        if len(data.password) < 10:
            raise HTTPException(422, "新账户密码至少 10 个字符")
        sid = ident()
        try:
            c.execute(
                users.insert().values(
                    id=sid,
                    username=data.username,
                    role="student",
                    password_hash=password_hash(data.password),
                )
            )
            c.execute(members.insert().values(class_id=key, student_id=sid))
        except IntegrityError:
            raise HTTPException(409, "用户名已存在，请用该学生的账户编号加入本班")
        return obj(lookup(c, users, sid))


class Enroll(Input):
    student_id: str = Field(max_length=36)


@router.post("/classes/{key}/members")
def enroll(key: str, data: Enroll, request: Request, user=Depends(current_user)):
    with request.app.state.store.engine.begin() as c:
        class_access(c, user, key, edit=True)
        student = lookup(c, users, data.student_id)
        if student["role"] != "student":
            raise HTTPException(422, "限学生账户")
        try:
            c.execute(members.insert().values(class_id=key, student_id=data.student_id))
        except IntegrityError:
            raise HTTPException(409, "学生已经在班内")
        return obj(student)


@router.get("/classes/{key}/assignments")
def list_assignments(key: str, request: Request, user=Depends(current_user)):
    with request.app.state.store.engine.connect() as c:
        class_access(c, user, key)
        return rows(
            c,
            select(assignments)
            .where(assignments.c.class_id == key)
            .order_by(assignments.c.created_at),
        )


@router.post("/classes/{key}/assignments")
def create_assignment(
    key: str, data: Assignment, request: Request, user=Depends(current_user)
):
    with request.app.state.store.engine.begin() as c:
        class_access(c, user, key, edit=True)
        lab = lesson(data.lab_id).copy()
        if data.prompt:
            lab["question"] = data.prompt
        if data.rubric:
            if any(not value.strip() or len(value) > 1000 for value in data.rubric):
                raise HTTPException(422, "评分项长度无效")
            lab["rubric"] = data.rubric
        aid = ident()
        c.execute(
            assignments.insert().values(
                id=aid,
                class_id=key,
                title=data.title,
                mode=data.mode,
                lab_id=data.lab_id,
                snapshot=packed(lab),
            )
        )
        return obj(lookup(c, assignments, aid))


@router.get("/assignments/{key}/submissions")
def list_submissions(key: str, request: Request, user=Depends(current_user)):
    with request.app.state.store.engine.connect() as c:
        assignment = lookup(c, assignments, key)
        class_access(c, user, assignment["class_id"])
        query = (
            select(submissions, users.c.username)
            .select_from(
                submissions.join(users, submissions.c.student_id == users.c.id)
            )
            .where(submissions.c.assignment_id == key)
        )
        if user["role"] == "student":
            query = query.where(submissions.c.student_id == user["id"])
        return rows(c, query.order_by(submissions.c.created_at))


@router.post("/assignments/{key}/submissions")
def submit(key: str, data: Submission, request: Request, user=Depends(current_user)):
    if len(packed(data.evidence)) > 12000:
        raise HTTPException(422, "证据引用过长")
    with request.app.state.store.engine.begin() as c:
        assignment = lookup(c, assignments, key)
        class_access(c, user, assignment["class_id"])
        run = run_access(c, user, data.run_id)
        if run["user_id"] != user["id"] or (
            run["lab_id"],
            run["mode"],
            run["status"],
        ) != (assignment["lab_id"], assignment["mode"], "succeeded"):
            raise HTTPException(422, "只能提交本人已完成、题号与方式均匹配的运行")
        sid = ident()
        if isinstance(data.evidence, list):
            allowed = set()
            for a in c.execute(
                select(artifacts.c.id, artifacts.c.name).where(
                    artifacts.c.run_id == run["id"]
                )
            ):
                allowed.update(a)
            if set(data.evidence) - allowed:
                raise HTTPException(422, "证据编号不属于该运行")
        try:
            c.execute(
                submissions.insert().values(
                    id=sid,
                    assignment_id=key,
                    student_id=user["id"],
                    run_id=data.run_id,
                    answer=data.answer,
                    evidence=packed(data.evidence),
                )
            )
        except IntegrityError:
            raise HTTPException(409, "这份作业已有提交")
        return obj(lookup(c, submissions, sid))


@router.post("/submissions/{key}/grade")
def grade(key: str, data: Grade, request: Request, user=Depends(current_user)):
    with request.app.state.store.engine.begin() as c:
        item = lookup(c, submissions, key)
        assignment = lookup(c, assignments, item["assignment_id"])
        class_access(c, user, assignment["class_id"], edit=True)
        c.execute(
            update(submissions)
            .where(submissions.c.id == key)
            .values(score=data.score, feedback=data.feedback, graded_at=time.time())
        )
        return obj(lookup(c, submissions, key))
