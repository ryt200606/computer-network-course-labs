"""Render the report's paired HTTP measurements and ns-3 application callback RTTs."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import median

import matplotlib

matplotlib.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FormatStrFormatter, MultipleLocator

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "delivery" / "图表"
HTTP = "network/evidence/shaping"
WIFI = "experiments/evidence/wifi"
SERVERS = ("course", "reference")
MODES = ("cold", "traffic-warm", "arp-only")
COLORS = ("#164e60", "#905029")
MARKERS = ("o", "s")
WIDTH = 14 / 2.54
DPI = 300


def source(relative):
    data = (ROOT / relative).read_bytes()
    return {"path": relative, "sha256": hashlib.sha256(data).hexdigest()}


def recorded_metrics(relative):
    rows = json.loads((ROOT / relative).read_text(encoding="utf8"))["metrics"]
    return {row["label"]: row["value"] for row in rows}


def http_data(crosscheck=False):
    relative = HTTP + "/measurements.jsonl"
    rows = [
        json.loads(line)
        for line in (ROOT / relative).read_text(encoding="utf8").splitlines()
    ]
    measured = {}
    digests = set()
    for index, row in enumerate(rows, 1):
        server, rate, pair = row["server"], row["rate_mbps"], row["pair"]
        key = (server, rate, pair)
        if (
            key in measured
            or not row["ok"]
            or row["status"] != 200
            or row["total_ms"] <= 0
        ):
            raise ValueError("发现无效或重复的 HTTP 样本")
        if (
            row["read_body_bytes"] != row["expected_body_bytes"]
            or row["read_body_bytes"] != 8 * 1024**2
        ):
            raise ValueError("正文长度不匹配")
        digests.add(row["sha256"])
        rate_value = row["read_body_bytes"] * 8 / (1000 * row["total_ms"])
        if abs(rate_value - row["goodput_mbps"]) > 1e-5:
            raise ValueError("重新计算的有效吞吐与日志不符")
        measured[key] = {
            "line": index,
            "bytes": row["read_body_bytes"],
            "total_ms": row["total_ms"],
            "mbps": rate_value,
        }
    keys = {(s, h, p) for s in SERVERS for h in (10, 20) for p in range(1, 11)}
    if set(measured) != keys or len(digests) != 1:
        raise ValueError("40 次配对或正文摘要不完整")
    checks = recorded_metrics(HTTP + "/result.json") if crosscheck else None
    groups = {}
    for server in SERVERS:
        pairs = []
        for index in range(1, 11):
            low, high = (measured[server, h, index] for h in (10, 20))
            pairs.append(
                {
                    "pair": index,
                    "low": low,
                    "high": high,
                    "ratio": high["mbps"] / low["mbps"],
                }
            )
        stats = {
            "median_10": median(p["low"]["mbps"] for p in pairs),
            "median_20": median(p["high"]["mbps"] for p in pairs),
            "median_ratio": median(p["ratio"] for p in pairs),
        }
        for key, label in (
            ("median_10", "10 Mbit/s 整次请求吞吐中位数"),
            ("median_20", "20 Mbit/s 整次请求吞吐中位数"),
            ("median_ratio", "20/10 配对吞吐比中位数"),
        ):
            if (
                checks is not None
                and round(stats[key], 4) != checks[server + " · " + label]
            ):
                raise ValueError("HTTP 图面板与原验收记录不符")
        groups[server] = {"sample_pairs": pairs, **stats}
    return {
        "source": source(relative),
        "observation": "受控隔离网络实测",
        "formula": "应用正文完整字节数 × 8 / (整次请求耗时 ms × 1000)，单位 Mbit/s；按相同 server 与 pair 求 20/10 倍数，再取十个倍数的中位数。",
        "body_sha256": digests.pop(),
        "samples": len(rows),
        "pairs_per_server": 10,
        "groups": groups,
    }


def wifi_data(crosscheck=False):
    checks = recorded_metrics(WIFI + "/result.json") if crosscheck else None
    groups = []
    for run in (1, 2):
        for mode in MODES:
            prefix = mode if run == 1 else "run2-" + mode
            relative = f"{WIFI}/{prefix}/callbacks.csv"
            times = {"TX": {}, "RX": {}}
            with (ROOT / relative).open(encoding="utf8", newline="") as handle:
                for phase, seq, t, n in csv.reader(handle):
                    seq = int(seq)
                    if phase not in times or seq in times[phase] or int(n) != 1024:
                        raise ValueError("回调记录重复或应用长度异常")
                    times[phase][seq] = int(t)
            if set(times["TX"]) != set(range(5)) or set(times["RX"]) != set(range(5)):
                raise ValueError("每组必须有五次独立发收")
            samples = []
            for seq in range(5):
                tx, rx = times["TX"][seq], times["RX"][seq]
                if tx >= rx:
                    raise ValueError("模拟时间不递增")
                samples.append(
                    {"seq": seq, "tx_us": tx, "rx_us": rx, "rtt_ms": (rx - tx) / 1000}
                )
            first = samples[0]["rtt_ms"]
            later = median(s["rtt_ms"] for s in samples[1:])
            if checks is not None and (
                first != checks[prefix + " 首包 RTT"]
                or later != checks[prefix + " 后续包中位 RTT"]
            ):
                raise ValueError("无线 RTT 图面板与仿真验收记录不符")
            groups.append(
                {
                    "run": run,
                    "mode": mode,
                    "source": source(relative),
                    "samples": samples,
                    "first_ms": first,
                    "later_median_ms": later,
                }
            )
    return {
        "observation": "ns-3 仿真",
        "seed": 1,
        "run_values": [1, 2],
        "packets": 30,
        "formula": "同一序号的 RTT=(应用 RX 模拟时间 µs − 应用 TX 模拟时间 µs)/1000；seq=0 为每组首包，seq=1..4 为后续四包。",
        "groups": groups,
    }


def configure():
    available = {f.name for f in font_manager.fontManager.ttflist}
    fonts = [
        name
        for name in (
            "Microsoft YaHei",
            "Noto Sans CJK SC",
            "Source Han Sans CN",
            "SimHei",
        )
        if name in available
    ]
    if not fonts:
        raise RuntimeError("请安装简体中文无衬线字体后再绘制")
    plt.rcParams.update(
        {
            "font.family": fonts[0],
            "font.size": 8.4,
            "axes.labelsize": 8.6,
            "axes.unicode_minus": False,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#566064",
            "axes.linewidth": 0.65,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "savefig.facecolor": "white",
        }
    )


def legend(fig, labels, y, points_only=False):
    handles = [
        Line2D(
            [0],
            [0],
            color=COLORS[i],
            marker=MARKERS[i],
            lw=1,
            ms=4,
            markerfacecolor="white" if i else COLORS[0],
            ls="none" if points_only else ("--" if i else "-"),
        )
        for i in range(2)
    ]
    fig.legend(
        handles,
        labels,
        loc="upper right",
        bbox_to_anchor=(0.98, y),
        frameon=False,
        ncol=2,
        columnspacing=1.1,
        handletextpad=0.4,
        handlelength=1.6,
        fontsize=8.2,
    )


def trace(axis, x, y, i):
    axis.plot(
        x,
        y,
        color=COLORS[i],
        lw=1,
        ls="--" if i else "-",
        marker=MARKERS[i],
        ms=3.7,
        markerfacecolor="white" if i else COLORS[0],
        markeredgewidth=0.9,
        zorder=3,
    )


def style(axis):
    axis.grid(axis="y", color="#dce1e2", lw=0.55, zorder=0)
    axis.tick_params(length=2.8, width=0.6, pad=3)


def http_figure(data, path):
    fig = plt.figure(figsize=(WIDTH, 10.6 / 2.54), dpi=DPI)
    gs = fig.add_gridspec(
        2, 2, left=0.115, right=0.975, top=0.775, bottom=0.16, hspace=0.95, wspace=0.32
    )
    fig.text(
        0.045, 0.968, "链路限速与应用有效吞吐", fontsize=13, weight="bold", va="top"
    )
    fig.text(
        0.045,
        0.889,
        "同一 8 MiB 正文，每个服务端 10 对",
        fontsize=8.2,
        color="#414a4e",
        va="top",
    )
    legend(fig, ("课程服务端", "参考服务端"), 0.92)
    for col, (rate, side) in enumerate(((10, "low"), (20, "high"))):
        ax = fig.add_subplot(gs[0, col])
        style(ax)
        ax.set_title(
            f"{'AB'[col]}   {rate} Mbit/s 限速",
            loc="left",
            fontsize=9.6,
            fontweight="bold",
            pad=12,
        )
        for i, server in enumerate(SERVERS):
            pairs = data["groups"][server]["sample_pairs"]
            trace(ax, range(1, 11), [p[side]["mbps"] for p in pairs], i)
        m = [data["groups"][s]["median_" + str(rate)] for s in SERVERS]
        ax.text(
            0,
            -0.32,
            f"中位数  {m[0]:.4f} / {m[1]:.4f}",
            transform=ax.transAxes,
            fontsize=7.9,
        )
        ax.set_xlim(0.65, 10.35)
        ax.set_xticks([1, 3, 5, 7, 10])
        ax.yaxis.set_major_locator(MultipleLocator(0.01 if col == 0 else 0.2))
        ax.yaxis.set_major_formatter(FormatStrFormatter("%.2f" if col == 0 else "%.1f"))
        if col == 0:
            ax.set_ylabel("有效吞吐 (Mbit/s)")
    ax = fig.add_subplot(gs[1, :])
    style(ax)
    ax.set_title(
        "C   同一轮次的高档 / 低档吞吐比",
        loc="left",
        fontsize=9.6,
        fontweight="bold",
        pad=8,
    )
    for i, server in enumerate(SERVERS):
        pairs = data["groups"][server]["sample_pairs"]
        trace(ax, range(1, 11), [p["ratio"] for p in pairs], i)
    ax.set_xlim(0.65, 10.35)
    ax.set_xticks(range(1, 11))
    ax.set_xlabel("配对轮次")
    ax.set_ylabel("配对比 (倍)")
    ax.yaxis.set_major_locator(MultipleLocator(0.02))
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.2f"))
    m = [data["groups"][s]["median_ratio"] for s in SERVERS]
    ax.text(
        1,
        1.075,
        f"中位数  {m[0]:.4f} / {m[1]:.4f}",
        transform=ax.transAxes,
        ha="right",
        fontsize=7.8,
    )
    fig.text(
        0.045,
        0.022,
        "数据源  network/evidence/shaping/measurements.jsonl",
        fontsize=7.5,
        color="#484e50",
    )
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def wifi_figure(data, path):
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 7.7 / 2.54), dpi=DPI)
    fig.subplots_adjust(left=0.205, right=0.965, top=0.705, bottom=0.22, wspace=0.32)
    fig.text(
        0.045,
        0.97,
        "三种预热条件下的应用往返时间",
        fontsize=13,
        weight="bold",
        va="top",
    )
    fig.text(
        0.045,
        0.865,
        "ns-3 仿真  ·  固定 seed=1  ·  每组 5 包",
        fontsize=8.2,
        va="top",
        color="#414a4e",
    )
    legend(fig, ("Run 1", "Run 2"), 0.9, points_only=True)
    for col, (ax, key) in enumerate(zip(axes, ("first_ms", "later_median_ms"))):
        ax.set_title(
            ("A   首包 (seq=0)", "B   后四包中位数")[col],
            fontsize=9.6,
            fontweight="bold",
            loc="left",
            pad=9,
        )
        ax.grid(axis="x", color="#dce1e2", lw=0.55)
        ax.tick_params(length=2.5, width=0.6, pad=3)
        ax.set_ylim(-0.52, 2.53)
        ax.set_yticks(
            [2, 1, 0],
            ["冷启动", "流量预热", "仅 ARP 预热"] if not col else ["", "", ""],
        )
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("应用 RTT (ms)")
        if col == 0:
            ax.set_xlim(-0.35, 16.3)
            ax.set_xticks([0, 5, 10, 15])
        else:
            ax.set_xlim(0.47925, 0.48405)
            ax.set_xticks([0.480, 0.482, 0.484])
            ax.xaxis.set_major_formatter(FormatStrFormatter("%.3f"))
        for row in data["groups"]:
            i = row["run"] - 1
            y = 2 - MODES.index(row["mode"]) + (0.18 if i == 0 else -0.18)
            val = row[key]
            ax.plot(
                val,
                y,
                ls="none",
                marker=MARKERS[i],
                ms=4.3,
                mec=COLORS[i],
                mfc=COLORS[i] if i == 0 else "white",
                mew=1,
                zorder=3,
            )
            toleft = col == 0 and val > 11
            ax.annotate(
                f"{val:.3f}",
                (val, y),
                xytext=(-5 if toleft else 5, 0),
                textcoords="offset points",
                ha="right" if toleft else "left",
                va="center",
                fontsize=7.6,
                color="#293337",
            )
    fig.text(
        0.045,
        0.025,
        "数据源  experiments/evidence/wifi/ 各场景 callbacks.csv",
        fontsize=7.5,
        color="#484e50",
    )
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=OUT,
        help="destination for PNGs and figure-data.json",
    )
    parser.add_argument(
        "--cross-check",
        action="store_true",
        help="also compare with the two full local acceptance result.json files",
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    http, wifi = http_data(args.cross_check), wifi_data(args.cross_check)
    configure()
    files = {}
    for name, data, draw in (
        ("17-限速配对.png", http, http_figure),
        ("19-无线RTT.png", wifi, wifi_figure),
    ):
        destination = args.output / name
        draw(data, destination)
        files[name] = {
            "dpi": DPI,
            "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        }
    result = {"http": http, "wifi": wifi, "rendered": files}
    (args.output / "figure-data.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        f'{http["samples"]} HTTP measurements; {wifi["packets"]} simulated request/reply pairs; 2 PNGs'
    )


if __name__ == "__main__":
    main()
