"""Recompute the six packet analyses from selected fields, without network access."""
from collections import defaultdict
import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            require(None not in row and None not in row.values(), f"{path.name} 列数不符")
            yield {k: int(v) if v.isdecimal() else v for k, v in row.items()}


def frames(lab, expected):
    rows = list(read_rows(HERE / f"{lab}.csv"))
    require([r["frame"] for r in rows] == list(expected), f"{lab} 帧号、顺序或行数不符")
    return {r["frame"]: r for r in rows}


def response_times():
    f = frames("05", [4, 6, 8, 15, 17])
    require([r["event"] for r in f.values()] ==
            ["GET", "headers_200", "body", "conditional_GET", "headers_304"], "HTTP 事件顺序")
    source = HERE.parent / "复核数据" / "05-HTTP相对时刻.csv"
    times = [f[i]["relative_ns"] for i in (4, 6, 8)]
    require([(row["frame"], row["relative_ns"]) for row in read_rows(source)] ==
            list(zip((4, 6, 8), times)), "与原始时刻表不一致")
    start, header, end = times
    require(f[6]["content_length_B"] == f[8]["tcp_payload_B"] == 89, "正文长度")
    require((header - start, end - start) == (4176465, 52930346), "HTTP 计时")
    print(f"05  GET 至首部 {(header-start)/1e6:.3f} ms，至正文收齐 {(end-start)/1e6:.3f} ms，"
          f"二者相隔 {(end-header)/1e6:.3f} ms")


def fragments():
    groups = defaultdict(list)
    for row in frames("07", range(1, 9)).values():
        # The source and destination pair and protocol 17 are constant in this capture.
        groups[row["ip_id"]].append(row)
    require(set(groups) == {"0x71c9", "0x71ca"}, "IP 标识")
    for ident, parts in groups.items():
        parts.sort(key=lambda r: r["offset_units"])
        require([r["mf"] for r in parts] == [1, 1, 1, 0], f"{ident} 分片标志")
        require(parts[0]["udp_dst"] == 5103 and
                all(r["udp_dst"] == r["udp_length_B"] == "" for r in parts[1:]),
                "仅首片可读取 UDP 首部")
        end = 0
        spans = []
        for row in parts:
            start = row["offset_units"] * 8
            require(start == end, f"{ident} 的 #{row['frame']} 前存在缺口或重叠")
            length = row["ip_total_B"] - row["ip_header_B"]
            require(row["ip_header_B"] == 20 and length in (1480, 568), "IP 载荷长度")
            end = start + length
            spans.append((start, end))
        require(end == parts[0]["udp_length_B"] == 5008, "重组长度")
        require(spans[1] == (1480, 2960), "第二片覆盖区间")
        print(f"07  {ident} 的 {len(parts)} 片覆盖 [0, {end})，扣除 UDP 首部后为 {end-8} B")


def echo():
    f = frames("08", [1, 2, 21, 22, 23, 24])
    for request, response, ttl, kind in [(1, 2, 64, 0), (21, 22, 1, 11), (23, 24, 2, 0)]:
        a, b = f[request], f[response]
        require((a["type"], a["code"], a["ttl"], b["type"], b["code"]) ==
                (8, 0, ttl, kind, 0), f"#{request} TTL 或 ICMP 类型")
        require(all(a[k] == b[k] for k in ("echo_id", "echo_seq", "echo_data_B")),
                f"#{response} 的 Echo 字段不匹配")
    require(f[22]["quoted_frame"] == 21 and f[22]["echo_id"] == 5144 and
            f[22]["echo_seq"] == 1 and f[22]["echo_data_B"] == 32, "超时引用")
    print("08  TTL 1 的 #21 对应 #22 超时。TTL 2 的 #23 对应 #24 目的端应答")


def ack_progress():
    f = frames("09", [2121, 2125, 3161, 3162, 3163])
    require((f[2121]["flags"], f[2125]["flags"]) == ("SYN", "SYN+ACK"), "握手标志")
    a, b, c = f[3161], f[3162], f[3163]
    require(a["direction"] == "S-C" and b["direction"] == c["direction"] == "C-S",
            "序号与确认号方向")
    start = a["seq_rel"]
    end = start + a["tcp_payload_B"]
    require((start, end) == (177613, 178149) == (b["ack_rel"], c["ack_rel"]), "ACK 区间")
    print(f"09  累计 ACK 从 {start} 升至 {end}，推进 {end-start} B")


def overhead():
    f = frames("10", range(1, 22))
    tcp, udp = [], []
    for i, row in f.items():
        require(row["protocol"] == ("TCP" if i <= 16 else "UDP"), f"#{i} 协议")
        require(row["ip_total_B"] == row["ip_header_B"] + row["transport_header_B"] +
                row["data_B"] == row["ethernet_B"] - 14, f"#{i} 分层长度")
        (tcp if row["protocol"] == "TCP" else udp).append(row)

    def total(rows):
        return sum(row["ip_total_B"] for row in rows)

    require(all(sum(r["data_B"] for r in group) == 5000 for group in (tcp, udp)), "应用字节数")
    require([r["flags"] for r in tcp[:3]] == ["SYN", "SYN+ACK", "ACK"], "握手标志")
    require([r["flags"] for r in tcp[-3:]] == ["FIN+ACK", "FIN+ACK", "ACK"], "关闭标志")
    data = [r for r in tcp[3:-3] if r["data_B"]]
    confirms = [r for r in tcp[3:-3] if not r["data_B"]]
    require(len(data) == len(confirms) == len(udp) == 5 and
            all(r["flags"] == "ACK" for r in confirms), "数据段或纯确认段数")
    extra = total(data) - total(udp)
    opening, acks, closing = total(tcp[:3]), total(confirms), total(tcp[-3:])
    delta = total(tcp) - total(udp)
    require((total(tcp), total(udp)) == (5848, 5140) and
            (extra, opening, acks, closing) == (120, 172, 260, 156) and
            delta == extra + opening + acks + closing, "IPv4 开销分解")
    print(f"10  {total(tcp)} − {total(udp)} = {delta} B，分为数据段 {extra}、握手 {opening}、"
          f"纯确认 {acks}、关闭 {closing} B")


def concurrent_gets():
    by_port = defaultdict(list)
    f = frames("11", [69, 71, 73, 75, 80, 82])
    for row in f.values():
        by_port[row["client_port"]].append(row)
    require(set(by_port) == {44608, 44616}, "客户端端口")
    for port, name in [(44608, "a.svg"), (44616, "b.svg")]:
        request, header, body = by_port[port]
        require([r["event"] for r in by_port[port]] == [f"GET_{name}", "headers_200", "body"],
                f"{name} 请求与响应配对")
        require(header["content_length_B"] == body["tcp_payload_B"] == 41, f"{name} 正文长度")
    times = [row["relative_ns"] for row in f.values()]
    require(all(b > a for a, b in zip(times, times[1:])) and
            [r["client_port"] for r in f.values()] == [44608, 44616, 44616, 44616, 44608, 44608],
            "并发 GET 先后次序")
    print("11  a.svg 先请求（#69），b.svg 先收齐（#75），a.svg 最后收齐（#82）")


def main():
    for check in (response_times, fragments, echo, ack_progress, overhead, concurrent_gets):
        try:
            check()
        except (OSError, KeyError, ValueError, csv.Error) as exc:
            raise SystemExit(f"{check.__name__} 核对失败，{exc}") from exc


if __name__ == "__main__":
    main()
