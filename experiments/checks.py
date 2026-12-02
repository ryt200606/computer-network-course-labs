"""Host-native checks of the Python server and the Java measurement client."""
from contextlib import redirect_stdout
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time

from . import web_checks

HERE = Path(__file__).resolve().parent

def check(label, passed, detail):
    return {"label": label, "passed": bool(passed), "detail": str(detail)}

def metric(label, value, unit):
    return {"label": label, "value": value, "unit": unit}

def result(source, assertions, metrics):
    return {"source": source, "assertions": assertions, "metrics": metrics}

def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def build_java(out, classes, name):
    compile_log = subprocess.run(["javac", "--release", "17", "-encoding", "UTF-8", "-d", classes,
                                  HERE / "java" / f"{name}.java"], capture_output=True, timeout=45)
    (out / "javac.log").write_bytes(compile_log.stdout + compile_log.stderr)
    compile_log.check_returncode()

def web(out, workers):
    assertions = []
    wire = b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n"
    def run_server(n, baseline):
        path = out / f"server-{n}.log"
        with path.open("w", encoding="utf-8") as log:
            proc = subprocess.Popen([sys.executable, "-u", HERE / "web_server.py", "--port", "0", "--workers", str(n)],
                                    stdout=log, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline:
                    text = path.read_text(encoding="utf-8", errors="replace")
                    match = re.search(r"listening on http://127\.0\.0\.1:(\d+)", text)
                    if match:
                        break
                    if proc.poll() is not None:
                        raise RuntimeError(text)
                    time.sleep(.03)
                else:
                    raise TimeoutError("Server startup timed out")
                port = int(match.group(1))
                if baseline:
                    with (out / "protocol.log").open("w", encoding="utf-8") as report, redirect_stdout(report):
                        web_checks.verify(port, HERE / "web_server.py")
                    assertions.append(check("原有 13 条协议断言", True, "protocol.log"))
                # A normal TCP client splits its GET header across two writes.
                with socket.create_connection(("127.0.0.1",port), timeout=4) as slow:
                    slow.sendall(b"GET / HTTP/1.1\r\nHost: ")
                    gate = threading.Event()
                    released = threading.Event()
                    def finish():
                        gate.wait(.55)
                        released.set()
                        try:
                            slow.sendall(b"localhost\r\n\r\n")
                        except OSError:
                            pass
                    t = threading.Thread(target=finish)
                    t.start()
                    try:
                        start = time.monotonic()
                        status, _, _ = web_checks.request(port, wire)
                        elapsed = (time.monotonic() - start) * 1000
                        finished_before_release = not released.is_set()
                    finally:
                        gate.set()
                        t.join()
                    slow_response = slow.recv(256)
                    assertions.append(check(f"{n} 个 worker 均完成两个合法请求",
                                            status.startswith("HTTP/1.1 200") and b"200 OK" in slow_response,
                                            f"server-{n}.log"))
                if baseline:
                    with socket.create_connection(("127.0.0.1",port), timeout=5) as idle:
                        status_line = idle.makefile("rb").readline()
                    status, _, _ = web_checks.request(port, wire)
                    assertions.append(check("空闲请求 408 后仍能处理正常 GET",
                                            b"408 " in status_line and "200 " in status,"server-%s.log" % n))
                return elapsed, finished_before_release
            finally:
                proc.terminate()
                proc.wait(timeout=5)
    serial_ms, serial_early = run_server(1, False)
    concurrent_ms, concurrent_early = run_server(workers, True)
    assertions.append(check("分段请求等待期间另一个客户端先完成",
                            not serial_early and concurrent_early,
                            "两个连接同在回环；一个请求延迟补齐首部 550 ms"))
    timings = dict(workers=workers, serial_ms=serial_ms, concurrent_ms=concurrent_ms,
                   serial_early=serial_early, concurrent_early=concurrent_early)
    save(out/"queue.json", timings)
    return result("本机 TCP 回环 · Python socket 实测", assertions,
                  [metric("串行第二请求", round(serial_ms,3),"ms"),metric("并发第二请求",round(concurrent_ms,3),"ms")])

def http(out, size, header_delay_ms=None):
    payload = bytes(i % 251 for i in range(size))
    digest = sha256(payload).hexdigest()
    attempts = 0
    lock = threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            nonlocal attempts
            if self.path == "/header-delay":
                time.sleep(header_delay_ms / 1000)
            if self.path == "/mixed":
                with lock:
                    attempts += 1
                    ordinal = attempts
                if ordinal == 2:
                    time.sleep(1.4)
            self.send_response(200)
            if self.path != "/unknown":
                self.send_header("Content-Length", str(size))
            self.end_headers()
            try:
                self.wfile.write(payload[:size//2] if self.path == "/truncated" else payload)
            except OSError:
                pass
        def log_message(self, fmt, *args):
            with lock, (out/"fixture.log").open("a", encoding="utf-8") as log:
                print(fmt % args, file=log)
    assertions, rows = [], []
    with tempfile.TemporaryDirectory() as classes, ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        build_java(out, classes, "HttpMeasure")
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            cases = [("complete",1,0),("unknown",1,0),("truncated",1,1),("mixed",3,1)]
            if header_delay_ms is not None:
                cases.append(("header-delay",1,0))
            for case, repeats, expected_exit in cases:
                port = server.server_port
                timeout = max(600,header_delay_ms+2000) if case=="header-delay" else 600
                proc = subprocess.run(["java","-cp",classes,"HttpMeasure",f"http://127.0.0.1:{port}/{case}",
                                       str(repeats),str(timeout)], capture_output=True, timeout=15)
                (out/f"{case}.jsonl").write_bytes(proc.stdout)
                (out/f"{case}.stderr.log").write_bytes(proc.stderr)
                batch = [json.loads(line) for line in proc.stdout.splitlines()]
                valid = len(batch) == repeats and [r["attempt"] for r in batch] == list(range(1,repeats+1))
                if valid:
                    if case == "mixed":
                        valid = ([r["ok"] for r in batch] == [True,False,True]
                                 and batch[1]["error"] == "SocketTimeoutException")
                    elif case == "truncated":
                        r = batch[0]
                        valid = (not r["ok"] and r["read_body_bytes"] == size//2 and r["expected_body_bytes"] == size
                                 and r["sha256"] == sha256(payload[:size//2]).hexdigest())
                    else:
                        valid = batch[0]["ok"] and batch[0]["expected_body_bytes"] == (-1 if case=="unknown" else size)
                    valid &= all(r["read_body_bytes"] == size and r["sha256"] == digest for r in batch if r["ok"])
                assertions.append(check(f"{case} 每轮唯一终态与退出码",valid and proc.returncode==expected_exit,
                                        f"{case}.jsonl，进程返回 {proc.returncode}"))
                rows.extend(batch)
        finally:
            server.shutdown()
            thread.join(2)
    metrics = [metric("请求总数",len(rows),"次"),metric("完整成功",sum(r["ok"] for r in rows),"次"),
               metric("受控失败",sum(not r["ok"] for r in rows),"次")]
    if header_delay_ms is not None:
        baseline, delayed = rows[0], rows[-1]
        assertions.append(check("成功响应包含指定的首部等待",delayed["ok"] and delayed["headers_ms"]>=header_delay_ms
                                and delayed["first_body_ms"]>=delayed["headers_ms"],
                                "header-delay.jsonl，首部和首个正文字节计时均从请求开始"))
        metrics.extend([metric("设置的首部等待",header_delay_ms,"ms"),
                        metric("无延迟首部到达",baseline["headers_ms"],"ms"),
                        metric("延迟首部到达",delayed["headers_ms"],"ms"),
                        metric("无延迟首个正文字节",baseline["first_body_ms"],"ms"),
                        metric("延迟后首个正文字节",delayed["first_body_ms"],"ms")])
    return result("本机受控 HTTP 实测 · Java 17",assertions,metrics)

def multicast(out, count):
    with tempfile.TemporaryDirectory() as classes:
        build_java(out,classes,"MulticastLab")
        proc = subprocess.run(["java","-Djava.net.preferIPv4Stack=true","-cp",classes,"MulticastLab",str(count)],
                              capture_output=True,timeout=15)
    (out/"multicast.jsonl").write_bytes(proc.stdout)
    (out/"multicast.stderr.log").write_bytes(proc.stderr)
    proc.check_returncode()
    row = json.loads(proc.stdout)
    seen = row["received"]
    unique, reordered = set(), 0
    for seq in seen:
        if seq not in unique and unique and seq < max(unique):
            reordered += 1
        unique.add(seq)
    return result("本机 Java UDP 组播 · TTL 0 · 单接口", [
        check("按本次运行编号匹配所有发送报文",row["sent"]==seen,"multicast.jsonl"),
        check("退出原组后异组没有交付",row["other"]==[],"同端口，限时 1 秒"),
        check("检测应用主动插入的重复与反序",len(seen)-len(unique)==1 and reordered==1,
              "预设发送顺序 1,0,1,2,…；用来核验应用统计")],
        [metric("缺失序号",len(set(range(count))-unique),"个"),metric("重复",len(seen)-len(unique),"包"),
         metric("反序",reordered,"包")])
