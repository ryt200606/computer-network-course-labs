"""Review original bytes and terminal transcripts without contacting any network."""

import re
import struct
from collections import Counter, defaultdict
from pathlib import PurePosixPath

from .packets import dhcp_cycle, fragments, ipv4, packets, streams, u16


def captured(evidence, name):
    return next(data for path, data in evidence.items() if PurePosixPath(path).name == name)


def transcript(evidence, name):
    return captured(evidence, name).decode("utf-8-sig").replace("\r", "")


def last_command(text, command):
    starts = list(re.finditer(r"(?im)^\w+[>#]" + command + r"\s*$", text))
    return text[starts[-1].end() :] if starts else ""


def review_cisco(lab_id, evidence, check, metric):
    if lab_id == "01":
        files = [
            "01B_无Console无Enable_重登.txt",
            "02B_无Console有Enable_重登.txt",
            "03B_有Console有Enable_重登.txt",
            "04B_有Console无Enable_重登.txt",
        ]
        for name, (console, enable) in zip(
            files, [(False, False), (False, True), (True, True), (True, False)]
        ):
            before, marker, after = transcript(evidence, name).partition("RouterA>en")
            passed = (
                bool(marker)
                and after.rstrip().endswith("RouterA#")
                and ("User Access Verification" in before) == console
                and ("password:" in after.lower()) == enable
            )
            check("重登时分别判定线路和特权模式提示：" + name[:3], passed, name + " · RouterA>en 前后")
    elif lab_id == "02":
        t = transcript(evidence, "02E_连通性复测.txt")
        before = last_command(transcript(evidence, "02C_管理地址和连通性.txt"), r"ping 172\.16\.10\.1")
        after = last_command(t, r"ping 172\.16\.10\.1")
        check(
            "同一管理网关探测经历不可达到恢复",
            "(0/5)" in before.split("1900A#")[0] and "(5/5)" in after.split("1900A#")[0],
            "02C / 02E · 172.16.10.1",
        )
        table = last_command(t, "show mac-address-table")
        ports = set(re.findall(r"\bEthernet (0/\d+)\s+Dynamic\b", table))
        check(
            "动态学习项分别指向两个具体端口", ports == {"0/4", "0/6"}, "02E 最后一次 show mac-address-table"
        )
    elif lab_id == "03":
        next_hops = {
            "A": {55: 20, 50: 20, 30: 20, 40: 20},
            "B": {55: 40, 50: 40, 10: 20, 15: 20},
            "C": {15: 40, 10: 40, 30: 40, 20: 40},
        }
        peer = {"A": {20: 2}, "B": {20: 1, 40: 2}, "C": {40: 1}}
        goals = {"A": {50, 55}, "B": {10, 15, 50, 55}, "C": {10, 15}}
        total = 0
        for router in next_hops:
            protocol = last_command(
                transcript(evidence, f"10_RIP_Router{router}_最终协议.txt"), "show ip protocol"
            )
            block = last_command(
                transcript(evidence, f"11_RIP_Router{router}_最终路由和探测.txt"), "show ip route"
            )
            observed = {
                int(n): (int(sub), int(end))
                for n, sub, end in re.findall(
                    r"(?m)^R\s+172\.16\.(\d+)\.0\s+\[\d+/\d+\]\s+via 172\.16\.(\d+)\.(\d+)", block
                )
            }
            required = {n: (s, peer[router][s]) for n, s in next_hops[router].items()}
            codes = set(re.findall(r"(?m)^([A-Z])\s+172\.16\.", block))
            protocols = re.findall(r'Routing Protocol is "(\w+)"', protocol)
            check(
                router + " 的末次启用协议与四条远端下一跳一致",
                protocols == ["rip"] and codes == {"C", "R"} and observed == required,
                f"10_RIP_Router{router} / 11_RIP_Router{router} · 最后一次命令输出",
            )
            responses = re.findall(
                r"(?ms)^Router"
                + router
                + r"#ping 172\.16\.(\d+)\.1\s*\n([^#]*?)Success rate is \d+ percent \((\d+)/(\d+)\)",
                block,
            )
            ok = {int(n) for n, _, good, count in responses if good == count == "5"}
            check(
                router + " 末次各指定目的地址均获五次应答",
                ok == goals[router] and len(responses) == len(ok),
                f"11_RIP_Router{router} · 目的网段 {sorted(ok)}",
            )
            total += sum(int(good) for _, _, good, _ in responses)
        metric("按目的地址重新计算的应答数", total, "次")
    else:
        upload = transcript(evidence, "15B_TFTP备份实际完成.txt")
        before = transcript(evidence, "17_TFTP恢复下载及最终确认前.txt")
        after = transcript(evidence, "18_接受最终y后_实际返回.txt")
        check(
            "备份上传已结束，下载和接受最终确认可分别定位",
            "upload to server done" in upload.lower()
            and "Loading '" in before
            and "! [OK]" in before
            and re.search(r"into Flash WITH erase\? \[yes/no\]\s*RouterA#\s*$", after, re.I) is not None,
            "15B、17、18 三份 CLI；此断言未涵盖 Flash 写后校验和冷启动。",
        )


def handshake(rows):
    syns = {}
    half = {}
    for p in rows:
        key = p.key()
        reverse = key[2:] + key[:2]
        if p.flags & 0x12 == 2:
            syns[key] = p
        elif p.flags & 0x12 == 0x12 and reverse in syns and (syns[reverse].seq + 1) & 0xFFFFFFFF == p.ack:
            half[reverse] = p
        elif p.flags & 0x12 == 0x10 and key in half and key in syns:
            if (half[key].seq + 1) & 0xFFFFFFFF == p.ack and p.seq == half[key].ack:
                return syns[key].frame, half[key].frame, p.frame
    return ()


def dns_key(p):
    d = p.data
    if p.proto != 17 or 53 not in (p.sport, p.dport) or len(d) < 17 or u16(d, 4) != 1:
        return None
    labels = []
    pos = 12
    while pos < len(d) and 0 < d[pos] < 64:
        size = d[pos]
        labels.append(d[pos + 1 : pos + size + 1].lower())
        pos += size + 1
    if pos + 5 > len(d) or d[pos] != 0:
        return None
    key = p.key() if p.dport == 53 else p.key()[2:] + p.key()[:2]
    return key, u16(d, 0), b".".join(labels), d[pos + 1 : pos + 5]


CAPTURES = {
    "05": "实验1-HTTP自抓.pcapng",
    "06": "实验2-ARP与以太网自抓.pcapng",
    "07": "实验3-UDP5000分片自抓.pcapng",
    "08": "W4-ICMP十次与TTL.pcapng",
    "09": "tcp.pcapng",
    "10": "实验6-TCP与UDP对照自抓.pcapng",
    "11": "实验7-受控HTTP自抓.pcapng",
    "12": "实验8-DNS自抓.pcapng",
    "13": "ftp-隔离实测.pcapng",
    "14": "mail-隔离实测.pcapng",
}


def review_capture(lab_id, evidence, check, metric):
    name = CAPTURES[lab_id]
    rows = list(packets(captured(evidence, name)))
    if lab_id in ("05", "11"):
        data = streams(rows)
        pairs = []
        codes = set()
        for key, msg in data.items():
            if not msg.startswith((b"GET ", b"HEAD ")):
                continue
            response = data.get(key[2:] + key[:2], b"")
            responses = re.findall(rb"HTTP/1\.[01] (\d{3})", response)
            codes.update(responses)
            if b"if-" in msg.lower() and b"304" in responses:
                pairs.append(key)
        required = {b"200", b"304"} if lab_id == "05" else {b"200", b"302", b"304", b"401"}
        check(
            "按双向 TCP 连接匹配条件请求及 304 应答",
            bool(pairs) and required <= codes,
            name + " · 同一四元组及反向；命中状态 " + ", ".join(s.decode() for s in sorted(codes)),
        )
    elif lab_id == "06":
        req = {}
        matched = []
        for p in rows:
            if not p.arp or len(p.data) < 28:
                continue
            d = p.data
            pair = (d[14:18], d[24:28])
            if u16(d, 6) == 1:
                req[pair] = p.frame
            elif u16(d, 6) == 2 and pair[::-1] in req:
                matched.append((req[pair[::-1]], p.frame, ipv4(pair[0])))
        check(
            "ARP 请求与反向应答通过协议地址成对关联",
            any(a == "192.0.2.1" for _, _, a in matched),
            f"{name} · 实际帧对 {matched[:4]}",
        )
    elif lab_id == "07":
        messages = fragments(rows)
        check(
            "按 IP 标识和字节偏移完整重组两份 5000 B UDP 载荷",
            len(messages) == 2
            and all(len(body) == 5000 for _, body in messages)
            and messages[0][1] == messages[1][1],
            name + " · 帧组 " + str([frames for frames, _ in messages]),
        )
        metric("完整重组数据报", len(messages), "个")
    elif lab_id == "08":
        requests = {}
        replies = set()
        expired = False
        for p in rows:
            d = p.data
            if p.proto != 1 or len(d) < 8:
                continue
            if d[0] == 8:
                requests[p.src, p.dst, d[4:8]] = (p, d[8:])
            if d[0] == 0:
                key = (p.dst, p.src, d[4:8])
                if key in requests and requests[key][1] == d[8:]:
                    replies.add(key)
            if d[:2] == b"\x0b\x00" and len(d) >= 36:
                ip = d[8:]
                start = 4 * (ip[0] & 15)
                key = ipv4(ip[12:16]), ipv4(ip[16:20]), ip[start + 4 : start + 8]
                expired |= key in requests and requests[key][0].ttl == 1
        series = Counter((src, dst, identity[:2]) for src, dst, identity in replies)
        check(
            "十次同标识 ICMP 请求与回显匹配且 TTL 引文指向原请求",
            max(series.values(), default=0) >= 10 and expired,
            name + " · 端点、标识、序号和正文交叉核对",
        )
        dhcp = dhcp_cycle(packets(captured(evidence, "W4-DHCP完整再申请.pcapng")))
        check("DHCP 状态转换按动态事务号和客户端地址匹配", bool(dhcp), f"W4-DHCP完整再申请.pcapng · {dhcp}")
    elif lab_id == "09":
        ids = handshake(rows)
        check("同一 TCP 流的 SYN/SYN-ACK/ACK 序号闭合", bool(ids), name + " · 匹配帧 " + str(ids))
    elif lab_id == "10":
        tcp = streams(rows)
        tcp_bodies = [v for k, v in tcp.items() if k[3] == 5106]
        udp_bodies = [p.data for p in rows if p.proto == 17 and p.dport == 5106]
        udp_bodies.extend(body for _, body in fragments(rows))
        check(
            "同一应用输入在 TCP 字节流和 UDP 报文中可匹配",
            bool(tcp_bodies) and any(body == b"".join(udp_bodies) for body in tcp_bodies),
            name + " · 按流重组并比较应用载荷",
        )
    elif lab_id == "12":
        queries = defaultdict(list)
        matched = []
        for p in rows:
            key = dns_key(p)
            if not key:
                continue
            if p.data[2] & 128:
                if queries[key]:
                    matched.append((queries[key].pop(0), p.frame))
            else:
                queries[key].append(p.frame)
        check(
            "DNS 应答与同端点、事务号、名称和类型的查询关联", bool(matched), f"{name} · 帧对 {matched[:12]}"
        )
        metric("归档查询应答匹配", len(matched), "对")
    elif lab_id == "13":
        data = streams(rows)
        control = [(k, v) for k, v in data.items() if k[1] == 21]
        valid = False
        for key, sv in control:
            cl = data.get(key[2:] + key[:2], b"")
            ports = [256 * int(a) + int(b) for a, b in re.findall(rb"227 [^\r\n]*?,(\d+),(\d+)\)", sv)]
            bodies = [v for k, v in data.items() if k[0] == key[0] and k[1] in ports and k[2] == key[2]]
            valid |= (
                b"RETR sample.bin" in cl
                and b"LIST" in cl
                and sv.count(b"226 ") >= 2
                and +any(v == bytes(range(256)) * 512 for v in bodies)
            )
        check(
            "PASV 响应端口关联 LIST、RETR 数据流，文件重组完整",
            valid,
            name + " · 按 TCP 序号重组，逐字节核对 131072 B 文件",
        )
    else:
        data = streams(rows)
        sent = [v for k, v in data.items() if k[3] == 25 and b"\r\ndata\r\n" in v.lower()]
        retrieved = [v for k, v in data.items() if k[1] == 110 and b"Message-ID:" in v]
        ids = {m.group(1) for v in sent for m in re.finditer(rb"(?im)^Message-ID:\s*(<[^>]+>)", v)}
        ok = any(identity in v and b"..Line beginning with a dot" in v for v in retrieved for identity in ids)
        check(
            "SMTP DATA 与 POP3 RETR 的 Message-ID 和点号转义一致",
            ok and any(b"..Line beginning with a dot" in msg for msg in sent),
            name + " · TCP 25 与 TCP 110 重组",
        )


def review(lab_id, evidence):
    if lab_id not in CAPTURES and lab_id not in {"01", "02", "03", "04"}:
        return None
    result = {"source": "原始终端回显和抓包字节复核", "assertions": [], "metrics": []}

    def check(label, passed, detail):
        result["assertions"].append({"label": label, "passed": bool(passed), "detail": detail})

    def metric(label, value, unit):
        result["metrics"].append({"label": label, "value": value, "unit": unit})

    try:
        (review_capture if lab_id in CAPTURES else review_cisco)(lab_id, evidence, check, metric)
    except (StopIteration, ValueError, KeyError, IndexError, struct.error) as err:
        check("该课题原始证据可解码", False, "原始记录缺失或截断：" + str(err))
    return result
