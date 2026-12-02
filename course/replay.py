"""Study public fixtures offline or opt in to an instructor-provided evidence archive."""

import argparse
import csv
from hashlib import sha256
import ipaddress
import json
import os
from pathlib import Path
from statistics import median

from .catalog import lesson

ROOT = Path(__file__).resolve().parents[1]


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf8"))


def replay(lab_id, outdir):
    if os.getenv("NETLAB_ARCHIVE"):
        from .archive_replay import replay as original

        return original(lab_id, outdir)
    lab = lesson(lab_id)
    output = Path(outdir)
    output.mkdir(parents=True, exist_ok=True)
    source = "公开教学构造样例"
    case = read_json("course/public_cases.json").get(lab_id, {})
    evidence_path = "course/public_cases.json"
    analysis = None
    checks, metrics, observations, samples = [], [], [], []

    def check(label, passed):
        checks.append(
            {
                "label": label,
                "passed": bool(passed),
                "detail": "见本轮 public-input.json",
            }
        )

    def metric(label, value, unit):
        metrics.append({"label": label, "value": value, "unit": unit})

    if lab_id == "01":
        steps = case["prompts"]
        check(
            "Console 和特权认证均在进入对应模式前",
            steps.index("Console verification")
            < steps.index("User EXEC")
            < steps.index("Enable verification")
            < steps.index("Privileged EXEC"),
        )
    elif lab_id == "02":
        table = dict(case["learn"])
        check(
            "已学习目的地址选中对应转发端口",
            table[case["destination"]] == case["observed_port"],
        )
        metric("已学习地址", len(table), "条")
    elif lab_id == "03":
        dst = ipaddress.ip_address(case["destination"])
        candidates = [
            (ipaddress.ip_network(prefix), hop)
            for prefix, hop in case["routes"]
            if dst in ipaddress.ip_network(prefix)
        ]
        route, hop = max(candidates, key=lambda r: r[0].prefixlen)
        check("最长前缀匹配得到观测的下一跳", hop == case["observed_next_hop"])
        metric("匹配前缀长度", route.prefixlen, "bit")
    elif lab_id == "04":
        check(
            "文件传输前后内容摘要一致",
            sha256(case["original"].encode()).digest()
            == sha256(case["transferred"].encode()).digest(),
        )
        check("记录中单独标记重启后的验证范围", case["post_restart_observed"] is False)
    elif lab_id == "05":
        frames = [
            i
            for i, f in enumerate(case["frames"], 1)
            if f["protocol"] == case["display_filter"]
        ]
        check("显示过滤器选中指定帧", frames == [case["matched_frame"]])
        metric("匹配帧", len(frames), "帧")
    elif lab_id == "06":
        req, rep = case["packets"]
        check(
            "ARP 应答匹配请求的 IPv4 地址",
            req["op"] == "request"
            and rep["op"] == "reply"
            and req["who"] == rep["who"]
            and bool(rep["mac"]),
        )
    elif lab_id == "07":
        end = 0
        for i, item in enumerate(case["fragments"]):
            check(
                "分片 " + str(i + 1) + " 起点连续且 MF 有效",
                item["offset8"] * 8 == end
                and item["mf"] == int(i + 1 < len(case["fragments"])),
            )
            end += item["payload"]
        check("重组总长度吻合", end == case["datagram_bytes"])
        metric("重组有效载荷", end, "B")
        body = bytes(i % 256 for i in range(end - case["udp_header_bytes"]))
        analysis = {
            "kind": "ipv4",
            "capture": "公开构造分片（public-input.json）",
            "datagrams": [
                {
                    "src": case["src"],
                    "dst": case["dst"],
                    "id": case["id"],
                    "ip_bytes": end,
                    "application_bytes": len(body),
                    "sha256": sha256(body).hexdigest(),
                    "parts": [
                        {
                            "frame": i,
                            "start": item["offset8"] * 8,
                            "end": item["offset8"] * 8 + item["payload"],
                            "more": bool(item["mf"]),
                        }
                        for i, item in enumerate(case["fragments"], 1)
                    ],
                }
            ],
        }
    elif lab_id == "08":
        lost = set(case["echo_requests"]) - set(case["echo_replies"])
        check(
            "DHCP 四步与一个缺失的 ICMP 序号可定位",
            case["dhcp"] == ["Discover", "Offer", "Request", "Ack"] and lost == {2},
        )
        metric(
            "ICMP 回应率",
            100 * len(case["echo_replies"]) / len(case["echo_requests"]),
            "%",
        )
    elif lab_id == "09":
        a, b, c = case["wire"]
        check(
            "SYN 在两端均消耗一个序号",
            [a[0], b[0], c[0]] == ["SYN", "SYN-ACK", "ACK"]
            and b[2] == a[1] + 1
            and c[2] == b[1] + 1,
        )
        analysis = {
            "kind": "tcp",
            "capture": "公开构造的双向 TCP 序号记录（public-input.json）",
            "flows": [
                {
                    "stream": 0,
                    "endpoints": ["192.0.2.10:40001", "198.51.100.10:80"],
                    "bases": [a[1], b[1]],
                    "syn_seen": [True, True],
                    "segments": case["relative_segments"],
                }
            ],
        }
    elif lab_id == "10":
        n = case["application_bytes"]
        check(
            "相同应用字节数下 UDP 首部为 8 字节",
            case["udp_length"] - n == 8 and case["tcp_payload_bytes"] == n,
        )
        metric(
            "TCP 首部占比",
            round(case["tcp_header_bytes"] / (n + case["tcp_header_bytes"]) * 100, 1),
            "%",
        )
    elif lab_id == "11":
        h = case["http"]
        check(
            "完整正文与 Content-Length 一致",
            h["status"] == 200
            and sum(len(x.encode()) for x in h["chunks"]) == h["content_length"],
        )
    elif lab_id == "12":
        found, missing, silent = case["queries"]
        check(
            "成功、名称不存在与无应答可区分",
            found["answers"] == 1
            and missing["rcode"] == "NXDOMAIN"
            and silent["rcode"] is None,
        )
    elif lab_id == "13":
        check(
            "控制连接完成且数据连接传输长度可核验",
            case["control"] == ["150", "226"]
            and sum(case["data_chunks"]) == case["expected_bytes"],
        )
    elif lab_id in {"14", "15", "16", "18"}:
        source = "本项目受控运行 · 公开字段复核"
        evidence_path = {
            "14": "experiments/evidence/mail/public-summary.json",
            "15": "experiments/evidence/web/queue.json",
            "16": "experiments/evidence/multicast/public-sequence.json",
            "18": "experiments/evidence/iris/browser/public-checks.json",
        }[lab_id]
        case = read_json(evidence_path)
        if lab_id == "14":
            check(
                "邮件计数与各封大小相符，UID 稳定",
                case["stat_count"] == len(case["bytes"]) == case["unique_ids"]
                and sum(case["bytes"]) == case["stat_bytes"]
                and case["stable_uids"],
            )
        elif lab_id == "15":
            check(
                "串行时第二个请求等待，并发时可提前完成",
                not case["serial_early"]
                and case["concurrent_early"]
                and case["serial_ms"] > case["concurrent_ms"],
            )
            metric("并发条件下第二请求耗时", case["concurrent_ms"], "ms")
        elif lab_id == "16":
            check(
                "同组收到各序号，异组保持为空",
                set(case["sent"]) == set(case["received"]) and case["other"] == [],
            )
            metric(
                "重复到达数", len(case["received"]) - len(set(case["received"])), "个"
            )
        else:
            a, b, final = case["states"]
            check(
                "会话 A 改变邻居数后保持自身输入与分类",
                a["controls"][1:] == final["controls"][1:]
                and a["controls"][0] != final["controls"][0]
                and a["prediction"] == final["prediction"],
            )
            check(
                "独立 B 会话观察到不同特征及分类",
                b["controls"][1:] != a["controls"][1:]
                and a["prediction"] != b["prediction"],
            )
    elif lab_id == "17":
        source = "本项目隔离链路 · 40 次新采测量复算"
        evidence_path = "network/evidence/shaping/measurements.jsonl"
        all_rows = [
            json.loads(line)
            for line in (ROOT / evidence_path).read_text(encoding="utf8").splitlines()
        ]
        case = {"observed": all_rows}
        check(
            "四组同内容下载各有十个完整配对编号",
            len(all_rows) == 40
            and len({r["sha256"] for r in all_rows}) == 1
            and all(
                {
                    r["pair"]
                    for r in all_rows
                    if r["server"] == server and r["rate_mbps"] == rate
                }
                == set(range(1, 11))
                for rate in (10, 20)
                for server in ("course", "reference")
            ),
        )
        for server in ("course", "reference"):
            for rate in (10, 20):
                values = []
                for i, r in enumerate(all_rows, 1):
                    if r["rate_mbps"] != rate or r["server"] != server or not r["ok"]:
                        continue
                    val = r["read_body_bytes"] * 8 / (r["total_ms"] * 1000)
                    values.append(val)
                    samples.append(
                        {
                            "bytes": r["read_body_bytes"],
                            "group": f"{server} {rate} Mbit/s",
                            "attempt": r["pair"],
                            "value": round(val, 4),
                            "unit": "Mbit/s",
                            "source": "measurements.jsonl",
                            "line": i,
                            "elapsed_ms": r["total_ms"],
                        }
                    )
                check(f"{server} {rate} 档每次完整成功", len(values) == 10)
                metric(
                    f"{server} {rate} 档中位有效吞吐",
                    round(median(values), 4),
                    "Mbit/s",
                )
        (output / "measurements.jsonl").write_bytes((ROOT / evidence_path).read_bytes())
    elif lab_id == "19":
        source = "本项目 ns-3 三节点仿真 · 应用回调读数复算"
        evidence_path = "experiments/evidence/wifi/cold/callbacks.csv"
        case = {
            "callbacks": list(
                csv.reader(
                    (ROOT / evidence_path).read_text(encoding="utf8").splitlines()
                )
            )
        }
        tx = {
            int(seq): int(t) for stage, seq, t, n in case["callbacks"] if stage == "TX"
        }
        rx = {
            int(seq): int(t) for stage, seq, t, n in case["callbacks"] if stage == "RX"
        }
        check(
            "回包序号与发送序号逐一匹配",
            set(tx) == set(rx) and bool(tx) and all(rx[s] >= t for s, t in tx.items()),
        )
        metric("首包往返", round((rx[0] - tx[0]) / 1000, 3), "ms")
    else:
        raise ValueError("未知实验")
    encoded = json.dumps(case, ensure_ascii=False, indent=2).encode()
    (output / "public-input.json").write_bytes(encoded)
    evidence = [
        {
            "member": evidence_path,
            "sha256": sha256((ROOT / evidence_path).read_bytes()).hexdigest(),
            "size": (ROOT / evidence_path).stat().st_size,
            "view": "public-input.json",
        }
    ]
    result = {
        "lab_id": lab_id,
        "version": lab["version"],
        "source": source,
        "assertions": checks,
        "metrics": metrics,
        "samples": samples,
        "observations": observations,
        "evidence": evidence,
        "note": "本次结果的适用范围见证据来源。构造样例用于解释协议，可在本地修改输入后重新计算。",
    }
    if analysis:
        result["packet_analysis"] = analysis
    (output / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab_id")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = replay(args.lab_id, args.output)
    print(json.dumps(result["assertions"], ensure_ascii=False))
    if not all(a["passed"] for a in result["assertions"]):
        raise SystemExit(1)
