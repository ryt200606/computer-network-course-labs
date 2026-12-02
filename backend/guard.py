"""Start trusted adapter only after the worker has installed its process guard."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def main():
    # A crashed worker cannot race an unguarded adapter startup.
    deadline = time.monotonic() + 10
    marker = Path("worker.ready")
    while not marker.is_file():
        if time.monotonic() > deadline:
            return 70
        time.sleep(0.02)
    parent = int(marker.read_text(encoding="ascii"))
    child = subprocess.Popen([sys.executable, "-m", *sys.argv[1:]])
    while child.poll() is None:
        if os.name != "nt" and os.getppid() != parent:
            Path("cancel.request").touch()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            # This guard is the leader of a new session created by the original worker.
            os.killpg(os.getpgrp(), signal.SIGKILL)
        time.sleep(0.1)
    return child.returncode


if __name__ == "__main__":
    raise SystemExit(main())
