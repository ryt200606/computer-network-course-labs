"""Check the real limited-duration task and cooperative Linux-topology cancellation."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from fastapi.testclient import TestClient

from backend.main import application
from backend.store import Store
from .verify import checked, wait


def main():
    with TemporaryDirectory(prefix="netlab-limits-") as directory:
        folder = Path(directory)
        db = Store(folder, f"sqlite:///{(folder/'limits.db').as_posix()}", "local")
        with TestClient(application(db, True)) as client:
            os.environ["NETLAB_RUN_TIMEOUT"] = "1"
            try:
                rid = checked(
                    client.post(
                        "/api/runs",
                        json={"lab_id": "17", "mode": "live", "scenario": "http"},
                    )
                )["id"]
                final = wait(client, rid)
                assert (
                    final["status"] == "failed" and "时间上限" in final["error"]
                ), final["error"]
            finally:
                os.environ.pop("NETLAB_RUN_TIMEOUT", None)
            rid = checked(
                client.post(
                    "/api/runs",
                    json={
                        "lab_id": "17",
                        "mode": "live",
                        "scenario": "shaping",
                        "params": {"pairs": 1},
                    },
                )
            )["id"]
            attempt = folder / "attempts" / rid / "1" / "output"
            deadline = time.monotonic() + 40
            while not (attempt / "environment.json").exists():
                if time.monotonic() > deadline:
                    raise AssertionError("isolated topology did not start")
                time.sleep(0.1)
            # The runner has now completed privileged preflight and installed its watcher.
            time.sleep(0.45)
            start = time.monotonic()
            checked(client.post("/api/runs/" + rid + "/cancel"))
            final = wait(client, rid)
            assert final["status"] == "cancelled"
            files = checked(client.get("/api/runs/" + rid + "/artifacts"))
            cleanup = next(x for x in files if x["name"] == "cleanup.json")
            evidence = checked(
                client.get("/api/runs/" + rid + "/artifacts/" + cleanup["id"])
            )
            assert evidence["namespaces_removed"]
            return {
                "http_timeout_seconds": 1,
                "http_state": "failed",
                "topology_state": "cancelled",
                "cancel_through_cleanup_seconds": round(time.monotonic() - start, 3),
                "wsl_namespaces_removed": True,
                "cleanup_sha256": cleanup["sha256"],
            }


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False))
