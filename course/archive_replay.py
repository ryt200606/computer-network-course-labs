"""Offline exercises. Raw archive members stay in the local archive."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from statistics import median
from .archive import digest, read_evidence
from .catalog import lesson


def decoded(raw):
    return (
        raw.decode("utf-8-sig", errors="replace")
        .replace("\r\r\n", "\n")
        .replace("\r\n", "\n")
    )


def field_rows(text, source):
    header, capture = [], ""
    for line_no, line in enumerate(text.splitlines(), 1):
        if line.startswith("# "):
            capture = line[2:].split(" | ")[0]
            header = []
            continue
        separator = "\t" if "\t" in line else "|"
        columns = line.split(separator)
        if columns[0] == "frame.number":
            header = columns
        elif header and len(columns) == len(header) and columns[0].isdigit():
            values = dict(zip(header, columns))
            # Do not carry authentication fields or unstructured payloads into the viewer.
            values = {
                k: v
                for k, v in values.items()
                if v
                and k
                not in (
                    "http.authorization",
                    "ftp.request.arg",
                    "ftp.response.arg",
                    "http.request.full_uri",
                    "_ws.col.info",
                    "data.data",
                    "http.cookie",
                    "http.set_cookie",
                )
            }
            yield {
                "source": source,
                "line": line_no,
                "capture": capture,
                "frame": int(columns[0]),
                "fields": values,
            }


def redact(line):
    if re.search(r"(?i)\b(password|secret|authorization|cookie|pass)\b", line):
        return "〔认证字段已省略〕"
    return re.sub(
        r"(?i)[A-Z]:\\(?:Users|Documents and Settings)\\[^\\\s]+", "<本机目录>", line
    )


def replay(lab_id, outdir):
    lab = lesson(lab_id)
    folder = Path(outdir)
    folder.mkdir(parents=True, exist_ok=True)
    inputs = read_evidence(lab)
    texts, names, sources, observations = {}, {}, [], []
    for i, (name, raw) in enumerate(inputs.items(), 1):
        suffix = Path(name).suffix.lower()
        binary = suffix in (".pcap", ".pcapng")
        source = f"e{i:02d}-{Path(name).stem}.txt"
        item = {"member": name, "sha256": digest(raw), "size": len(raw), "view": None}
        if not binary:
            original = decoded(raw)
            texts[name] = original
            preview = "\n".join(redact(line) for line in original.splitlines()) + "\n"
            (folder / source).write_text(preview, encoding="utf-8")
            item["view"] = source
            names[name] = source
            for row in field_rows(preview, source):
                observations.append(row)
        sources.append(item)

    assertions, metrics, samples = [], [], []

    def check(label, condition, detail):
        assertions.append(
            {"label": label, "passed": bool(condition), "detail": str(detail)}
        )

    def metric(label, value, unit):
        metrics.append({"label": label, "value": value, "unit": unit})

    def find(suffix):
        return next((v for n, v in texts.items() if n.endswith(suffix)), "")

    def match_files(needle):
        return [(n, v) for n, v in texts.items() if needle in n]

    whole = "\n".join(texts.values())
    evidence_note = ""
    if lab_id == "01":
        sessions = match_files("_重登.txt")
        check(
            "四种认证条件均有独立重登记录",
            len(sessions) == 4 and all("RouterA>" in t for _, t in sessions),
            f"{len(sessions)} 份 Console 记录",
        )
        check(
            "启动和保存操作可定位",
            "copy" in find("01B_配置保存.txt").lower() and bool(find("01_重启后.txt")),
            "分别查阅配置保存与重启后记录",
        )
    elif lab_id == "02":
        check(
            "复测从不可达转为五次可达",
            "(0/5)" in find("02C_管理地址和连通性.txt")
            and "(5/5)" in find("02E_连通性复测.txt"),
            "以相同目的地址对应的两份探测为证",
        )
        learned = re.search(
            r"Number of dynamic addresses\s*:\s*(\d+)", find("02E_连通性复测.txt")
        )
        check(
            "动态 MAC 表可核对", learned and int(learned[1]) == 2, "最后一份 MAC 地址表"
        )
        if learned:
            metric("已学习地址", int(learned[1]), "条")
    elif lab_id == "03":
        totals = []
        for n, t in match_files("最终路由和探测.txt"):
            block = t.lower().rsplit("show ip route", 1)[-1]
            counts = [
                (int(a), int(b))
                for a, b in re.findall(
                    r"success rate is \d+ percent \((\d+)/(\d+)\)", block
                )
            ]
            totals.extend(counts)
            check(
                Path(n).stem,
                bool(counts)
                and all(a == b == 5 for a, b in counts)
                and bool(re.search(r"(?m)^r\s+172\.", block)),
                f"{counts}；核对末次路由表",
            )
        metric("最终探测应答", sum(a for a, _ in totals), "次")
    elif lab_id == "04":
        check(
            "下载与最终确认有记录",
            "[ok]" in whole.lower() and "into flash with erase" in whole.lower(),
            "定位下载回显和最终确认",
        )
        evidence_note = "Flash 写后校验缺少独立回显；该项保留为未验证。"
    elif lab_id == "05":
        statuses = {r["fields"].get("http.response.code") for r in observations}
        check(
            "条件请求两次响应",
            {"200", "304"} <= statuses,
            "原始字段表的 http.response.code",
        )
    elif lab_id == "06":
        arp = next(
            (r["fields"] for r in observations if r["fields"].get("arp.opcode") == "2"),
            {},
        )
        http = next(
            (
                r["fields"]
                for r in observations
                if r["fields"].get("http.request.uri") == "/"
            ),
            {},
        )
        check(
            "出站帧交给网关",
            arp
            and http
            and arp.get("eth.src") == http.get("eth.dst")
            and arp.get("arp.src.proto_ipv4") != http.get("ip.dst"),
            "比较 ARP 应答源 MAC 和 HTTP 帧目的 MAC",
        )
    elif lab_id == "07":
        lengths = {r["fields"].get("ip.reassembled.length") for r in observations}
        check(
            "重组后 UDP 数据报长度", "5008" in lengths, "UDP 首部 8 B 和应用数据 5000 B"
        )
    elif lab_id == "08":
        check(
            "ICMP 和 DHCP 均有原始抓包",
            sum(n.endswith(".pcapng") for n in inputs) == 2,
            "两份抓包分别保存探测与租约交换",
        )
    elif lab_id == "09":
        groups = {}
        for r in observations:
            f = r["fields"]
            groups.setdefault((r["capture"], f.get("tcp.stream")), []).append(
                f.get("tcp.flags")
            )
        check(
            "同一流的三次握手",
            any(
                all(x in flags for x in ("0x0002", "0x0012", "0x0010"))
                for flags in groups.values()
            ),
            "按抓包与 tcp.stream 分组",
        )
    elif lab_id == "10":
        tcp = [r for r in observations if r["fields"].get("tcp.len") == "1000"]
        udp = [r for r in observations if r["fields"].get("udp.length") == "1008"]
        check(
            "相同应用字节数可对照",
            bool(tcp and udp),
            "TCP 载荷 1000 B，对应 UDP 数据报 1008 B",
        )
        if tcp and udp:
            metric("TCP 数据帧长度", int(tcp[0]["fields"]["frame.len"]), "B")
            metric("UDP 数据帧长度", int(udp[0]["fields"]["frame.len"]), "B")
    elif lab_id == "11":
        t = find("实验7-受控HTTP客户端.txt")
        check(
            "受控缓存和长响应",
            "304 Not Modified" in t
            and 'ETag: "lab-v1"' in t
            and "Long response: 5000" in t,
            "同一日志含 ETag、304 与长资源的读取字节数",
        )
    elif lab_id == "12":
        q = set()
        a = set()
        for r in observations:
            f = r["fields"]
            if not f.get("dns.id"):
                continue
            key = (
                r["capture"],
                f["dns.id"],
                f.get("dns.qry.name"),
                f.get("dns.qry.type"),
                tuple(sorted((f.get("ip.src", ""), f.get("ip.dst", "")))),
                tuple(sorted((f.get("udp.srcport", ""), f.get("udp.dstport", "")))),
            )
            (a if f.get("dns.flags.response", "").lower() in ("true", "1") else q).add(
                key
            )
        check("查询与应答能按会话匹配", len(q & a) > 0, f"匹配到 {len(q&a)} 种事务键")
        metric("有匹配应答的事务键", len(q & a), "组")
    elif lab_id == "13":
        expected = hashlib.sha256(bytes(range(256)) * 512).hexdigest()
        check(
            "RETR 实读内容与固定文件一致",
            f"bytes= 131072 sha256= {expected}" in find("ftp-客户端.txt"),
            expected,
        )
        evidence_note = "校园 FTP 的现场端点和登录资源尚未提供。"
    elif lab_id == "14":
        from email.parser import BytesParser
        from email import policy

        raw = next(v for n, v in inputs.items() if n.endswith(".eml"))
        message = BytesParser(policy=policy.default).parsebytes(raw)
        client = find("mail-客户端.txt")
        check(
            "投递与取回的 Message-ID 相同",
            str(message["Message-ID"]) in client and "POP RETR" in client,
            str(message["Message-ID"]),
        )
        check(
            "带点正文被还原",
            ".Line beginning with a dot" in message.get_content()
            and ".Line beginning with a dot" in client,
            "对照留档邮件和 POP 客户端正文",
        )
        evidence_note = "本地邮箱数据支持隔离链路验证，历史账户原始记录缺失。"
    elif lab_id == "15":
        for n, t in texts.items():
            count = len(re.findall(r"^PASS (?!\d+/\d+)", t, re.M))
            check(
                Path(n).stem, count == 13 and "PASS 13/13" in t, f"{count} 个协议用例"
            )
    elif lab_id == "16":
        check(
            "同组双向接收",
            all("RECEIVED" in find(f"QEMU-{s}同组.txt") for s in "AB"),
            "核对 A/B 客体接收回显",
        )
        check(
            "异组接收超时",
            "TIMEOUT" in find("QEMU-B异组.txt"),
            "数据帧与接收应用分别观测",
        )
        evidence_note = "这些采样来自同一宿主的两台 QEMU 客体。"
    elif lab_id == "17":
        for rate in (10, 20):
            n, t = next(
                (n, v) for n, v in texts.items() if n.endswith(f"measure-{rate}.log")
            )
            values = []
            for line_no, line in enumerate(t.splitlines(), 1):
                if not line.startswith("run="):
                    continue
                row = dict(part.split("=", 1) for part in line.split() if "=" in part)
                size = int(row["readBytes"])
                elapsed = float(row["totalMs"])
                goodput = size * 8 / (1000 * elapsed)
                values.append(goodput)
                samples.append(
                    {
                        "group": f"{rate} Mbit/s",
                        "attempt": int(row["run"]),
                        "bytes": size,
                        "elapsed_ms": elapsed,
                        "value": round(goodput, 6),
                        "unit": "Mbit/s",
                        "source": names[n],
                        "line": line_no,
                    }
                )
            check(
                f"{rate} Mbit/s 档五次完整交付",
                len(values) == 5
                and all(
                    r["bytes"] == 8388608
                    for r in samples
                    if r["group"] == f"{rate} Mbit/s"
                ),
                f"8 MiB，{len(values)} 次",
            )
            if values:
                metric(
                    f"{rate} Mbit/s 档中位有效吞吐", round(median(values), 6), "Mbit/s"
                )
        evidence_note = (
            "历史整形实验保存客户端、服务器和整形器日志。双点抓包属于新版现场场景。"
        )
    elif lab_id == "18":
        d = json.loads(find("Iris_K单变量结果.json"))
        rows = d["rows"]
        check(
            "同一输入只改变 K",
            [r["k"] for r in rows] == [1, 3, 15]
            and len({tuple(r["features_cm"]) for r in rows}) == 1,
            "K=1、3、15",
        )
        check(
            "预测均为 setosa",
            all(r["prediction"] == "setosa" and not r["app_exceptions"] for r in rows),
            "三次 AppTest",
        )
    else:
        for n, t in match_files("wifi-demo.log"):
            rtts = [float(v) for v in re.findall(r"RTT=([\d.]+) ms", t)]
            label = "预热" if "ARP预热" in n else "冷启动"
            check(
                label + "五次回包",
                len(rtts) == 5 and "result=PASS" in t,
                f"RTT {rtts} ms",
            )
            if rtts:
                metric(label + "首包 RTT", rtts[0], "ms")
        check(
            "指导书两节点收到单包",
            "Received one packet!" in find("/run.log"),
            "两端 CSV 可核对 1000 B 应用负载",
        )
        evidence_note = "RTT 是该 seed/run 的应用回调间隔。与双端链路时间戳分别解释。"
    result = {
        "lab_id": lab_id,
        "source": "历史归档回放",
        "version": lab["version"],
        "assertions": assertions,
        "metrics": metrics,
        "samples": samples,
        "observations": observations,
        "evidence": sources,
        "note": evidence_note,
    }
    try:
        from network.review import review
    except ModuleNotFoundError as exc:
        if exc.name not in ("network", "network.review"):
            raise
    else:
        refined = review(lab_id, inputs)
        if refined:
            for field in ("assertions", "metrics"):
                result[field].extend(refined.get(field, []))
        if lab_id in ("07","09"):
            from network.teaching import packet_lesson
            result["packet_analysis"]=packet_lesson(lab_id,inputs,observations)
    (folder / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从已校验的课程证据执行离线核验")
    parser.add_argument("lab_id")
    parser.add_argument("outdir", type=Path)
    args = parser.parse_args()
    result = replay(args.lab_id, args.outdir)
    print(json.dumps(result["assertions"], ensure_ascii=False))
    raise SystemExit(0 if all(a["passed"] for a in result["assertions"]) else 1)
