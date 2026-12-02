"""Verify full and incremental timeline reads without starting a worker."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import update

from backend.main import application
from backend.store import Store, add_event, events


def main():
    with TemporaryDirectory() as directory:
        home = Path(directory)
        db = Store(home, f"sqlite:///{(home/'cursor.db').as_posix()}", "local")
        with TestClient(application(db, False)) as client:
            rid = client.post("/api/runs", json={"lab_id": "01"}).json()["id"]
            other = client.post("/api/runs", json={"lab_id": "02"}).json()["id"]
            path = f"/api/runs/{rid}/events"
            first = client.get(path).json()[0]
            assert client.get(path, params={"after": first["id"]}).json() == []
            other_id = client.get(f"/api/runs/{other}/events").json()[0]["id"]
            for bad in (other_id, "00000000-0000-4000-8000-000000000099", "invalid"):
                assert client.get(path, params={"after": bad}).status_code == 422
            # Historical databases can contain equal timestamps; UUID provides the stable tie-break.
            ids = ["00000000-0000-4000-8000-00000000000" + i for i in "12"]
            with db.engine.begin() as conn:
                for eid in reversed(ids):
                    conn.execute(
                        events.insert().values(
                            id=eid,
                            run_id=rid,
                            kind="step",
                            message="历史事件",
                            created_at=first["created_at"] + 1,
                        )
                    )
            assert [
                e["id"] for e in client.get(path, params={"after": first["id"]}).json()
            ] == ids
            assert [
                e["id"] for e in client.get(path, params={"after": ids[0]}).json()
            ] == ids[1:]
            with db.engine.begin() as conn, patch(
                "backend.store.time.time", return_value=1.0
            ):
                add_event(conn, rid, "new", "新事件")
            result = client.get(path, params={"after": ids[-1]}).json()
            assert [e["kind"] for e in result] == ["new"]
            assert len(client.get(path).json()) == 4
            assert client.get(path, params={"after": result[-1]["id"]}).json() == []
    print(
        "event cursor passed: full, incremental, empty, foreign, malformed, tied timestamps, clock rollback"
    )


if __name__ == "__main__":
    main()
