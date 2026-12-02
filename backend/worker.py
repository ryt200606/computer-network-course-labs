"""Claim finite, predefined experiments and publish immutable evidence."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from sqlalchemy import select, update

from .store import ROOT, add_event, artifacts, ident, obj, one, packed, runs

# Scenario inputs contain small numeric teaching controls only.
SCENARIOS = {
    "dns": ({"12"}, "network.live", {}),
    "netpath": (set(f"{n:02d}" for n in range(5, 13)), "network.live", {}),
    "shaping": (
        {"17"},
        "network.live",
        {"pairs": (1, 10), "low_mbps": (5, 100), "high_mbps": (6, 100)},
    ),
    "mail": ({"14"}, "experiments.live", {"count": (2, 8)}),
    "web": ({"15"}, "experiments.live", {"workers": (2, 8)}),
    "multicast": ({"16"}, "experiments.live", {"count": (3, 40)}),
    "http": (
        {"17"},
        "experiments.live",
        {"payload_bytes": (64, 1048576), "header_delay_ms": (50, 2000)},
    ),
    "iris": ({"18"}, "experiments.live", {"k": (1, 15)}),
    "wifi": ({"19"}, "experiments.live", {"count": (3, 30)}),
}
TOPOLOGY_SCENARIOS = frozenset(
    name for name, (_, module, _) in SCENARIOS.items() if module == "network.live"
)
ACTIVE = ("queued", "running", "cancelling")
LEASE = 15


def validate_input(lab_id, mode, scenario, params):
    if mode == "replay" and scenario in ("", "replay") and not params:
        return "replay"
    if mode != "live" or scenario not in SCENARIOS:
        raise ValueError("场景与执行方式不匹配")
    labs, _, fields = SCENARIOS[scenario]
    if lab_id not in labs:
        raise ValueError("该题未绑定此现场场景")
    for key, value in params.items():
        bounds = fields.get(key)
        if (
            bounds is None
            or type(value) is not int
            or not bounds[0] <= value <= bounds[1]
        ):
            raise ValueError("场景参数不在允许范围")
    if scenario == "shaping" and params.get("high_mbps", 20) <= params.get(
        "low_mbps", 10
    ):
        raise ValueError("高带宽必须大于低带宽")
    return scenario


def recover(store):
    """Expired attempts cannot publish. Retry once under a new fenced attempt."""
    now = time.time()
    with store.engine.begin() as conn:
        stale = conn.execute(
            select(runs.c.id, runs.c.status, runs.c.attempt).where(
                runs.c.status.in_(("running", "cancelling")), runs.c.lease < now
            )
        ).all()
        for rid, status, attempt in stale:
            state = (
                "cancelled"
                if status == "cancelling"
                else ("queued" if attempt < 2 else "failed")
            )
            changed = conn.execute(
                update(runs)
                .where(
                    runs.c.id == rid,
                    runs.c.lease < now,
                    runs.c.status == status,
                    runs.c.attempt == attempt,
                )
                .values(
                    status=state,
                    lease=None,
                    error="执行器中断",
                    finished_at=None if state == "queued" else now,
                )
            )
            if changed.rowcount:
                add_event(
                    conn,
                    rid,
                    "interrupted",
                    f"第 {attempt} 次执行租约过期，状态 {state}",
                )


def claim(store):
    recover(store)
    with store.engine.begin() as conn:
        query = (
            select(runs.c.id)
            .where(runs.c.status == "queued")
            .order_by(runs.c.created_at)
            .limit(1)
        )
        profile = os.environ.get(
            "NETLAB_EXECUTOR", "all" if store.mode == "local" else "general"
        )
        if profile not in {"general", "topology", "all"}:
            raise ValueError("NETLAB_EXECUTOR 必须为 general、topology 或 all")
        if profile == "general":
            query = query.where(~runs.c.scenario.in_(TOPOLOGY_SCENARIOS))
        elif profile == "topology":
            query = query.where(runs.c.scenario.in_(TOPOLOGY_SCENARIOS))
        if store.engine.dialect.name == "postgresql":
            query = query.with_for_update(skip_locked=True)
        result = one(conn, query)
        if not result:
            return None
        rid = result["id"]
        changed = conn.execute(
            update(runs)
            .where(runs.c.id == rid, runs.c.status == "queued")
            .values(
                status="running",
                attempt=runs.c.attempt + 1,
                started_at=time.time(),
                lease=time.time() + LEASE,
                error=None,
            )
        )
        if not changed.rowcount:
            return None
        row = obj(one(conn, select(runs).where(runs.c.id == rid)))
        add_event(conn, rid, "running", f"开始第 {row['attempt']} 次执行")
        return row


class Child:
    """Windows uses a kill-on-close job. POSIX children get a dedicated process group."""

    def __init__(self, args, env, directory):
        self.job = None
        self.proc = subprocess.Popen(
            args,
            shell=False,
            cwd=directory,
            env=env,
            start_new_session=os.name != "nt",
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            kernel.CreateJobObjectW.restype = wintypes.HANDLE
            kernel.SetInformationJobObject.argtypes = [
                wintypes.HANDLE,
                ctypes.c_int,
                ctypes.c_void_p,
                wintypes.DWORD,
            ]
            kernel.AssignProcessToJobObject.argtypes = [
                wintypes.HANDLE,
                wintypes.HANDLE,
            ]
            kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            job = kernel.CreateJobObjectW(None, None)
            # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, BasicLimitInformation.LimitFlags offset 16.
            limits = ctypes.create_string_buffer(
                144 if ctypes.sizeof(ctypes.c_void_p) == 8 else 112
            )
            ctypes.c_uint32.from_buffer(limits, 16).value = 0x2000
            if (
                not job
                or not kernel.SetInformationJobObject(job, 9, limits, len(limits))
                or not kernel.AssignProcessToJobObject(job, int(self.proc._handle))
            ):
                error = ctypes.get_last_error()
                if job:
                    kernel.CloseHandle(job)
                self.proc.kill()
                self.proc.wait(timeout=5)
                raise OSError(error, "无法建立独立执行进程组")
            self.job = kernel, job

    def close(self):
        if self.job:
            kernel, handle = self.job
            kernel.CloseHandle(handle)
            self.job = None
        elif os.name != "nt":
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if self.proc.poll() is None:
            self.proc.wait(timeout=5)


def heartbeat(store, row):
    with store.engine.begin() as conn:
        renewed = conn.execute(
            update(runs)
            .where(
                runs.c.id == row["id"],
                runs.c.status == "running",
                runs.c.attempt == row["attempt"],
            )
            .values(lease=time.time() + LEASE)
        )
        return bool(renewed.rowcount)


def finish(store, row, state, result=None, error=None, files=()):
    with store.engine.begin() as conn:
        changed = conn.execute(
            update(runs)
            .where(
                runs.c.id == row["id"],
                runs.c.status == "running",
                runs.c.attempt == row["attempt"],
            )
            .values(
                status=state,
                result=packed(result) if result is not None else None,
                error=error,
                finished_at=time.time(),
                lease=None,
            )
        )
        if changed.rowcount:
            if files:
                conn.execute(artifacts.insert(), files)
            add_event(conn, row["id"], state, error or "执行结果已归档")
        else:
            ended = conn.execute(
                update(runs)
                .where(
                    runs.c.id == row["id"],
                    runs.c.status == "cancelling",
                    runs.c.attempt == row["attempt"],
                )
                .values(status="cancelled", finished_at=time.time(), lease=None)
            )
            if ended.rowcount:
                if state == "cancelled" and files:
                    conn.execute(artifacts.insert(), files)
                add_event(conn, row["id"], "cancelled", "执行已取消")


def execute(store, row, stopped):
    work = store.home / "attempts" / row["id"] / str(row["attempt"])
    work.mkdir(parents=True, exist_ok=False)
    output = work / "output"
    output.mkdir()
    if row["mode"] == "replay":
        args = [
            sys.executable,
            "-m",
            "backend.replay_child",
            row["lab_id"],
            str(output),
        ]
    else:
        module = SCENARIOS[row["scenario"]][1]
        args = [
            sys.executable,
            "-m",
            module,
            row["scenario"],
            str(output),
            packed(row["params"]),
        ]
    # Credentials and session settings are deliberately absent from child environments.
    allowed = {
        "PATH",
        "TEMP",
        "TMP",
        "TMPDIR",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "HOME",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "JAVA_HOME",
        "WSLENV",
        "LANG",
        "NETLAB_ARCHIVE",
        "NETLAB_IRIS_APP",
        "NETLAB_IRIS_PYTHON",
        "NETLAB_WSL_DISTRO",
        "NETLAB_NS3",
        "NETLAB_NS3_ROOT",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROGRAMDATA",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    env.update(PYTHONPATH=str(ROOT), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    if (store.home / "course.zip").is_file():
        env["NETLAB_ARCHIVE"] = str(store.home / "course.zip")
    timeout = max(1, min(1800, int(os.environ.get("NETLAB_RUN_TIMEOUT", "600"))))
    process = Child([sys.executable, "-m", "backend.guard", *args[2:]], env, work)
    stage = work / "worker.ready.tmp"
    stage.write_text(str(os.getpid()), encoding="ascii")
    os.replace(stage, work / "worker.ready")
    interrupted = None
    deadline = time.monotonic() + timeout
    try:
        while process.proc.poll() is None:
            if stopped.is_set():
                interrupted = "stopped"
                break
            if not heartbeat(store, row):
                interrupted = "cancelled"
                break
            if time.monotonic() >= deadline:
                interrupted = "timeout"
                break
            stopped.wait(0.4)
        code = process.proc.returncode
    finally:
        if process.proc.poll() is None and row["scenario"] in TOPOLOGY_SCENARIOS:
            (work / "cancel.request").touch()
            try:
                process.proc.wait(timeout=12)
            except subprocess.TimeoutExpired:
                pass
        process.close()
    if interrupted:
        if interrupted == "stopped":
            return  # lease recovery will preserve this attempt and retry under a new number
        files = []
        cleanup = output / "cleanup.json"
        if (
            cleanup.is_file()
            and not cleanup.is_symlink()
            and cleanup.stat().st_size < 65536
        ):
            files.append(
                dict(
                    id=ident(),
                    run_id=row["id"],
                    name="cleanup.json",
                    sha256=store.publish(cleanup),
                    size=cleanup.stat().st_size,
                )
            )
        finish(
            store,
            row,
            "failed" if interrupted == "timeout" else "cancelled",
            error="执行达到时间上限" if interrupted == "timeout" else None,
            files=files,
        )
        return
    target = output / "result.json"
    if not target.is_file() or target.stat().st_size > 16 * 1024 * 1024:
        finish(store, row, "failed", error=f"执行器退出 {code}，缺少可读结果")
        return
    result = json.loads(target.read_text(encoding="utf-8-sig"))
    if not isinstance(result, dict):
        raise ValueError("执行器结果格式错误")
    outcome = result.get("status", result.get("verdict", ""))
    if code in (3, 77) or str(outcome).lower() in {
        "blocked",
        "unavailable",
        "skipped",
        "missing_dependency",
    }:
        status = "blocked"
    elif (
        code
        or str(outcome).lower() in {"failed", "error", "fail"}
        or result.get("passed") is False
    ):
        status = "failed"
    else:
        status = "succeeded"
    files = []
    total = 0
    for path in sorted(output.rglob("*")):
        if path.is_symlink() or not path.resolve().is_relative_to(output):
            raise ValueError("执行产物包含外部链接")
        if not path.is_file():
            continue
        size = path.stat().st_size
        total += size
        if total > 256 * 1024**2 or len(files) >= 1024:
            raise ValueError("单次证据超出归档配额")
        files.append(
            dict(
                id=ident(),
                run_id=row["id"],
                name=path.relative_to(output).as_posix(),
                sha256=store.publish(path),
                size=size,
            )
        )
        if len(files) % 10 == 0 and not heartbeat(store, row):
            finish(store, row, "cancelled")
            return
    error = (
        str(
            result.get("reason")
            or result.get("error")
            or f"执行器报告 {outcome or code}"
        )[:500]
        if status != "succeeded"
        else None
    )
    finish(store, row, status, result, error, files)


class Worker:
    def __init__(self, store):
        self.store = store
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        import logging

        while not self.stop.is_set():
            try:
                row = claim(self.store)
                if row:
                    try:
                        execute(self.store, row, self.stop)
                    except Exception as exc:
                        logging.exception("run failed: %s", row["id"])
                        finish(
                            self.store,
                            row,
                            "failed",
                            error=f"执行失败 ({type(exc).__name__})",
                        )
                    continue
            except Exception:
                logging.exception("worker polling failure")
            self.stop.wait(0.4)
