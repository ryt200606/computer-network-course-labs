"""Run reproducible networking labs in temporary, disconnected Linux namespaces."""

import argparse
import csv
import hashlib
import io
import json
import os
import platform
import random
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CLIENT = "192.0.2.2"
SERVER = "198.51.100.2"
HOSTNAME = "files.course.test"
SERVER_PORT = 8081
FIXTURE = str(HERE / "fixtures.py")
TOOLS = ["ip", "tc", "tcpdump", "tshark", "ethtool", "ss"]


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd(*args, timeout=20, check=True):
    return subprocess.run(
        [str(arg) for arg in args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=check,
    )


def output(*args, **kwargs):
    return cmd(*args, **kwargs).stdout.strip()


def validate(scenario, params):
    if not isinstance(params, dict):
        raise ValueError("parameters must be an object")
    if scenario not in {"netpath", "shaping", "dns"}:
        raise ValueError("unknown scenario")
    allowed = {"pairs", "low_mbps", "high_mbps"} if scenario == "shaping" else set()
    if set(params) - allowed:
        raise ValueError("unexpected parameter")
    if scenario != "shaping":
        return {}
    pairs = params.get("pairs", 10)
    if type(pairs) is not int or not 1 <= pairs <= 10:
        raise ValueError("pairs must be an integer from 1 to 10")
    low, high = params.get("low_mbps", 10), params.get("high_mbps", 20)
    if type(low) is not int or not 5 <= low <= 100:
        raise ValueError("low_mbps must be an integer from 5 to 100")
    if type(high) is not int or not 6 <= high <= 100 or high <= low:
        raise ValueError("high_mbps must be an integer from 6 to 100 and greater than low_mbps")
    return {"pairs": pairs, "low_mbps": low, "high_mbps": high}


class Run:
    def __init__(self, folder, scratch):
        self.out, self.scratch = folder, scratch
        self.tag = "cn" + uuid.uuid4().hex[:9]
        self.spaces = []
        self.jobs = []
        self.captures = []
        self.result = {"source": "WSL/Linux 三节点隔离网络新采", "assertions": [], "metrics": []}

    def assertion(self, label, passed, detail):
        self.result["assertions"].append({"label": label, "passed": bool(passed), "detail": detail})

    def metric(self, label, value, unit):
        self.result["metrics"].append({"label": label, "value": value, "unit": unit})

    def ns(self, role, *args):
        return ["ip", "netns", "exec", self.tag + role, *map(str, args)]

    def ip(self, role, *args):
        return output("ip", "-n", self.tag + role, *args)

    def create(self, role):
        name = self.tag + role
        cmd("ip", "netns", "add", name)
        self.spaces.append(name)
        self.ip(role, "link", "set", "lo", "up")

    def spawn(self, role, label, *args):
        with (self.out / (label + ".log")).open("wb") as stream:
            proc = subprocess.Popen(
                self.ns(role, *args), stdout=stream, stderr=subprocess.STDOUT, start_new_session=True
            )
        self.jobs.append(proc)
        return proc

    def link(self, r1, dev1, r2, dev2):
        cmd(
            "ip",
            "link",
            "add",
            dev1,
            "netns",
            self.tag + r1,
            "type",
            "veth",
            "peer",
            "name",
            dev2,
            "netns",
            self.tag + r2,
        )
        for role, dev in ((r1, dev1), (r2, dev2)):
            self.ip(role, "link", "set", dev, "up", "mtu", "1500")
            cmd(*self.ns(role, "ethtool", "-K", dev, "tx", "off", "tso", "off", "gso", "off", "gro", "off"))

    def setup(self):
        for role in ("c", "r", "s"):
            self.create(role)
        self.link("c", "lan", "r", "left")
        self.link("r", "right", "s", "lan")
        for role, dev, address in (
            ("c", "lan", CLIENT),
            ("r", "left", "192.0.2.1"),
            ("r", "right", "198.51.100.1"),
            ("s", "lan", SERVER),
        ):
            self.ip(role, "addr", "add", address + "/30", "dev", dev)
        self.ip("c", "route", "add", "default", "via", "192.0.2.1")
        self.ip("s", "route", "add", "default", "via", "198.51.100.1")
        cmd(*self.ns("r", "sysctl", "-qw", "net.ipv4.ip_forward=1"))
        topology = {
            r: {
                "links": json.loads(self.ip(r, "-j", "link")),
                "routes": json.loads(self.ip(r, "-j", "route")),
            }
            for r in ("c", "r", "s")
        }
        dump(self.out / "topology.json", topology)

    def capture(self, role, label, dev, expression, snap=0):
        proc = self.spawn(
            role,
            label,
            "tcpdump",
            "-U",
            "-nn",
            "-Z",
            "root",
            "-i",
            dev,
            "-s",
            str(snap),
            "-w",
            self.scratch / (label + ".pcap"),
            expression,
        )
        self.captures.append((proc, label))
        for _ in range(50):
            if "listening on" in (self.out / (label + ".log")).read_text(errors="replace"):
                return
            if proc.poll() is not None:
                break
            time.sleep(0.05)
        raise RuntimeError("capture did not start: " + label)

    def finish_captures(self):
        while self.captures:
            proc, label = self.captures.pop()
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
            proc.wait(timeout=5)
            p = self.scratch / (label + ".pcap")
            if p.exists():
                shutil.copyfile(p, self.out / p.name)

    def clean(self):
        try:
            self.finish_captures()
        finally:
            for proc in reversed(self.jobs):
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(2)
            for name in reversed(self.spaces):
                # A cancelled DHCP helper may have forked a child in this run's namespace.
                namespace_inode = os.stat("/run/netns/" + name).st_ino
                remaining = output("ip", "netns", "pids", name).split()
                for pid in remaining:
                    try:
                        if os.stat("/proc/" + pid + "/ns/net").st_ino == namespace_inode:
                            os.kill(int(pid), signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    except FileNotFoundError:
                        pass
                cmd("ip", "netns", "delete", name)

    def service(self, label, port, *args, udp=False):
        proc = self.spawn("s", label, *args)
        for _ in range(70):
            if proc.poll() is not None:
                break
            if str(port) in output(
                *self.ns("s", "ss", "-Hlnu" if udp else "-Hlnt", "sport", "=", ":" + str(port))
            ):
                return
            time.sleep(0.05)
        raise RuntimeError(label + " did not listen; see " + label + ".log")

    def fields(self, capture, label, display, names, decode=()):
        args = [
            "tshark",
            "-n",
            "-r",
            self.out / (capture + ".pcap"),
            "-Y",
            display,
            "-T",
            "fields",
            "-E",
            "header=y",
            "-E",
            "separator=/t",
            "-E",
            "occurrence=f",
        ]
        for mapping in decode:
            args.extend(["-d", mapping])
        for name in names:
            args.extend(["-e", name])
        raw = cmd(*args, timeout=40).stdout
        (self.out / (label + ".tsv")).write_text(raw, encoding="utf-8")
        return list(csv.DictReader(io.StringIO(raw), delimiter="\t"))

    def payload(self, size):
        data = bytes(range(256)) * (size // 256)
        path = self.scratch / "payload.bin"
        path.write_bytes(data)
        return path, hashlib.sha256(data).hexdigest()

    def java(self):
        src = ROOT / "experiments" / "java" / "HttpMeasure.java"
        compiler = (
            ["javac"] if shutil.which("javac") else ["java", "-m", "jdk.compiler/com.sun.tools.javac.Main"]
        )
        cmd(*compiler, "-encoding", "UTF-8", "-d", self.scratch, src, timeout=45)
        return ["java", "-cp", str(self.scratch), "HttpMeasure"]

    def course(self, path):
        self.service(
            "course-http",
            SERVER_PORT,
            sys.executable,
            "-u",
            ROOT / "experiments" / "web_server.py",
            "--host",
            SERVER,
            "--port",
            SERVER_PORT,
            "--workers",
            4,
            "--payload-file",
            path,
        )


def shaping(run, pairs, low_mbps, high_mbps):
    size = 8 * 1024 * 1024
    path, expected = run.payload(size)
    run.course(path)
    run.service(
        "reference-http",
        8083,
        sys.executable,
        "-u",
        "-m",
        "http.server",
        "8083",
        "--bind",
        SERVER,
        "--directory",
        run.scratch,
        "--protocol",
        "HTTP/1.1",
    )
    java = run.java()
    # Retain every TCP conversation boundary at two vantages with bounded storage.
    capture = "tcp and (port 8081 or port 8083) and (tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0)"
    for role, name in (("c", "client-tcp"), ("s", "server-tcp")):
        run.capture(role, name, "lan", capture, snap=112)
    rng = random.Random(42107)
    rows = []
    qdisc = []
    for pair in range(1, pairs + 1):
        rates = [low_mbps, high_mbps] if pair % 2 else [high_mbps, low_mbps]
        for rate in rates:
            cmd(
                *run.ns(
                    "s",
                    "tc",
                    "qdisc",
                    "replace",
                    "dev",
                    "lan",
                    "root",
                    "tbf",
                    "rate",
                    f"{rate}mbit",
                    "burst",
                    "32kbit",
                    "latency",
                    "100ms",
                )
            )
            arms = [("course", 8081), ("reference", 8083)]
            rng.shuffle(arms)
            for arm, port in arms:
                raw = output(*run.ns("c", *java, f"http://{SERVER}:{port}/payload.bin", 1, 15000), timeout=28)
                row = json.loads(raw)
                row.update({"pair": pair, "rate_mbps": rate, "server": arm})
                interval = row["total_ms"] - row["first_body_ms"]
                row["body_mbps"] = (
                    (row["read_body_bytes"] - 1) * 0.008 / interval
                    if row["first_body_ms"] >= 0 and interval > 0
                    else None
                )
                rows.append(row)
                with (run.out / "measurements.jsonl").open("a", encoding="utf8") as stream:
                    stream.write(json.dumps(row) + "\n")
            qdisc.append(
                {
                    "pair": pair,
                    "rate_mbps": rate,
                    "state": json.loads(
                        output(*run.ns("s", "tc", "-j", "-s", "qdisc", "show", "dev", "lan"))
                    ),
                }
            )
        print("completed pair", pair, "/", pairs, flush=True)
    dump(run.out / "shaper.json", qdisc)
    run.assertion(
        "每次传输均为相同的完整 8 MiB 内容",
        len(rows) == 4 * pairs
        and all(
            row["ok"]
            and row["status"] == 200
            and row["read_body_bytes"] == size
            and row["sha256"] == expected
            for row in rows
        ),
        f"measurements.jsonl · {len(rows)} 次 · SHA-256 {expected}",
    )
    summarize_pairs(run, rows, pairs, low_mbps, high_mbps)
    run.finish_captures()
    starts = []
    for name in ("client-tcp", "server-tcp"):
        entries = run.fields(
            name,
            name + "-connections",
            "tcp.flags.syn==1 && tcp.flags.ack==0",
            [
                "frame.number",
                "frame.time_epoch",
                "ip.src",
                "ip.dst",
                "tcp.srcport",
                "tcp.dstport",
                "tcp.seq_raw",
            ],
        )
        starts.append({(r["tcp.srcport"], r["tcp.dstport"], r["tcp.seq_raw"]) for r in entries})
    run.assertion(
        "双点抓包可逐连接关联所有测量",
        starts[0] == starts[1] and len(starts[0]) == len(rows),
        "client-tcp-connections.tsv ↔ server-tcp-connections.tsv，端口与初始序号匹配；PCAP 只保留连接边界。",
    )


def summarize_pairs(run, rows, pairs, low_mbps, high_mbps):
    for arm in ("course", "reference"):
        sample = {(r["pair"], r["rate_mbps"]): r["goodput_mbps"] for r in rows if r["server"] == arm}
        expected = {(pair, rate) for pair in range(1, pairs + 1) for rate in (low_mbps, high_mbps)}
        valid = expected == sample.keys() and all(v is not None and v > 0 for v in sample.values())
        run.assertion(arm + " 两档配对测量完整", valid, f"{pairs} 对轮次；measurements.jsonl / shaper.json")
        if not valid:
            continue
        ratios = [sample[p, high_mbps] / sample[p, low_mbps] for p in range(1, pairs + 1)]
        for rate in (low_mbps, high_mbps):
            speeds = [sample[p, rate] for p in range(1, pairs + 1)]
            median = statistics.median(speeds)
            run.metric(f"{arm} · {rate} Mbit/s 整次请求吞吐中位数", round(median, 4), "Mbit/s")
            run.metric(
                f"{arm} · {rate} Mbit/s 整次吞吐中位绝对偏差",
                round(statistics.median(abs(v - median) for v in speeds), 4),
                "Mbit/s",
            )
        run.metric(
            f"{arm} · {high_mbps}/{low_mbps} 配对吞吐比中位数", round(statistics.median(ratios), 4), "倍"
        )


def netpath(run):
    path, checksum = run.payload(65536)
    run.course(path)
    run.service("diagnostic-http", 8082, sys.executable, "-u", FIXTURE, "serve", run.scratch)
    run.service(
        "local-dns",
        53,
        "dnsmasq",
        "--no-daemon",
        "--conf-file=/dev/null",
        "--no-hosts",
        "--no-resolv",
        "--bind-interfaces",
        "--interface=lan",
        "--address=/" + HOSTNAME + "/" + SERVER,
        "--log-queries",
        udp=True,
    )
    for role, label in (("c", "client-path"), ("s", "server-path")):
        run.capture(role, label, "lan", "arp or ip")
    for role, interface in (("c", "lan"), ("r", "left"), ("r", "right"), ("s", "lan")):
        run.ip(role, "neigh", "flush", "dev", interface)
    answer = output(*run.ns("c", "dig", "@" + SERVER, HOSTNAME, "A", "+short", "+tries=1", "+time=2"))
    (run.out / "dns-answer.txt").write_text(answer + "\n", encoding="utf8")
    if answer != SERVER:
        raise RuntimeError("DNS did not resolve the expected isolated server")
    java = run.java()
    measured = json.loads(output(*run.ns("c", *java, f"http://{answer}:8081/payload.bin", 1, 6000)))
    run.assertion(
        "本地 DNS 应答导向正确课程 HTTP 文件",
        measured["status"] == 200 and measured["sha256"] == checksum,
        "dns-answer.txt / java.json",
    )
    dump(run.out / "java.json", measured)
    run.metric("课程 HTTP 整次请求耗时", round(measured["total_ms"], 3), "ms")
    for ttl in (1, 2):
        r = cmd(*run.ns("c", "ping", "-n", "-4", "-c", "1", "-W", "1", "-t", ttl, SERVER), check=False)
        (run.out / f"ping-ttl{ttl}.txt").write_text(r.stdout + r.stderr, encoding="utf8")
    proc = run.spawn("s", "udp-received", sys.executable, "-u", FIXTURE, "udp-serve")
    for _ in range(50):
        if "9100" in output(*run.ns("s", "ss", "-Hlnu", "sport", "=", ":9100")):
            break
        time.sleep(0.05)
    sent = json.loads(output(*run.ns("c", sys.executable, FIXTURE, "udp-send")))
    proc.wait(timeout=8)
    received = json.loads((run.out / "udp-received.log").read_text())
    dump(run.out / "udp-sent.json", sent)
    run.assertion(
        "IPv4 分片后的 5000 B 正文完整重组",
        sent["bytes"] == received["bytes"] == 5000 and sent["sha256"] == received["sha256"],
        "udp-sent.json / udp-received.log",
    )
    test = {}
    for role in ("fetch", "slow", "queue"):
        test[role] = json.loads(output(*run.ns("c", sys.executable, FIXTURE, role)))
    dump(run.out / "diagnostics.json", test)
    run.assertion(
        "延迟首部实验的等待可观测",
        test["slow"]["headers_ms"] - test["fetch"]["headers_ms"] >= 180,
        "同一诊断服务，/delayed 独立增加 250 ms；diagnostics.json",
    )
    span = max(r["headers_ms"] for r in test["queue"]) - min(r["headers_ms"] for r in test["queue"])
    run.assertion(
        "三个并发请求在单服务槽位形成递进完成时间",
        span >= 240 and all(r["status"] == 200 for r in test["queue"]),
        f"diagnostics.json · 三个请求首部等待跨度 {span:.2f} ms；槽位持有 180 ms",
    )
    time.sleep(0.4)
    run.finish_captures()
    caps = {}
    names = [
        "frame.number",
        "eth.src",
        "eth.dst",
        "ip.src",
        "ip.dst",
        "ip.ttl",
        "ip.id",
        "ip.frag_offset",
        "ip.flags.mf",
        "dns.qry.name",
        "dns.a",
        "dns.id",
        "tcp.srcport",
        "tcp.dstport",
        "tcp.flags",
        "tcp.seq_raw",
        "icmp.type",
        "arp.dst.proto_ipv4",
    ]
    for label in ("client-path", "server-path"):
        caps[label] = run.fields(label, label + "-frames", "arp || ip", names)
    a, b = caps["client-path"], caps["server-path"]

    def syn(rows):
        return {
            (r["tcp.srcport"], r["tcp.seq_raw"]): r
            for r in rows
            if r["tcp.dstport"] == "8081" and r["tcp.flags"] and int(r["tcp.flags"], 16) == 2
        }

    x, y = syn(a), syn(b)
    run.assertion(
        "跨路由 SYN 的 IP 和序号相同、MAC 改变、TTL 减一",
        bool(x)
        and x.keys() == y.keys()
        and all(
            int(x[k]["ip.ttl"]) == 1 + int(y[k]["ip.ttl"])
            and x[k]["eth.dst"] != y[k]["eth.dst"]
            and x[k]["ip.dst"] == y[k]["ip.dst"] == SERVER
            for k in x
        ),
        "client-path-frames.tsv / server-path-frames.tsv · tcp.dstport=8081 的第一个 SYN",
    )
    run.assertion(
        "客户端解析下一跳 MAC",
        any(r["arp.dst.proto_ipv4"] == "192.0.2.1" for r in a),
        "client-path.pcap · arp.dst.proto_ipv4 == 192.0.2.1",
    )
    run.assertion(
        "DNS 查询与应答按事务号关联",
        any(
            r["dns.a"] == SERVER
            and r["dns.qry.name"] == HOSTNAME
            and any(
                q["dns.id"] == r["dns.id"] and q["ip.src"] == CLIENT and q["dns.qry.name"] == HOSTNAME
                for q in a
            )
            for r in a
        ),
        "client-path-frames.tsv · dns.id / dns.qry.name",
    )
    run.assertion(
        "TTL=1 获得路由器超时报文，TTL=2 获得终点应答",
        any(r["icmp.type"] == "11" and r["ip.src"] == "192.0.2.1" for r in a)
        and any(r["icmp.type"] == "0" and r["ip.src"] == SERVER for r in a),
        "client-path-frames.tsv / ping-ttl1.txt / ping-ttl2.txt",
    )
    fragments = [
        r
        for r in a
        if r["ip.frag_offset"] and (int(r["ip.frag_offset"]) > 0 or r["ip.flags.mf"].lower() in ("1", "true"))
    ]
    run.assertion(
        "原始抓包含同一 IP 标识的首片、中间片和末片",
        len(fragments) == 4
        and len({r["ip.id"] for r in fragments}) == 1
        and len({r["ip.frag_offset"] for r in fragments}) == 4
        and fragments[-1]["ip.flags.mf"].lower() in ("0", "false"),
        "client-path-frames.tsv · ip.flags.mf / ip.frag_offset",
    )
    dhcp(run)
    dns_comparison(run)


def dns_comparison(run):
    """One isolated zone, a missing RR type, a missing name and a bounded silent endpoint."""
    run.service(
        "dns-zone",
        53053,
        "dnsmasq",
        "--no-daemon",
        "--conf-file=/dev/null",
        "--port=53053",
        "--no-hosts",
        "--no-resolv",
        "--bind-interfaces",
        "--interface=lan",
        "--local=/course.test/",
        "--host-record=" + HOSTNAME + "," + SERVER,
        "--log-queries",
        udp=True,
    )
    run.service("dns-silent", 53054, sys.executable, "-u", FIXTURE, "silent-dns", udp=True)
    run.capture("c", "dns-cases", "lan", "udp and (port 53053 or port 53054)")
    cases = [
        ("positive", HOSTNAME, "A", 53053),
        ("no-data", HOSTNAME, "AAAA", 53053),
        ("no-name", "absent.course.test", "A", 53053),
        ("timeout", "timeout.course.test", "A", 53054),
    ]
    outputs = {}
    for label, name, qtype, port in cases:
        call = cmd(
            *run.ns(
                "c",
                "dig",
                "@" + SERVER,
                "-p",
                port,
                name,
                qtype,
                "+time=1",
                "+tries=1",
                "+noedns",
                "+noall",
                "+comments",
                "+answer",
            ),
            check=False,
            timeout=4,
        )
        outputs[label] = {"returncode": call.returncode, "stdout": call.stdout, "stderr": call.stderr}
    dump(run.out / "dns-cases.json", outputs)
    time.sleep(0.2)
    run.finish_captures()
    fields = run.fields(
        "dns-cases",
        "dns-cases-frames",
        "dns",
        [
            "frame.number",
            "dns.qry.name",
            "dns.qry.type",
            "dns.id",
            "dns.flags.response",
            "dns.flags.rcode",
            "dns.count.answers",
            "dns.a",
            "udp.srcport",
            "udp.dstport",
        ],
        decode=["udp.port==53053,dns", "udp.port==53054,dns"],
    )
    silent = json.loads((run.out / "dns-silent.log").read_text(encoding="utf8"))
    descriptions = {
        "positive": "A 记录成功返回预期地址",
        "no-data": "存在名称查询 AAAA 返回 NOERROR 空答案",
        "no-name": "未知名称有明确的 NXDOMAIN 响应",
        "timeout": "服务收到请求但观察窗口内无应答，客户端超时",
    }
    for label, name, qtype, port in cases:
        matching = [
            r
            for r in fields
            if r["dns.qry.name"] == name and r["dns.qry.type"] == ("1" if qtype == "A" else "28")
        ]
        queries = [r for r in matching if r["udp.dstport"] == str(port)]
        responses = [
            r
            for r in matching
            if r["udp.srcport"] == str(port)
            and queries
            and r["dns.id"] == queries[0]["dns.id"]
            and r["udp.dstport"] == queries[0]["udp.srcport"]
        ]
        if label == "timeout":
            passed = (
                len(queries) == 1
                and not responses
                and int(queries[0]["dns.id"], 0) == silent["received_transaction_id"]
                and outputs[label]["returncode"] != 0
                and "timed out" in outputs[label]["stdout"].lower()
            )
        else:
            passed = (
                len(queries) == 1
                and len(responses) == 1
                and outputs[label]["returncode"] == 0
                and responses[0]["dns.flags.rcode"] == ("3" if label == "no-name" else "0")
                and (
                    responses[0]["dns.a"] == SERVER
                    if label == "positive"
                    else responses[0]["dns.count.answers"] == "0"
                )
            )
        run.assertion(
            descriptions[label],
            passed,
            "dns-cases.pcap 帧 "
            + str([r["frame.number"] for r in matching])
            + "；dns-cases.json / dns-silent.log",
        )


def dhcp(run):
    for r in ("dc", "ds"):
        run.create(r)
    run.link("dc", "lease", "ds", "serve")
    run.ip("ds", "addr", "add", "192.0.2.1/24", "dev", "serve")
    for subdir in ("run", "state"):
        (run.scratch / subdir).mkdir()
    daemon = run.spawn(
        "ds",
        "dhcp-server",
        "dnsmasq",
        "--no-daemon",
        "--conf-file=/dev/null",
        "--port=0",
        "--interface=serve",
        "--bind-interfaces",
        "--log-dhcp",
        "--dhcp-leasefile=" + str(run.scratch / "leases"),
        "--dhcp-range=192.0.2.100,192.0.2.100,255.255.255.0,2m",
        "--dhcp-option=option:router,192.0.2.1",
    )
    run.capture("ds", "dhcp", "serve", "udp and (port 67 or port 68)")
    if daemon.poll() is not None:
        raise RuntimeError("DHCP server failed to start")
    lease = cmd(
        *run.ns(
            "dc",
            "unshare",
            "-m",
            "--propagation",
            "private",
            "bash",
            HERE / "dhcp_client.sh",
            run.scratch,
            "lease",
        ),
        timeout=50,
        check=False,
    )
    (run.out / "dhcp-client.log").write_text(lease.stdout + "\n" + lease.stderr, encoding="utf8")
    time.sleep(0.4)
    run.finish_captures()
    records = run.fields(
        "dhcp", "dhcp-transactions", "dhcp", ["frame.number", "dhcp.id", "dhcp.option.dhcp", "dhcp.ip.your"]
    )
    assignments = []
    for r in records:
        if r["dhcp.option.dhcp"] == "1":
            xid = r["dhcp.id"]
            if xid not in assignments:
                assignments.append(xid)
    renew = [
        r["dhcp.id"] for r in records if r["dhcp.option.dhcp"] == "3" and r["dhcp.id"] not in assignments
    ]

    def phases(xid):
        return [r["dhcp.option.dhcp"] for r in records if r["dhcp.id"] == xid]

    valid = len(assignments) >= 2 and all(phases(x)[:4] == ["1", "2", "3", "5"] for x in assignments)
    run.assertion(
        "DHCP 首次申请、续租、释放及重新申请按动态事务号对应",
        valid
        and any(phases(x)[:2] == ["3", "5"] for x in renew)
        and any(r["dhcp.option.dhcp"] == "7" for r in records),
        "dhcp.pcap / dhcp-transactions.tsv · 每轮读取实际 transaction ID",
    )
    stages = lease.stdout.partition("RELEASED")[2].partition("REACQUIRED")
    run.assertion(
        "释放后租约地址消失，再申请后重新出现",
        lease.returncode == 0
        and bool(stages[1])
        and "192.0.2.100/" not in stages[0]
        and "192.0.2.100/" in stages[2],
        "dhcp-client.log · INITIAL / RELEASED / REACQUIRED",
    )


def evidence_views(folder, result):
    """Index measured samples and captured fields for the course evidence viewer."""
    samples = []
    measurements = folder / "measurements.jsonl"
    if measurements.exists():
        for line, raw in enumerate(measurements.read_text(encoding="utf8").splitlines(), 1):
            row = json.loads(raw)
            samples.append(
                {
                    "group": f"{row['server']} · {row['rate_mbps']} Mbit/s",
                    "attempt": row["pair"],
                    "bytes": row["read_body_bytes"],
                    "elapsed_ms": row["total_ms"],
                    "value": row["goodput_mbps"],
                    "unit": "Mbit/s",
                    "source": measurements.name,
                    "line": line,
                }
            )
    observations = []
    for table in sorted(folder.glob("*.tsv")):
        capture = (
            table.stem.removesuffix("-connections").removesuffix("-frames").removesuffix("-transactions")
        )
        with table.open(encoding="utf8", newline="") as stream:
            for line, fields in enumerate(csv.DictReader(stream, delimiter="\t"), 2):
                if fields.get("frame.number", "").isdecimal():
                    observations.append(
                        {
                            "source": table.name,
                            "line": line,
                            "capture": capture + ".pcap",
                            "frame": int(fields["frame.number"]),
                            "fields": {k: v for k, v in fields.items() if v},
                        }
                    )
    result.update(samples=samples, observations=observations)


def run_linux(scenario, folder, params):
    if sys.platform != "linux" or os.getuid() != 0:
        raise RuntimeError("requires Linux root or WSL runner")
    required = (
        TOOLS
        + {
            "netpath": ["dhcpcd", "unshare", "ping", "java", "dnsmasq", "dig"],
            "shaping": ["java"],
            "dns": ["dnsmasq", "dig"],
        }[scenario]
    )
    absent = [name for name in required if not shutil.which(name)]
    if absent:
        raise RuntimeError("missing tools: " + ", ".join(absent))
    folder.mkdir(parents=True, exist_ok=True)

    def state():
        return {"address": output("ip", "-br", "-4", "addr"), "routes": output("ip", "-4", "route")}

    def interrupt(_signum, _frame):
        raise KeyboardInterrupt()

    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    done = threading.Event()

    def watch():
        deadline = time.monotonic() + 620
        pulse = folder / ".launcher-heartbeat"
        from_windows = os.environ.get("NETLAB_WINDOWS_LAUNCH") == "1"
        while not done.wait(0.4):
            try:
                abandoned = from_windows and time.time() - pulse.stat().st_mtime > 12
            except FileNotFoundError:
                abandoned = from_windows
            if (folder.parent / "cancel.request").exists() or time.monotonic() > deadline or abandoned:
                os.kill(os.getpid(), signal.SIGTERM)
                return

    monitor = threading.Thread(target=watch, daemon=True)
    monitor.start()
    with tempfile.TemporaryDirectory(prefix="course-net-") as temp:
        run = Run(folder, Path(temp))
        original = state()
        dump(
            folder / "environment.json",
            {
                "system": platform.platform(),
                "scenario": scenario,
                "run_id": run.tag,
                "params": params,
                "pairs": params.get("pairs"),
                "tshark": output("tshark", "--version").splitlines()[0],
                "tc": output("tc", "-V"),
                "before": original,
                "started_unix": time.time(),
            },
        )
        try:
            run.setup()
            if scenario == "shaping":
                shaping(run, **params)
            elif scenario == "dns":
                dns_comparison(run)
            else:
                netpath(run)
        except (Exception, KeyboardInterrupt) as ex:
            detail = str(ex)
            if isinstance(ex, subprocess.CalledProcessError):
                detail += " " + (ex.stderr or "").strip()
            run.assertion("场景完整执行", False, detail or "interrupted")
        finally:
            done.set()
            monitor.join(timeout=1)
            run.clean()
            after = state()
            names = {l.split()[0] for l in output("ip", "netns", "list").splitlines()}
            dump(
                folder / "cleanup.json",
                {"after": after, "namespaces_removed": all(n not in names for n in run.spaces)},
            )
            run.assertion(
                "默认命名空间地址、路由与临时拓扑清理核验",
                original == after and not names.intersection(run.spaces),
                "environment.json / cleanup.json",
            )
            evidence_views(folder, run.result)
            dump(folder / "result.json", run.result)
        return 0 if all(a["passed"] for a in run.result["assertions"]) else 1


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scenario", choices=["shaping", "netpath", "dns"])
    cli.add_argument("out", type=Path)
    cli.add_argument("params", nargs="?", default="{}")
    args = cli.parse_args()
    try:
        params = validate(args.scenario, json.loads(args.params))
    except ValueError as exc:
        cli.error(str(exc))
    dest = args.out.resolve()
    dest.mkdir(exist_ok=True, parents=True)
    if any(dest.glob("*.pcap")) or (dest / "environment.json").exists():
        cli.error("choose a fresh output directory")
    try:
        if os.name == "nt":
            prefix = ["wsl.exe", "-d", "Ubuntu-24.04", "-u", "root", "--"]

            def wslpath(p):
                return output(*prefix, "wslpath", "-a", str(p))

            script, folder = wslpath(Path(__file__).resolve()), wslpath(dest)
            pulse = dest / ".launcher-heartbeat"
            pulse.touch()
            try:
                proc = subprocess.Popen(
                    [
                        *prefix,
                        "env",
                        "LC_ALL=C.UTF-8",
                        "NETLAB_WINDOWS_LAUNCH=1",
                        "python3",
                        script,
                        args.scenario,
                        folder,
                        json.dumps(params),
                    ]
                )
                while proc.poll() is None:
                    pulse.touch()
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        continue
                if proc.returncode and not (dest / "result.json").exists():
                    raise RuntimeError("请核对 WSL Ubuntu-24.04 与 Linux 执行器可用性")
                return proc.returncode
            finally:
                pulse.unlink(missing_ok=True)
        return run_linux(args.scenario, dest, params)
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        reason = str(exc)
        dump(
            dest / "result.json",
            {
                "status": "blocked",
                "reason": reason,
                "source": "运行环境检查",
                "assertions": [],
                "metrics": [],
            },
        )
        return 3


if __name__ == "__main__":
    sys.exit(main())
