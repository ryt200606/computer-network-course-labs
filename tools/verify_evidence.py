"""离线复核实验报告中可由公开记录直接验证的数字。只读，无第三方依赖。"""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = ROOT / "experiments/evidence"
NETWORK = ROOT / "network/evidence"
CHARTS = ROOT / "delivery/图表"
WIFI = EXPERIMENTS / "wifi"
CONTROL = EXPERIMENTS / "wifi-rate-control"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    try:
        return json.loads(path.read_bytes())
    except ValueError as exc:
        raise ValueError(f"{path.relative_to(ROOT)} JSON 格式错误，{exc}") from exc


def lines(path):
    rows = []
    for number, line in enumerate(path.read_text("utf-8").splitlines(), 1):
        try:
            rows.append(json.loads(line))
        except ValueError as exc:
            raise ValueError(f"{path.relative_to(ROOT)} 第 {number} 行，{exc}") from exc
    return rows


def rerun(script, *args):
    """复用抓包解析器，要求解析结果与随库发布的派生文件一致。"""
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", script, *args],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=60,
    )
    if result.returncode:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise ValueError(f"{script} 复算失败，{detail[-1][:400] if detail else result.returncode}")


def transfer(data):
    events = data["05 HTTP 时刻"]["事件"]
    a, b, c = (event["相对时间_ns"] for event in events)
    require([event["帧"] for event in events] == [4, 6, 8] and
            (a, b, c) == (1166835, 5343300, 54097181), "05 帧号或时标与报告不符")
    print(f"05  HTTP 时标摘录　GET 至首部 {(b-a)/1e6:.3f} ms，至正文收齐 {(c-a)/1e6:.3f} ms，"
          f"相差 {(c-b)/1e6:.3f} ms")

    # 另一轮独立实验，帧号从各自文件的首包算起。
    path = data["06、09、11、12 跨层对照"]
    client, server = (path["双端记录"][side] for side in ("client", "server"))
    for side in (client, server):
        require(side["DNS事务号"] == "0x79f7" and side["握手帧"] == [5, 6, 7] and
                side["SYN四元组"] == ["192.0.2.2", 50526, "198.51.100.2", 8081] and
                side["初始序号"] == 407005766 and side["IPv4标识"] == "0x7189",
                "综合讨论的 DNS 与 SYN 定位依据不符")
        require((side["请求帧"], side["状态行帧"], side["正文收齐帧"]) == (8, 10, 75) and
                side["响应载荷段数"] == 46 and side["实收_B"] == 65536, "双端响应分段与报告不符")
    require((client["TTL"], server["TTL"]) == (64, 63) and
            all(client[k] != server[k] for k in ("源MAC", "目的MAC")), "双端 TTL 或 MAC 变化不符")
    java = path["Java"]
    gap = java["total_ms"] - java["headers_ms"]
    require([round(v, 3) for v in (java["headers_ms"], java["total_ms"], gap)]
            == [36.445, 44.482, 8.037], "Java 客户端首部或正文耗时不符")
    print(f"综合讨论　两侧 SYN 匹配，TTL 64 → 63。各重组 46 段，65,536 B 正文摘要与 Java 一致，"
          f"首部可读至正文收齐 {gap:.3f} ms")


def applications():
    """公开字段可以核对记录之间的一致性，无法恢复未发布的原始会话。"""
    mail = load(EXPERIMENTS / "mail/public-summary.json")
    require(len(mail["bytes"]) == mail["stat_count"] == mail["unique_ids"] == 3 and
            sum(mail["bytes"]) == mail["stat_bytes"] == 843 and mail["stable_uids"] is True,
            "14 邮件摘要中的数量、字节总和或 UID 记录不符")
    print("14  邮件摘要　3 封共 843 B，3 个不同标识")

    for folder, platform, expected in [
        ("web", "Windows", [563.345, 12.842]), ("web-linux", "Linux", [554.967, 2.935]),
    ]:
        queue = load(EXPERIMENTS / folder / "queue.json")
        times = [round(queue[key], 3) for key in ("serial_ms", "concurrent_ms")]
        metrics = load(EXPERIMENTS / folder / "result.json")["metrics"]
        require(times == expected == [v["value"] for v in metrics] and queue["workers"] == 4 and
                queue["serial_early"] is False and queue["concurrent_early"] is True,
                f"15 {platform} 排队时间或完成顺序不符")
        print(f"15  {platform} 第二个请求　单线程 {times[0]:.3f} ms，四线程 {times[1]:.3f} ms")

    group = load(EXPERIMENTS / "multicast/public-sequence.json")
    require(group["sent"] == group["received"] == [1, 0, 1, 2, 3, 4, 5, 6, 7] and
            group["other"] == [], "16 独立序号对照的收发序列不符")
    print("16  单机组播序列　同组 9 条，8 个不同序号，异组 0 条")


def successful(row, size, digest, label):
    require(row["ok"] is True and row["status"] == 200 and row["read_body_bytes"] == size and
            row["sha256"] == digest and 0 <= row["headers_ms"] <= row["first_body_ms"] <= row["total_ms"]
            and row["total_ms"] > 0, f"{label} 正文、摘要或时间顺序异常")
    mbps = size * 8 / (1000 * row["total_ms"])
    require(math.isclose(mbps, row["goodput_mbps"], abs_tol=1e-8), f"{label} 吞吐量不符")
    return mbps


def limits(chart):
    # 每次 TBF 设置之后，两个服务端各下载一次。按服务端、轮次和档位对照源图。
    source = NETWORK / "shaping/measurements.jsonl"
    digest = chart["body_sha256"]
    require(chart["source"]["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest(),
            "图 17-2 源数据摘要不符")
    rows = lines(source)
    states = load(NETWORK / "shaping/shaper.json")
    require(len(rows) == 40 and len(states) == 20, "17 正式下载或整形器记录缺失")
    for i, state in enumerate(states):
        rate = (10, 20, 20, 10)[i % 4]
        (tbf,) = state["state"]
        require(tbf["kind"] == "tbf" and tbf["root"] and state["rate_mbps"] == rate and
                tbf["options"]["rate"] * 8 == rate * 10**6 and
                all(row["rate_mbps"] == rate and row["pair"] == 1 + i // 2 for row in rows[2*i:2*i+2]),
                f"17 第 {i+1} 次整形设置与下载顺序不符")

    # 后四条样本只核对单次结果，不计入十轮统计。
    extra = lines(NETWORK / "custom-rates/measurements.jsonl")
    require(len(extra) == 4, "17 40/80 Mbit/s 补测应有 4 条记录")
    samples = {}
    for number, row in enumerate(rows + extra, 1):
        key = row["server"], row["pair"], row["rate_mbps"]
        require(key not in samples and row["expected_body_bytes"] == 8388608, f"17 重复或错误样本 {key}")
        mbps = successful(row, 8388608, digest, f"17 {key}")
        samples[key] = dict(line=number, bytes=8388608, total_ms=row["total_ms"], mbps=mbps)

    for server, target, high_rates in [
        ("course", (9.5133, 18.9163, 1.9877), (37.1179, 72.4775)),
        ("reference", (9.5106, 18.9390, 1.9902), (37.3547, 72.6745)),
    ]:
        pairs = []
        for i in range(1, 11):
            lo, hi = (samples[server, i, rate] for rate in (10, 20))
            pairs.append(dict(pair=i, low=lo, high=hi, ratio=hi["mbps"] / lo["mbps"]))
        group = chart["groups"][server]
        medians = (median(p["low"]["mbps"] for p in pairs), median(p["high"]["mbps"] for p in pairs),
                   median(p["ratio"] for p in pairs))
        require(group["sample_pairs"] == pairs and medians ==
                (group["median_10"], group["median_20"], group["median_ratio"]) and
                tuple(round(value, 4) for value in medians) == target, f"图 17-2 {server} 数据点或中位数不符")
        require(tuple(round(samples[server, 1, rate]["mbps"], 4) for rate in (40, 80)) == high_rates,
                f"17 {server} 高档补测数据不符")
        print(f"17  {server} 10 对　{medians[0]:.4f} → {medians[1]:.4f} Mbit/s，"
              f"同轮比值中位数 {medians[2]:.4f}")


def responses():
    folder = EXPERIMENTS / "http-delay"
    full, delay, unknown, short = (load(folder / f"{name}.jsonl")
                                   for name in ("complete", "header-delay", "unknown", "truncated"))
    first, timeout, last = lines(folder / "mixed.jsonl")
    for name, row in [("complete", full), ("header-delay", delay), ("unknown", unknown),
                      ("mixed 1", first), ("mixed 3", last)]:
        successful(row, 512, full["sha256"], f"17 {name}")
        require(row["expected_body_bytes"] == (-1 if name == "unknown" else 512),
                f"17 {name} 声明长度不符")
    require([round(v["first_body_ms"], 3) for v in (full, delay)] == [60.816, 367.221],
            "17 首个正文字节计时不符")
    require(short["status"] == 200 and short["expected_body_bytes"] == 512 and
            short["read_body_bytes"] == 256 and short["error"] == "body_length_mismatch" and
            short["ok"] is False and short["goodput_mbps"] is None, "17 截断响应须判失败且不计吞吐")
    require((first["attempt"], timeout["attempt"], last["attempt"]) == (1, 2, 3) and
            timeout["error"] == "SocketTimeoutException" and timeout["ok"] is False and
            timeout["read_body_bytes"] == 0 and timeout["goodput_mbps"] is None and
            [round(v["total_ms"], 3) for v in (first, timeout, last)] == [103.370, 611.200, 5.057],
            "图 17-4 回环复测与报告不符")
    print("17  补测　高档 4 次单列。未声明长度实收 512 B，截断 256/512 B，第二次超时后第三次成功")


def browser():
    records = load(EXPERIMENTS / "iris/browser/public-checks.json")
    states = [(s["session"], s["controls"], s["prediction"]) for s in records["states"]]
    require(states == [("A", [3, 5, 3, 1.5, 0.2], "setosa"), ("B", [5, 5, 3, 6.9, 2.5], "virginica"),
                       ("A after B", [1, 5, 3, 1.5, 0.2], "setosa")] and
            [c["passed"] for c in records["checks"]] == [True] * 3, "18 会话控件或预测记录不符")
    print("18  浏览器记录　会话 A 调整 K 前后均为 setosa，会话 B 为 virginica")


def callbacks(chart):
    groups = chart["groups"]
    require(len(groups) == 6 and chart["packets"] == 30, "图 19-2 缺失实验组或报文")
    for i, group in enumerate(groups):
        run, mode = 1 + i // 3, ("cold", "traffic-warm", "arp-only")[i % 3]
        source = WIFI / (("" if run == 1 else "run2-") + mode) / "callbacks.csv"
        require(group["run"] == run and group["mode"] == mode and
                group["source"]["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest(),
                f"图 19-2 第 {run} 轮 {mode} 源数据不符")
        times = {}
        for event, seq, stamp, size in csv.reader(source.read_text("utf-8").splitlines()):
            key = int(seq), event
            require(key not in times and size == "1024", f"{source.parent.name} 回调重复或长度错误")
            times[key] = int(stamp)
        require(len(times) == 10, f"{source.parent.name} 回调数不符")
        values = []
        for seq in range(5):
            tx, rx = times[seq, "TX"], times[seq, "RX"]
            values.append(dict(seq=seq, tx_us=tx, rx_us=rx, rtt_ms=(rx-tx)/1000))
        first = values[0]["rtt_ms"]
        later = median(v["rtt_ms"] for v in values[1:])
        require(values == group["samples"] and first == group["first_ms"] ==
                (6.756, .480, 2.920, 14.916, .480, 2.920)[i] and later == group["later_median_ms"] ==
                (.480 if mode == "traffic-warm" else .482), f"图 19-2 第 {run} 轮 {mode} RTT 不符")
        if mode != "cold":
            for name in ("callbacks.csv", "wifi-0-0.pcap", "wifi-1-0.pcap"):
                baseline = CONTROL / f"run-{run:02}" / "default" / mode / name
                require((source.parent / name).read_bytes() == baseline.read_bytes(),
                        f"19 第 {run} 轮 {mode} 默认策略无法复现 {name}")
    print("19  三条件共 30 对 Echo　两轮冷启动首包 6.756 和 14.916 ms，后四包中位数均为 0.482 ms")


def wireless(data):
    rerun("experiments/wireless/rate_control/verify.py")
    diff = data["仅预填ARP减先交换UDP_us"]
    require(diff == {"发送前": 0, "去程": 1212, "服务器收发间隔": 16, "回程": 1212} and
            sum(diff.values()) == 2440, "图 19-4 分段差值不符")
    fraction = 100 * (diff["去程"] + diff["回程"]) / sum(diff.values())
    rates = load(CONTROL / "summary.json")["rates"]
    for rate, arp, udp in [("default", 2920, 480), ("HtMcs0", 2920, 2912), ("HtMcs7", 480, 488)]:
        entry = rates[rate]
        require(entry["arp_only_us"] == [arp]*10 and entry["traffic_warm_us"] == [udp]*10 and
                entry["median_diff_us"] == arp - udp, f"19 {rate} 的配对差值不符")
    print(f"19  60 次仿真、180 份抓包、300 对 Echo　首包差值 +2440、+8、−8 μs，"
          f"默认策略去回程占差值 {fraction:.2f}%")


def main():
    rerun("tools/make_report_evidence.py", "--check")
    data = load(ROOT / "delivery/复核数据/复核结果.json")
    chart = load(CHARTS / "figure-data.json")
    for filename in ("17-限速配对.png", "19-无线RTT.png"):
        require(hashlib.sha256((CHARTS / filename).read_bytes()).hexdigest() ==
                chart["rendered"][filename]["sha256"], f"原始统计图 {filename} 与绘图清单不符")
    transfer(data)
    applications()
    limits(chart["http"])
    responses()
    browser()
    callbacks(chart["wifi"])
    wireless(data["19 首包 RTT"])


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"公开证据核验失败　{type(exc).__name__}  {exc}")
