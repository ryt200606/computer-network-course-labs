"""Start the service or worker, create accounts, maintain a portable archive, or use the API."""

import argparse
import getpass
import json
import os
from pathlib import Path
import sys
from urllib.request import Request, urlopen

from sqlalchemy.exc import IntegrityError
from .store import Store, ident, password_hash, users


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", default=8765, type=int)
    commands.add_parser("worker")
    commands.add_parser("init")
    account = commands.add_parser("user")
    account.add_argument("username")
    account.add_argument(
        "--role", required=True, choices=["teacher", "student", "admin"]
    )
    save = commands.add_parser("backup")
    save.add_argument("file", type=Path)
    save.add_argument("--include-course", action="store_true")
    load = commands.add_parser("restore")
    load.add_argument("file", type=Path)
    client = commands.add_parser("run")
    client.add_argument("lab_id")
    client.add_argument("--scenario")
    client.add_argument("--prediction", default="")
    client.add_argument("--params", default="{}")
    client.add_argument("--wait", action="store_true")
    client.add_argument("--url", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    if args.command == "serve":
        if os.environ.get("NETLAB_MODE", "local") == "local" and args.host not in {
            "localhost",
            "127.0.0.1",
            "::1",
        }:
            parser.error("local 配置只能监听回环")
        import uvicorn

        uvicorn.run(
            "backend.main:create_app", factory=True, host=args.host, port=args.port
        )
        return
    if args.command == "run":
        import time

        base = args.url.rstrip("/")
        payload = json.dumps(
            dict(
                lab_id=args.lab_id,
                mode="live" if args.scenario else "replay",
                scenario=args.scenario or "",
                params=json.loads(args.params),
                prediction=args.prediction,
            )
        ).encode()
        with urlopen(
            Request(
                base + "/api/runs",
                data=payload,
                headers={"Content-Type": "application/json"},
            ),
            timeout=15,
        ) as response:
            item = json.load(response)
        if args.wait:
            until = time.monotonic() + 1815
            while item["status"] in {"queued", "running", "cancelling"}:
                if time.monotonic() > until:
                    raise RuntimeError("等待超时")
                time.sleep(0.5)
                with urlopen(base + "/api/runs/" + item["id"], timeout=15) as response:
                    item = json.load(response)
        print(json.dumps(item, ensure_ascii=False))
        if args.wait and item["status"] != "succeeded":
            raise SystemExit(1)
        return
    db = Store()
    if args.command == "backup":
        from .maintenance import backup

        print(
            json.dumps(backup(db, args.file, args.include_course), ensure_ascii=False)
        )
    elif args.command == "restore":
        from .maintenance import restore

        print(json.dumps(restore(db, args.file), ensure_ascii=False))
    elif args.command == "worker":
        from .worker import Worker

        db.initialize()
        worker = Worker(db)
        try:
            worker.run()
        except KeyboardInterrupt:
            worker.stop.set()
    else:
        db.initialize()
        if args.command == "user":
            import re

            if not re.fullmatch(r"[\w.-]{1,64}", args.username):
                parser.error("用户名无效")
            password = getpass.getpass("密码 (至少 10 个字符)：")
            if len(password) < 10 or len(password) > 256:
                parser.error("密码长度须在 10–256 之间")
            with db.engine.begin() as conn:
                try:
                    conn.execute(
                        users.insert().values(
                            id=ident(),
                            username=args.username,
                            password_hash=password_hash(password),
                            role=args.role,
                        )
                    )
                except IntegrityError:
                    parser.error("用户名已存在")


if __name__ == "__main__":
    main()
