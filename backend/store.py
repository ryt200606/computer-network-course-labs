"""Schema and shared persistence helpers for SQLite and PostgreSQL."""

import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import secrets
import time
import uuid

from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    select,
)
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
schema = MetaData()


def ident():
    return str(uuid.uuid4())


def pk():
    return Column("id", String(36), primary_key=True)


def ref(name, target):
    return Column(name, String(36), ForeignKey(f"{target}.id"), nullable=False)


def string(name):
    return Column(name, Text, nullable=False)


def timestamp(name="created_at"):
    return Column(name, Float, nullable=False, default=time.time)


users = Table(
    "users",
    schema,
    pk(),
    Column("username", String(64), unique=True, nullable=False),
    string("role"),
    string("password_hash"),
)
sessions = Table(
    "sessions",
    schema,
    Column("token", String(64), primary_key=True),
    ref("user_id", "users"),
    timestamp("expires_at"),
)
classes = Table(
    "classes", schema, pk(), string("name"), ref("teacher_id", "users"), timestamp()
)
members = Table(
    "members",
    schema,
    ref("class_id", "classes"),
    ref("student_id", "users"),
    UniqueConstraint("class_id", "student_id"),
)
assignments = Table(
    "assignments",
    schema,
    pk(),
    ref("class_id", "classes"),
    string("title"),
    string("lab_id"),
    string("mode"),
    string("snapshot"),
    timestamp(),
)
runs = Table(
    "runs",
    schema,
    pk(),
    ref("user_id", "users"),
    string("lab_id"),
    string("mode"),
    string("scenario"),
    string("params"),
    string("prediction"),
    string("snapshot"),
    Column("idempotency_key", String(128)),
    string("status"),
    timestamp(),
    Column("started_at", Float),
    Column("finished_at", Float),
    Column("lease", Float),
    Column("attempt", Integer, nullable=False, default=0),
    Column("result", Text),
    Column("error", Text),
    UniqueConstraint("user_id", "idempotency_key"),
)
events = Table(
    "events",
    schema,
    pk(),
    ref("run_id", "runs"),
    string("kind"),
    string("message"),
    timestamp(),
)
event_order = Index(
    "ix_events_run_order", events.c.run_id, events.c.created_at, events.c.id
)
artifacts = Table(
    "artifacts",
    schema,
    pk(),
    ref("run_id", "runs"),
    string("name"),
    Column("sha256", String(64), nullable=False),
    Column("size", Integer, nullable=False),
    UniqueConstraint("run_id", "name"),
)
submissions = Table(
    "submissions",
    schema,
    pk(),
    ref("assignment_id", "assignments"),
    ref("student_id", "users"),
    ref("run_id", "runs"),
    string("answer"),
    string("evidence"),
    timestamp(),
    Column("score", Integer),
    Column("feedback", Text),
    Column("graded_at", Float),
    UniqueConstraint("assignment_id", "student_id"),
)


imports = Table(
    "offline_imports",
    schema,
    pk(),
    ref("reviewer_id", "users"),
    Column("sha256", String(64), nullable=False),
    string("snapshot"),
    timestamp(),
    Column("score", Integer),
    Column("feedback", Text),
    Column("graded_at", Float),
    UniqueConstraint("reviewer_id", "sha256"),
)


def packed(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
        allow_nan=False,
    )


def obj(row):
    data = dict(row)
    for key in ("snapshot", "params", "result", "evidence"):
        if data.get(key) is not None:
            data[key] = json.loads(data[key])
    data.pop("lease", None)
    data.pop("password_hash", None)
    if "sha256" in data:
        data["hash"] = data["sha256"]
    return data


def one(conn, sql):
    return conn.execute(sql).mappings().first()


def rows(conn, sql):
    return [obj(row) for row in conn.execute(sql).mappings()]


def password_hash(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return salt.hex() + "." + digest.hex()


def verify_password(password, hashed):
    if "." not in hashed:
        return False
    salt, digest = hashed.split(".", 1)
    actual = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1, dklen=32
    )
    return hmac.compare_digest(actual.hex(), digest)


def file_hash(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def add_event(conn, run_id, kind, message):
    # All callers hold the corresponding run row's write lock until this event commits.
    # Keep new entries after delivered cursors even when the host clock moves backward.
    last = conn.scalar(
        select(events.c.created_at)
        .where(events.c.run_id == run_id)
        .order_by(events.c.created_at.desc())
        .limit(1)
    )
    stamp = time.time()
    if last is not None and stamp <= last:
        stamp = math.nextafter(last, math.inf)
    conn.execute(
        events.insert().values(
            id=ident(), run_id=run_id, kind=kind, message=message, created_at=stamp
        )
    )


class Store:
    def __init__(self, home=None, db_url=None, mode=None):
        self.home = Path(
            home or os.environ.get("NETLAB_HOME", ROOT / "runtime")
        ).resolve()
        self.home.mkdir(parents=True, exist_ok=True)
        self.mode = mode or os.environ.get("NETLAB_MODE", "local")
        if self.mode not in {"local", "class"}:
            raise ValueError("NETLAB_MODE 必须为 local 或 class")
        url = make_url(
            db_url
            or os.environ.get("NETLAB_DATABASE_URL")
            or f"sqlite:///{(self.home / 'lab.sqlite3').as_posix()}"
        )
        if url.drivername == "postgresql":
            url = url.set(drivername="postgresql+psycopg")
        self.engine = create_engine(url, pool_pre_ping=True)
        if self.engine.dialect.name == "sqlite":

            @event.listens_for(self.engine, "connect")
            def configure(dbapi, _):
                dbapi.execute("PRAGMA foreign_keys=ON")
                dbapi.execute("PRAGMA busy_timeout=15000")
                dbapi.execute("PRAGMA journal_mode=WAL")

    def initialize(self, local=True):
        schema.create_all(self.engine)
        event_order.create(self.engine, checkfirst=True)
        if self.mode == "local" and local:
            with self.engine.begin() as c:
                if (
                    one(c, select(users.c.id).where(users.c.username == "local"))
                    is None
                ):
                    # Always disabled for password login, including after deployment migration.
                    c.execute(
                        users.insert().values(
                            id=ident(),
                            username="local",
                            role="teacher",
                            password_hash="disabled",
                        )
                    )

    def blob(self, digest):
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("invalid SHA-256")
        return self.home / "blobs" / digest[:2] / digest

    def publish(self, path):
        digest = file_hash(path)
        destination = self.blob(digest)
        destination.parent.mkdir(exist_ok=True, parents=True)
        if not destination.exists():
            import shutil

            stage = destination.with_name(ident() + ".partial")
            try:
                shutil.copyfile(path, stage)
                if file_hash(stage) != digest:
                    raise ValueError("artifact changed during publication")
                os.replace(stage, destination)
            finally:
                stage.unlink(missing_ok=True)
        if file_hash(destination) != digest:
            raise ValueError("证据内容与 SHA-256 不符")
        return digest
