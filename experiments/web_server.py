"""A small HTTP/1.1 server for the Windows and Linux lab."""

import argparse
import platform
import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import BoundedSemaphore
from datetime import datetime
from urllib.parse import urlsplit


HOST = "127.0.0.1"
MAX_HEADER_BYTES = 8192
TOKEN = re.compile(rb"[!#$%&'*+\-.^_`|~0-9A-Za-z]+")
HOST_VALUE = re.compile(rb"(?:[A-Za-z0-9._~-]+|\[[0-9A-Fa-f:.]+\])(?::[0-9]+)?")
KNOWN_METHODS = {"GET", "HEAD", "POST", "PUT", "DELETE", "CONNECT", "OPTIONS", "TRACE", "PATCH"}


class UnsupportedVersion(ValueError):
    pass


def receive_request(connection):
    header = bytearray()
    deadline = time.monotonic() + connection.gettimeout()
    while b"\r\n\r\n" not in header and len(header) < MAX_HEADER_BYTES:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("request header deadline exceeded")
        connection.settimeout(remaining)
        chunk = connection.recv(min(1024, MAX_HEADER_BYTES - len(header)))
        if not chunk:
            break
        header.extend(chunk)
    if b"\r\n\r\n" not in header:
        raise ValueError("incomplete or oversized HTTP headers")
    head = header.split(b"\r\n\r\n", 1)[0]
    request_line, *fields = head.split(b"\r\n")
    method, target, version = request_line.split(b" ")
    if not TOKEN.fullmatch(method) or not target or any(c <= 32 or c >= 127 for c in target):
        raise ValueError("invalid request line")
    if version not in (b"HTTP/1.0", b"HTTP/1.1"):
        if re.fullmatch(rb"HTTP/\d\.\d", version):
            raise UnsupportedVersion("unsupported HTTP version")
        raise ValueError("invalid HTTP version")
    hosts = []
    for field in fields:
        name, separator, value = field.partition(b":")
        if not separator or not TOKEN.fullmatch(name) or any(c != 9 and (c < 32 or c == 127) for c in value):
            raise ValueError("invalid header field")
        if name.lower() == b"host":
            hosts.append(value.strip(b" \t"))
    if len(hosts) > 1 or (version == b"HTTP/1.1" and not hosts):
        raise ValueError("HTTP/1.1 requires exactly one Host field")
    if hosts and not HOST_VALUE.fullmatch(hosts[0]):
        raise ValueError("invalid Host field")

    target_text = target.decode("ascii")
    if target_text.startswith("/"):
        path = target_text.split("?", 1)[0]
    elif target_text.startswith(("http://", "https://")):
        url = urlsplit(target_text)
        if not url.hostname or url.fragment:
            raise ValueError("invalid absolute request target")
        path = url.path or "/"
    else:
        path = target_text
    return method.decode("ascii"), path, version.decode("ascii"), request_line.decode("ascii")


def root_page():
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Python Web 服务器实验</title>
  <style>
    body {{ font: 18px system-ui, sans-serif; color: #142530; background: #f4f8fa; }}
    main {{ max-width: 720px; margin: 10vh auto; padding: 36px; background: white; }}
    h1 {{ font-size: 30px; }}
    dt {{ margin-top: 18px; color: #416274; }}
    dd {{ margin: 5px 0 0; font-family: monospace; }}
  </style>
</head>
<body><main>
  <h1>Python Web 服务器实验</h1>
  <dl>
    <dt>服务器系统</dt><dd>{platform.system()}</dd>
    <dt>Python 版本</dt><dd>{platform.python_version()}</dd>
    <dt>HTTP 响应</dt><dd>HTTP/1.1 200 OK</dd>
    <dt>服务器时间</dt><dd>{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}</dd>
  </dl>
</main></body></html>
"""


def handle_client(connection, client, payload=None, timeout=3):
    connection.settimeout(timeout)
    content_type = "text/plain"
    method = None
    version = "HTTP/1.1"
    try:
        method, path, version, request_line = receive_request(connection)
    except TimeoutError:
        request_line = "[request timed out]"
        status, body = "408 Request Timeout", "Request timed out\n"
    except UnsupportedVersion:
        request_line = "[unsupported HTTP version]"
        status, body = "505 HTTP Version Not Supported", "Unsupported HTTP version\n"
    except ValueError:
        request_line = "[invalid request]"
        status, body = "400 Bad Request", "Invalid HTTP request\n"
    else:
        if method not in KNOWN_METHODS:
            status, body = "501 Not Implemented", "Unknown method\n"
        elif method not in ("GET", "HEAD"):
            status, body = "405 Method Not Allowed", "Use GET or HEAD\n"
        elif path == "/payload.bin" and payload is not None:
            status, body = "200 OK", payload
            content_type = "application/octet-stream"
        elif path != "/":
            status, body = "404 Not Found", "Resource not found\n"
        else:
            status, body = "200 OK", root_page()
            content_type = "text/html"

    data = body if isinstance(body, bytes) else body.encode("utf-8")
    response_type = content_type if isinstance(body, bytes) else content_type + "; charset=utf-8"
    allow = "Allow: GET, HEAD\r\n" if status.startswith("405") else ""
    response = (
        f"{version} {status}\r\n"
        f"Content-Type: {response_type}\r\n"
        f"Content-Length: {len(data)}\r\n"
        f"X-Lab-Platform: {platform.system()}\r\n"
        f"{allow}Connection: close\r\n\r\n"
    )
    payload = b"" if method == "HEAD" else data
    # Large laboratory transfers on shaped links can legitimately outlast the header deadline.
    connection.settimeout(30)
    connection.sendall(response.encode("ascii") + payload)
    print(f"{client[0]}:{client[1]} {request_line!r} -> {status} ({len(payload)} body bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7890)
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--payload-file", type=Path)
    args = parser.parse_args()
    payload = args.payload_file.read_bytes() if args.payload_file else None
    slots = BoundedSemaphore(args.workers)

    def dispatch(connection, client):
        try:
            with connection:
                handle_client(connection, client, payload)
        except OSError as error:
            print(f"{client[0]}:{client[1]} connection error: {error}")
        finally:
            slots.release()

    with ThreadPoolExecutor(max_workers=args.workers) as pool, socket.socket() as server:
        if platform.system() != "Windows":
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((args.host, args.port))
        server.listen()
        host, port = server.getsockname()
        print(f"{platform.system()} Python {platform.python_version()} listening on http://{host}:{port}/", flush=True)
        try:
            while True:
                slots.acquire()
                try:
                    connection, client = server.accept()
                    pool.submit(dispatch, connection, client)
                except BaseException:
                    slots.release()
                    raise
        except KeyboardInterrupt:
            print("HTTP server stopped")


if __name__ == "__main__":
    main()
