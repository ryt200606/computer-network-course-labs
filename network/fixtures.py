"""Local-only DNS/HTTP/UDP measurement fixtures for the three-node topology."""

import argparse
import concurrent.futures
import hashlib
import http.client
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SERVER = "198.51.100.2"
ORIGIN = "files.course.test"
PORT = 8081


def digest(data):
    return hashlib.sha256(data).hexdigest()


def transfer(host, port, route="/payload.bin"):
    connection = http.client.HTTPConnection(host, port, timeout=20)
    start = time.monotonic_ns()
    try:
        connection.connect()
        connected = time.monotonic_ns()
        connection.request("GET", route, headers={"Host": ORIGIN, "Connection": "close"})
        response = connection.getresponse()
        headers = time.monotonic_ns()
        first = response.read(1)
        first_at = time.monotonic_ns()
        body = first + response.read()
        end = time.monotonic_ns()
        elapsed = (end - start) / 1e6
        body_interval = (end - first_at) / 1e6
        return {
            "status": response.status,
            "read_bytes": len(body),
            "declared": response.length,
            "content_length": int(response.getheader("Content-Length", "-1")),
            "sha256": digest(body),
            "tcp_connect_ms": (connected - start) / 1e6,
            "headers_ms": (headers - start) / 1e6,
            "first_body_ms": (first_at - start) / 1e6,
            "total_ms": elapsed,
            "body_ms": body_interval,
            "request_mbps": len(body) * 0.008 / elapsed,
            "body_mbps": (len(body) - len(first)) * 0.008 / body_interval if body_interval else None,
        }
    finally:
        connection.close()


def serve(root):
    payload = (root / "payload.bin").read_bytes()
    slots = threading.Semaphore(1)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in ("/payload.bin", "/delayed", "/queued"):
                self.send_error(404)
                return
            if self.path == "/delayed":
                time.sleep(0.25)
            if self.path == "/queued":
                with slots:
                    time.sleep(0.18)
                    self.send_payload(b"queue")
            else:
                self.send_payload(payload)

        def send_payload(self, body):
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    ThreadingHTTPServer((SERVER, PORT + 1), Handler).serve_forever()


def udp_server():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((SERVER, 9100))
        sock.settimeout(15)
        data, peer = sock.recvfrom(65535)
        print(json.dumps({"bytes": len(data), "sha256": digest(data), "peer": peer}))


def udp_client():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.IPPROTO_IP, 10, 0)  # Linux IP_MTU_DISCOVER = IP_PMTUDISC_DONT
        data = bytes(range(250)) * 20
        sock.sendto(data, (SERVER, 9100))
        return {"bytes": len(data), "sha256": digest(data)}


def silent_dns():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((SERVER, 53054))
        sock.settimeout(20)
        data, _ = sock.recvfrom(512)
        print(json.dumps({"received_transaction_id": int.from_bytes(data[:2], "big"), "bytes": len(data)}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["serve", "fetch", "slow", "queue", "udp-serve", "udp-send", "silent-dns"])
    p.add_argument("arg", nargs="?")
    args = p.parse_args()
    if args.mode == "serve":
        serve(Path(args.arg))
    elif args.mode == "udp-serve":
        udp_server()
    elif args.mode == "udp-send":
        print(json.dumps(udp_client()))
    elif args.mode == "silent-dns":
        silent_dns()
    elif args.mode == "queue":
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as workers:
            print(json.dumps(list(workers.map(lambda _: transfer(SERVER, PORT + 1, "/queued"), range(3)))))
    else:
        print(
            json.dumps(
                transfer(
                    SERVER, int(args.arg or PORT + 1), "/delayed" if args.mode == "slow" else "/payload.bin"
                )
            )
        )


if __name__ == "__main__":
    main()
