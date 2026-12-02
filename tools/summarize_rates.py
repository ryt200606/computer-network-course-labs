"""Recompute paired application goodput from the raw JSONL using only Python's standard library."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median


def summarize(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    groups = defaultdict(dict)
    samples = set()
    digests = set()
    for row in rows:
        server, rate, pair = row["server"], row["rate_mbps"], row["pair"]
        key = server, rate, pair
        if key in samples:
            raise ValueError(f"重复的运行 {key}")
        samples.add(key)
        goodput = None
        if row["ok"]:
            if (row["read_body_bytes"] != row["expected_body_bytes"] or
                    row["read_body_bytes"] != 8 * 1024 * 1024 or row["total_ms"] <= 0):
                raise ValueError(f"完整性或耗时不符 {key}")
            digests.add(row["sha256"])
            goodput = row["read_body_bytes"] * 8 / (row["total_ms"] * 1000)
            if abs(goodput - row["goodput_mbps"]) > 1e-5:
                raise ValueError(f"日志中的吞吐量与重新计算不一致 {key}")
        groups[server, rate][pair] = goodput
    if len(digests) != 1:
        raise ValueError("各次成功传输应为同一内容")
    for server in sorted({name for name, _ in groups}):
        rates = sorted(rate for name, rate in groups if name == server)
        if len(rates) != 2:
            raise ValueError(f"{server} 应有两个带宽档位")
        for rate in rates:
            measurements = groups[server,rate]
            good = [v for v in measurements.values() if v is not None]
            stat = f"{median(good):.4f}" if good else "无"
            print(f"{server:10} {rate:3} Mbit/s  成功 {len(good)}/{len(measurements)}  中位有效吞吐 {stat} Mbit/s")
        low, high = (groups[server,r] for r in rates)
        pairs = [high[p] / low[p] for p in sorted(low.keys() & high.keys()) if low[p] and high[p]]
        ratio = f"{median(pairs):.4f}" if pairs else "无"
        print(f"{server:10} 完整配对 {len(pairs)} 对  高低档配对吞吐比中位数 {ratio}")
    print("正文 SHA-256", digests.pop())


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[1] / "network/evidence/shaping/measurements.jsonl"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", default=default)
    summarize(parser.parse_args().path)
