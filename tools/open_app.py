"""Start the browser only after the course service is ready."""

import json
import os
from pathlib import Path
import socket
import sys
import threading
import time
from urllib.request import urlopen
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def healthy(url):
    try:
        with urlopen(url + "/api/health", timeout=0.6) as r:
            data = json.load(r)
        return (
            data.get("ok") is True
            and data.get("database") in {"sqlite", "postgresql"}
            and data.get("mode") in {"local", "class"}
        )
    except (OSError, ValueError):
        return False


def main():
    import uvicorn
    from backend.main import create_app

    os.chdir(ROOT)
    port = int(os.environ.get("NETLAB_PORT", "8765"))
    addr = f"http://127.0.0.1:{port}"

    def open_page():
        if not os.environ.get("NETLAB_NO_BROWSER"):
            webbrowser.open(addr)

    if healthy(addr):
        open_page()
        print(addr)
        return

    def on_ready():
        for _ in range(60):
            if healthy(addr):
                open_page()
                return
            time.sleep(0.25)

    threading.Thread(target=on_ready, daemon=True).start()
    print(f"课程工作台 {addr}，按 Ctrl+C 结束本次服务。", flush=True)
    uvicorn.run(create_app(), host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
