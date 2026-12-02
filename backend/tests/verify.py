"""Run against a fresh SQLite or disposable PostgreSQL database. Never resets a database."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from backend.main import application
from backend.maintenance import backup, restore
from backend.store import (
    Store,
    artifacts,
    events,
    ident,
    imports,
    one,
    runs,
    submissions,
    users,
    password_hash,
)
from backend.worker import Worker, claim, recover


def checked(response):
    assert response.status_code == 200, (response.status_code, response.text[:600])
    return response.json()


def wait(client, rid):
    deadline = time.monotonic() + 70
    while time.monotonic() < deadline:
        item = checked(client.get("/api/runs/" + rid))
        if item["status"] not in {"running", "queued", "cancelling"}:
            return item
        time.sleep(0.18)
    raise AssertionError("run did not finish")


def verify(folder, url):
    db = Store(folder / "class", url, "class")
    db.initialize()
    with db.engine.begin() as conn:
        assert not conn.scalar(
            select(func.count()).select_from(users)
        ), "Use a fresh database"
        for name in ("teacher1", "teacher2"):
            conn.execute(
                users.insert().values(
                    id=ident(),
                    username=name,
                    role="teacher",
                    password_hash=password_hash("example-password"),
                )
            )
    app = application(db, run_worker=False)
    with TestClient(app) as primary:

        def login(name):
            client = TestClient(app)
            checked(
                client.post(
                    "/api/login", json=dict(username=name, password="example-password")
                )
            )
            return client

        assert primary.get("/api/runs").status_code == 401
        teachers = [login(name) for name in ("teacher1", "teacher2")]
        groups = [
            checked(t.post("/api/classes", json={"name": "网络课"}))["id"]
            for t in teachers
        ]
        assignment = checked(
            teachers[0].post(
                f"/api/classes/{groups[0]}/assignments",
                json=dict(title="HTTP复核", lab_id="17", mode="replay"),
            )
        )["id"]
        for i, t in enumerate(teachers):
            checked(
                t.post(
                    f"/api/classes/{groups[i]}/students",
                    json=dict(username=f"s{i}", password="example-password"),
                )
            )
        a, b = login("s0"), login("s1")
        assert b.get(f"/api/classes/{groups[0]}/assignments").status_code == 404
        assert a.post("/api/classes", json={"name": "x"}).status_code == 403
        assert (
            a.post(
                "/api/runs",
                json={"lab_id": "17"},
                headers={"Origin": "https://different.invalid"},
            ).status_code
            == 403
        )
        assert (
            a.post(
                "/api/runs",
                json=dict(
                    lab_id="17",
                    mode="live",
                    scenario="http",
                    params={"url": "forbidden"},
                ),
            ).status_code
            == 422
        )
        request = dict(
            lab_id="17",
            mode="replay",
            idempotency_key="once",
            prediction="private prediction",
        )
        with ThreadPoolExecutor(6) as pool:
            ids = set(
                pool.map(
                    lambda _: checked(a.post("/api/runs", json=request))["id"], range(6)
                )
            )
        assert len(ids) == 1
        rid = next(iter(ids))
        assert (
            a.post("/api/runs", json={**request, "prediction": "different"}).status_code
            == 409
        )
        assert b.get(f"/api/runs/{rid}").status_code == 404
        cancelled = checked(a.post("/api/runs", json=dict(lab_id="01")))["id"]
        assert checked(a.post(f"/api/runs/{cancelled}/cancel"))["status"] == "cancelled"
        first = claim(db)
        assert first["id"] == rid
        with db.engine.begin() as c:
            c.execute(
                update(runs).where(runs.c.id == rid).values(lease=time.time() - 1)
            )
        recover(db)
        assert checked(a.get("/api/runs/" + rid))["status"] == "queued"
        workers = [Worker(db), Worker(db)]
        for w in workers:
            w.thread.start()
        try:
            final = wait(a, rid)
            assert final["status"] == "succeeded" and final["attempt"] == 2, (
                final["status"],
                final["error"],
            )
            trace = checked(a.get(f"/api/runs/{rid}/events"))
            assert sum(e["kind"] == "interrupted" for e in trace) == 1
            files = checked(a.get(f"/api/runs/{rid}/artifacts"))
            assert files
            one_file = files[0]
            path = f"/api/runs/{rid}/artifacts/{one_file['id']}"
            data = a.get(path)
            assert (
                data.is_success
                and hashlib.sha256(data.content).hexdigest() == one_file["hash"]
            )
            assert b.get(path).status_code == teachers[0].get(path).status_code == 404
            ref = checked(
                a.post(
                    f"/api/assignments/{assignment}/submissions",
                    json={
                        "run_id": rid,
                        "answer": "private answer",
                        "evidence": [one_file["id"]],
                    },
                )
            )["id"]
            assert (
                teachers[0].get(path).status_code == 200
                and teachers[1].get(path).status_code == 404
            )
            assert b.get(f"/api/submissions/{ref}/export").status_code == 404
            assert (
                b.post(f"/api/submissions/{ref}/grade", json={"score": 90}).status_code
                == 404
            )
            checked(
                teachers[0].post(
                    f"/api/submissions/{ref}/grade",
                    json={"score": 88, "feedback": "原教师批注"},
                )
            )
            package = a.get(f"/api/submissions/{ref}/export")
            assert package.is_success
            imported = checked(
                teachers[1].post(
                    "/api/imports",
                    content=package.content,
                    headers={"Content-Type": "application/zip"},
                )
            )
            assert (
                imported["snapshot"]["answer"] == "private answer"
                and imported["snapshot"]["source_grade"]["score"] == 88
            )
            checked(
                teachers[1].post(
                    f"/api/imports/{imported['id']}/grade",
                    json={"score": 93, "feedback": "本机意见"},
                )
            )
            assert teachers[0].get(f"/api/imports/{imported['id']}").status_code == 404
            assert a.post("/api/imports", content=package.content).status_code == 403
            public = a.get(f"/api/runs/{rid}/share")
            with ZipFile(io.BytesIO(public.content)) as z:
                assert set(z.namelist()) == {"index.html", "summary.json"}
                assert all(b"private" not in z.read(name) for name in z.namelist())
            assert (
                teachers[1].post("/api/imports", content=public.content).status_code
                == 422
            )
            leaf = db.blob(one_file["hash"])
            old = leaf.read_bytes()
            leaf.write_bytes(b"changed")
            try:
                assert (
                    a.get(path).status_code
                    == a.get(f"/api/runs/{rid}/share").status_code
                    == 409
                )
                try:
                    backup(db, folder / "corrupt.zip")
                except ValueError:
                    pass
                else:
                    raise AssertionError("corrupt backup accepted")
            finally:
                leaf.write_bytes(old)
            saved = backup(db, folder / "backup.zip")
            recovered = Store(
                folder / "restored",
                f"sqlite:///{(folder/'restore.sqlite').as_posix()}",
                "class",
            )
            restored = restore(recovered, folder / "backup.zip")
            assert saved["artifacts"] == restored["artifacts"] and restored["runs"] == 2
            with recovered.engine.connect() as c:
                assert (
                    one(c, select(submissions))["score"] == 88
                    and one(c, select(imports))["score"] == 93
                )
                for artifact in c.execute(select(artifacts)).mappings():
                    assert (
                        hashlib.sha256(
                            recovered.blob(artifact["sha256"]).read_bytes()
                        ).hexdigest()
                        == artifact["sha256"]
                    )
            recovered.engine.dispose()
            try:
                restore(db, folder / "backup.zip")
            except ValueError:
                pass
            else:
                raise AssertionError("nonempty destination accepted")
        finally:
            for w in workers:
                w.stop.set()
            for w in workers:
                w.thread.join(timeout=20)
        for c in [*teachers, a, b]:
            c.close()
    db.engine.dispose()
    local = Store(
        folder / "local", f"sqlite:///{(folder/'local.sqlite').as_posix()}", "local"
    )
    with TestClient(application(local, False)) as c:
        assert (
            checked(c.get("/api/me"))["role"] == "teacher"
            and len(checked(c.get("/api/labs"))) == 19
        )
        assert c.get("/api/me", headers={"host": "foreign.invalid"}).status_code == 403
        assert (
            c.post(
                "/api/login", json={"username": "local", "password": "anything"}
            ).status_code
            == 401
        )
    return {
        "database": db.engine.dialect.name,
        "multi_worker": 2,
        "concurrent_identical_posts": 6,
        "fenced_attempts": 2,
        "evidence_files": len(files),
        "public_summary": "verified",
        "portable_grading": "88→93, independent",
        "backup_restore": "verified",
        "cross_class": "verified",
    }


if __name__ == "__main__":
    with TemporaryDirectory(prefix="netlab-backend-qa-") as temp:
        folder = Path(temp)
        url = (
            os.environ.get("NETLAB_TEST_DATABASE_URL")
            or f"sqlite:///{(folder/'test.sqlite').as_posix()}"
        )
        print(json.dumps(verify(folder, url), ensure_ascii=False))
