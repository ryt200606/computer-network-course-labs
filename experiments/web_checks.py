"""Exercise the same raw HTTP requests against each native server process."""

import argparse
import hashlib
from pathlib import Path
import platform
import socket
import subprocess
import sys
import time


def request(port, wire):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.sendall(wire)
        connection.shutdown(socket.SHUT_WR)
        with connection.makefile("rb") as response:
            head, body = response.read().split(b"\r\n\r\n", 1)
    status, *fields = head.decode("ascii").split("\r\n")
    headers = dict(field.split(": ", 1) for field in fields)
    return status, headers, body


def verify(port, source):
    target = f"127.0.0.1:{port}"
    host = f"Host: {target}\r\n".encode("ascii")
    sample = source.read_bytes()
    print(f"client={platform.system()} Python {platform.python_version()} target={target}")
    print(f"server_sha256={hashlib.sha256(sample).hexdigest()}")
    cases = [
        ("GET root", b"GET / HTTP/1.1\r\n" + host + b"\r\n", "HTTP/1.1 200"),
        ("GET missing", b"GET /missing HTTP/1.1\r\n" + host + b"\r\n", "HTTP/1.1 404"),
        ("HEAD root", b"HEAD / HTTP/1.1\r\n" + host + b"\r\n", "HTTP/1.1 200"),
        ("POST rejected", b"POST / HTTP/1.1\r\n" + host + b"Content-Length: 0\r\n\r\n", "HTTP/1.1 405"),
        ("Bad request line", b"BAD\r\n\r\n", "HTTP/1.1 400"),
        ("Host missing", b"GET / HTTP/1.1\r\n\r\n", "HTTP/1.1 400"),
        ("Host repeated", b"GET / HTTP/1.1\r\n" + host + host + b"\r\n", "HTTP/1.1 400"),
        ("Host invalid", b"GET / HTTP/1.1\r\nHost: a b\r\n\r\n", "HTTP/1.1 400"),
        ("Malformed field", b"GET / HTTP/1.1\r\n" + host + b"Malformed Field\r\n\r\n", "HTTP/1.1 400"),
        ("Invalid method token", b"GE(T / HTTP/1.1\r\n" + host + b"\r\n", "HTTP/1.1 400"),
        ("Unknown method", b"NOPE / HTTP/1.1\r\n" + host + b"\r\n", "HTTP/1.1 501"),
        ("HTTP/1.0 without Host", b"GET / HTTP/1.0\r\n\r\n", "HTTP/1.0 200"),
        ("Unsupported version", b"GET / HTTP/9.9\r\n" + host + b"\r\n", "HTTP/1.1 505"),
    ]
    get_size = None
    for label, wire, expected in cases:
        status, headers, body = request(port, wire)
        length = int(headers["Content-Length"])
        assert status.startswith(expected + " "), (label, status)
        assert headers["X-Lab-Platform"] == platform.system(), (label, headers)
        assert headers["Connection"] == "close"
        if label == "GET root":
            get_size = length
            assert "Python Web 服务器实验" in body.decode("utf-8")
        if label == "HEAD root":
            assert not body and length == get_size, (label, length, get_size)
        else:
            assert length == len(body), (label, length, len(body))
        if label == "POST rejected":
            assert headers["Allow"] == "GET, HEAD"
        print(f"PASS {label:23s} {status}  Content-Length={length}  received={len(body)}")
    print(f"PASS {len(cases)}/{len(cases)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--server-log", type=Path)
    args = parser.parse_args()
    source = Path(__file__).with_name("web_server.py")
    if args.server_log is None:
        verify(args.port, source)
        return

    with args.server_log.open("w", encoding="utf-8") as log:
        server = subprocess.Popen([sys.executable, "-X", "utf8", "-u", str(source), "--port", str(args.port)],
                                  stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(30):
                if server.poll() is not None:
                    raise RuntimeError(f"Server exited; inspect {args.server_log}")
                if "listening on" in args.server_log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.1)
            else:
                raise TimeoutError("Server startup deadline exceeded")
            verify(args.port, source)
        finally:
            server.terminate()
            server.wait(timeout=5)


if __name__ == "__main__":
    main()
