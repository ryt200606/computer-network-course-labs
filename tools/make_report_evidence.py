"""从公开字段、隔离实验抓包及仿真日志复核报告。运行 python -B tools/make_report_evidence.py --check 可只读核对。"""

import argparse
import csv
import hashlib
from io import StringIO
import json
import struct
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "delivery" / "复核数据"
PATH = ROOT / "network/evidence/netpath"
WIFI = ROOT / "experiments/evidence/wifi"
sys.path.insert(0, str(ROOT))

from network.packets import frames, ipv4, packets, streams, u16


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def http_timing():
    """报告第 05 题的原始记录来自 WSL eth0。公开版摘录帧号和相对时刻，只能复算时间差。"""
    source = OUT / "05-HTTP相对时刻.csv"
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = [(int(r["frame"]), int(r["relative_ns"])) for r in csv.DictReader(stream)]
    require([number for number, _ in rows] == [4, 6, 8] and rows[0][1] < rows[1][1] < rows[2][1],
            "05 帧号或时间顺序不符")
    return {
        "来源": source.relative_to(ROOT).as_posix(),
        "时标": "报告第 05 题所用 WSL eth0 抓包的相对时间，以首帧为原点。仅公开帧号和时间，不含原包。",
        "事件": [
            {"帧": number, "内容": label, "相对时间_ns": time, "距GET_ms": (time - rows[0][1]) / 1e6}
            for (number, time), label in zip(rows, ("GET", "状态行与完整首部", "正文到齐，响应重组完成"))
        ],
    }


def network_path():
    java = json.loads((PATH / "java.json").read_text("utf8"))
    answer = (PATH / "dns-answer.txt").read_text("utf8").strip()
    observations = {}
    for side in ("client", "server"):
        raw = (PATH / f"{side}-path.pcap").read_bytes()
        rows = list(packets(raw))
        frame = {p.frame: p for p in rows}
        arp, reply, query, dns, syn, syn_ack, ack, req = (frame[n] for n in range(1, 9))
        require(arp.arp and reply.arp and arp.data[24:28] == reply.data[14:18], "ARP 目标与应答不符")
        question = b"\x05files\x06course\x04test\x00\x00\x01\x00\x01"
        offset = 12 + len(question)
        require(query.dport == dns.sport == 53 and query.sport == dns.dport
                and query.data[:2] == dns.data[:2] and query.data[12:offset] == dns.data[12:offset] == question
                and dns.data[offset:offset + 6] == bytes.fromhex("c00c00010001")
                and ipv4(dns.data[offset + 12:offset + 16]) == answer == syn.dst, "DNS 应答与连接目标不符")
        reverse = (syn.dst, syn.dport, syn.src, syn.sport)
        require((syn.flags, syn_ack.flags, ack.flags) == (2, 18, 16)
                and syn.key() == ack.key() == req.key() and syn_ack.key() == reverse
                and syn.seq + 1 == syn_ack.ack == ack.seq == req.seq
                and syn_ack.seq + 1 == ack.ack == req.ack, "TCP 握手不匹配")
        request = req.data.decode("ascii").split("\r\n")
        host = next(line[6:] for line in request if line.startswith("Host: "))
        parts = [p for p in rows if p.proto == 6 and p.key() == reverse and p.data]
        headers, body = streams(parts)[reverse].split(b"\r\n\r\n", 1)
        require(host == f"{answer}:{syn.dport}" and request[0] == "GET /payload.bin HTTP/1.1"
                and parts[0].data.startswith(b"HTTP/1.1 200 OK\r\n")
                and f"Content-Length: {len(body)}".encode() in headers.split(b"\r\n")
                and java["ok"] and java["status"] == 200 and digest(body) == java["sha256"]
                and len(body) == java["read_body_bytes"] == java["expected_body_bytes"], "HTTP 重组与 Java 记录不符")
        eth = next(f for number, link, f in frames(raw) if number == syn.frame and link == 1)
        observations[side] = {
            "ARP请求和应答帧": [arp.frame, reply.frame], "ARP查询地址": ipv4(arp.data[24:28]),
            "DNS帧": [query.frame, dns.frame], "DNS事务号": "0x" + query.data[:2].hex(),
            "握手帧": [syn.frame, syn_ack.frame, ack.frame], "SYN四元组": syn.key(),
            "IPv4标识": f"0x{syn.ip_id:04x}", "初始序号": syn.seq, "TTL": syn.ttl,
            "源MAC": eth[6:12].hex(":"), "目的MAC": eth[:6].hex(":"),
            "请求帧": req.frame, "请求行": request[0], "Host": host,
            "状态行帧": parts[0].frame, "状态行": headers.split(b"\r\n")[0].decode("ascii"),
            "正文收齐帧": parts[-1].frame, "响应载荷段数": len(parts), "实收_B": len(body),
            "正文 SHA-256": digest(body),
        }
    c, s = observations["client"], observations["server"]
    require(all(c[k] == s[k] for k in ("DNS事务号", "SYN四元组", "IPv4标识", "初始序号"))
            and c["TTL"] == s["TTL"] + 1 and c["目的MAC"] != s["目的MAC"], "转发前后指纹不符")
    return {
        "来源": "network/evidence/netpath 内两份 *-path.pcap、dns-answer.txt 与 java.json",
        "执行顺序": "脚本先用 dig 查询 files.course.test，再以返回的 IP 拼接 Java 请求 URL。DNS 查询和 HTTP 请求分属不同事务。",
        "A记录": answer, "双端记录": observations, "Java": java,
    }


def summary(values):
    return {label: round(fn(values), 8) for label, fn in (("最小", min), ("中位", median), ("最大", max))}


def rate_pairs():
    path = ROOT / "network/evidence/shaping/measurements.jsonl"
    rates, digests = {}, set()
    for line, entry in enumerate(path.read_text("utf8").splitlines(), 1):
        row = json.loads(entry)
        key = row["server"], row["pair"], row["rate_mbps"]
        require(key not in rates and row["ok"] and row["status"] == 200 and row["total_ms"] > 0
                and row["read_body_bytes"] == row["expected_body_bytes"] == 8 * 1024**2, f"样本异常 {key}")
        digests.add(row["sha256"])
        mbps = row["read_body_bytes"] * 8 / (1000 * row["total_ms"])
        require(abs(mbps - row["goodput_mbps"]) < 1e-5, f"第 {line} 行吞吐量不符")
        rates[key] = line, row["total_ms"], mbps
    require(len(digests) == 1 and len(rates) == 40, "下载样本不全或正文摘要不一致")
    results = {
        "来源": path.relative_to(ROOT).as_posix(), "来源 SHA-256": digest(path.read_bytes()),
        "正文 SHA-256": digests.pop(), "样本数": len(rates),
        "计算": "实收正文字节数 × 8 ÷ 整次请求耗时（ms）÷ 1000。同服务器同轮先算高低档比，再求十对的中位数。",
    }
    pairs = []
    for server in ("course", "reference"):
        group = []
        for pair in range(1, 11):
            low, high = (rates[server, pair, rate] for rate in (10, 20))
            group.append({"服务器": server, "配对号": pair, "低档原始行": low[0], "高档原始行": high[0],
                          "低档耗时_ms": low[1], "高档耗时_ms": high[1], "10档_Mbit/s": low[2],
                          "20档_Mbit/s": high[2], "同轮高低档比": high[2] / low[2]})
        results[server] = {k: summary([r[k] for r in group])
                           for k in ("10档_Mbit/s", "20档_Mbit/s", "同轮高低档比")}
        pairs.extend(group)
    return results, pairs


def first_echo(raw):
    """读取本组 ns-3 的小端微秒 pcap。只接受该实验的两种 Radiotap MCS 布局和 QoS Data。"""
    require(raw[:4] == bytes.fromhex("d4c3b2a1"), "预期小端微秒格式 pcap")
    offset, found = 24, {}
    for number, link, packet in frames(raw):
        sec, us, size, _ = struct.unpack_from("<IIII", raw, offset)
        offset += 16 + size
        require(link == 127, "预期带 Radiotap 的无线帧")
        length, present = struct.unpack_from("<HI", packet, 2)
        mac = packet[length:]
        if mac[:2] != b"\x88\x00" or mac[26:34] != bytes.fromhex("aaaa030000000800"):
            continue
        ip = mac[34:]
        if ip[:1] != b"\x45" or ip[9] != 17:
            continue
        src, dst, n = struct.unpack_from("!HHH", ip, 20)
        if 9 not in (src, dst) or n != 1032 or ip[28:32] != bytes(4):
            continue
        require((present, length) in ((0x8000B, 25), (0x8006B, 27)) and packet[length - 3] & 2,
                "首包 Radiotap 的 MCS 位置或已知标志不符")
        require(struct.unpack_from("<Q", packet, 8)[0] == sec * 10**6 + us, "TSFT 与抓包时标不一致")
        direction = "去程" if dst == 9 else "回程"
        require(direction not in found, "出现重复首包，需检查重传")
        found[direction] = (number, sec * 10**6 + us, packet[length - 1], digest(ip[:u16(ip, 2)]))
    require(set(found) == {"去程", "回程"}, "未找到序号 0 的请求及应答")
    return found


PHASES = ("发送前", "去程", "服务器收发间隔", "回程")
MODES = {"arp-only": "仅预填 ARP", "traffic-warm": "先交换 UDP"}


def wireless():
    rows = []
    for run in (1, 2):
        for mode, label in MODES.items():
            directory = WIFI / (("" if run == 1 else "run2-") + mode)
            events = [(event, int(t)) for event, seq, t, size in csv.reader(
                (directory / "callbacks.csv").read_text("utf8").splitlines()
            ) if seq == "0" and size == "1024"]
            require([e for e, t in events] == ["TX", "RX"], "首包回调缺失或重复")
            tx, rx = (t for _, t in events)
            c, s = (first_echo((directory / f"wifi-{node}-0.pcap").read_bytes()) for node in (0, 1))
            require(all(c[side][2:] == s[side][2:] for side in c), "双端报文或 MCS 不匹配")
            four = (c["去程"], s["去程"], s["回程"], c["回程"])
            stamps = [p[1] for p in four]
            require(tx <= stamps[0] and stamps == sorted(stamps) and rx == stamps[-1], "回调与无线时刻不符")
            row = {"运行": run, "条件": label, "子目录": directory.name, "序号": 0, "应用TX_us": tx}
            for name, p in zip(("客户端发", "服务器收", "服务器发", "客户端收"), four):
                row[name + "帧"] = p[0]
                row[name + "_us"] = p[1]
            row.update({"应用RX_us": rx, "去程MCS": c["去程"][2], "回程MCS": c["回程"][2]})
            for name, start, end in zip(PHASES, [tx] + stamps[:-1], stamps):
                row[name + "_us"] = end - start
            row["RTT_ms"] = (rx - tx) / 1000
            rows.append(row)
    for a, b in zip(rows[:2], rows[2:]):
        require(all(a[k] == b[k] for k in a if k not in ("运行", "子目录")), "两轮不同，不能合并为一图")
    diff = {phase: rows[0][phase + "_us"] - rows[1][phase + "_us"] for phase in PHASES}
    return {
        "来源": "experiments/evidence/wifi 下各子目录 callbacks.csv、wifi-0-0.pcap、wifi-1-0.pcap",
        "时标": "ns-3 仿真微秒。收发时刻取双端 Radiotap 抓包，序号 0、UDP 端口 9、应用负载 1024 B。",
        "解释": "服务器收发间隔包含等待发射的时间。这两轮中 MCS 随预热方式变化。固定档补测单独见 experiments/evidence/wifi-rate-control。",
        "仅预填ARP减先交换UDP_us": diff, "首包差_us": sum(diff.values()),
        "去回程差占比_pct": round((diff["去程"] + diff["回程"]) * 100 / sum(diff.values()), 4),
        "两轮首包": rows,
    }


def plot(rows):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import font_manager, pyplot as plt
    from matplotlib.patches import Rectangle

    available = {font.name for font in font_manager.fontManager.ttflist}
    font = next((f for f in ("SimSun", "宋体", "Songti SC", "STSong", "Noto Serif CJK SC",
                             "Source Han Serif CN", "Microsoft YaHei", "Noto Sans CJK SC", "SimHei")
                 if f in available), None)
    require(font, "请安装宋体或思源宋体后绘图")
    plt.rcParams.update({"font.family": font, "font.size": 10.5, "text.color": "black",
                         "axes.unicode_minus": False, "axes.facecolor": "white",
                         "xtick.color": "black", "ytick.color": "black"})
    fig = plt.figure(figsize=(15.3 / 2.54, 5.7 / 2.54), facecolor="white", dpi=300)
    ax = fig.add_axes([.216, .155, .757, .655])
    ax.set_xlim(0, 1.59)
    ax.set_ylim(-.48, 3.48)
    ax.set_yticks([3, 2, 1, 0], PHASES)
    ax.set_xticks([0, .5, 1, 1.5], ["0", "0.5", "1.0", "1.5 ms"])
    ax.tick_params(length=0, pad=5)
    ax.spines[:].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#d4d4d4", linewidth=.55)
    for i, (row, color) in enumerate(zip(rows[:2], ("#393939", "#cfcfcf"))):
        require(row["去程MCS"] == row["回程MCS"], "双向 MCS 不同，必须分别标注")
        x = .025 + .496 * i
        style = dict(facecolor=color, edgecolor="#303030", linewidth=.35)
        fig.add_artist(Rectangle((x, .891), .025, .055, transform=fig.transFigure, **style))
        fig.text(x + .038, .918, f"{row['条件']}（MCS {row['去程MCS']}）", va="center")
        fig.text(x + .455, .918, f"RTT {row['RTT_ms']:.3f} ms", ha="right", va="center")
        for index, phase in enumerate(PHASES):
            y = 3 - index + (.20 if i == 0 else -.20)
            value = row[phase + "_us"] / 1000
            ax.barh(y, value, height=.26, zorder=2, **style)
            ax.text(value + .026, y, f"{value:.3f}", va="center",
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.4))
    fig.savefig(OUT / "19-首包RTT分解.png", dpi=300, facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-plot", action="store_true", help="仅用 Python 标准库复算，不绘图")
    parser.add_argument("--check", action="store_true", help="仅使用标准库，逐项核对复算结果，不写文件、不绘图")
    args = parser.parse_args()
    timing, network = http_timing(), network_path()
    rates, pairs = rate_pairs()
    wifi = wireless()
    results = {"05 HTTP 时刻": timing, "06、09、11、12 跨层对照": network,
               "17 限速配对": rates, "19 首包 RTT": wifi}
    files = {"复核结果.json": json.dumps(results, ensure_ascii=False, indent=2) + "\n"}
    for name, records in [("17-限速配对.csv", pairs), ("19-首包四时刻.csv", wifi["两轮首包"])]:
        f = StringIO()
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
        files[name] = "\ufeff" + f.getvalue()
    if args.check:
        for name, text in files.items():
            require((OUT / name).read_text("utf8") == text, f"复核不一致 {name}")
    else:
        OUT.mkdir(exist_ok=True, parents=True)
        if not args.no_plot:
            plot(wifi["两轮首包"])
        for name, text in files.items():
            (OUT / name).write_text(text, encoding="utf8", newline="\n")
    print(f"已复核第 05 题摘录时间差、双端路径、{len(pairs) * 2} 次下载及 {len(wifi['两轮首包'])} 组无线首包。")


if __name__ == "__main__":
    main()
