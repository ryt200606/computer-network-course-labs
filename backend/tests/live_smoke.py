"""Exercise live Java HTTP and dynamic downloads, followed by an in-flight cancellation."""

import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile

from fastapi.testclient import TestClient
from backend.main import application
from backend.store import Store
from .verify import checked, wait


def main():
    with TemporaryDirectory(prefix="netlab-live-") as directory:
        folder = Path(directory)
        db = Store(folder, f"sqlite:///{(folder/'test.db').as_posix()}", "local")
        with TestClient(application(db, True)) as client:
            live = checked(
                client.post(
                    "/api/runs",
                    json={
                        "lab_id": "17",
                        "mode": "live",
                        "scenario": "http",
                        "params": {"payload_bytes": 4096},
                        "prediction": "对比超时和正常请求",
                    },
                )
            )
            active = wait(client, live["id"])
            assert active["status"] == "succeeded", (active["error"], active["result"])
            assert all(
                a.get("passed") is not False for a in active["result"]["assertions"]
            )
            prefix = "/api/runs/" + active["id"]
            manifest = checked(client.post(prefix + "/verify"))
            assert manifest["verified"]
            formats = {}
            for fmt in ("html", "docx", "pdf"):
                resp = client.get(prefix + "/report." + fmt)
                assert resp.is_success, (fmt, resp.status_code, resp.text[:200])
                data = resp.content
                if fmt == "docx":
                    with ZipFile(io.BytesIO(data)) as docx:
                        assert "word/document.xml" in docx.namelist()
                if fmt == "pdf":
                    assert data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:]
                if fmt == "html":
                    assert active["id"].encode() in data
                formats[fmt] = {
                    "size": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            cancel = checked(
                client.post(
                    "/api/runs",
                    json={"lab_id": "17", "mode": "live", "scenario": "http"},
                )
            )
            stop_at = time.monotonic() + 15
            while time.monotonic() < stop_at:
                progress = checked(client.get("/api/runs/" + cancel["id"]))
                if progress["status"] == "running":
                    break
                time.sleep(0.05)
            else:
                raise AssertionError("did not reach running")
            checked(client.post("/api/runs/" + cancel["id"] + "/cancel"))
            final = wait(client, cancel["id"])
            assert final["status"] == "cancelled"
            return {
                "live_source": active["result"].get("source"),
                "live_assertions": len(active["result"]["assertions"]),
                "artifacts_verified": len(manifest["files"]),
                "reports": formats,
                "running_cancel": final["status"],
            }


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False))
