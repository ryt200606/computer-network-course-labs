"""Derive classroom sequence/fragment ranges from intact archived frames."""

from collections import defaultdict
import hashlib

from .packets import fragments, packets
from .review import captured


def relative(value, base):
    # The course traces span less than half the 32-bit sequence space.
    return ((value - base + 2**31) % 2**32) - 2**31


def fragment_lesson(rows, name):
    groups = defaultdict(list)
    for packet in rows:
        if packet.more or packet.offset:
            groups[(packet.src, packet.dst, packet.proto, packet.ip_id)].append(packet)
    datagrams = []
    for (src, dst, _, identifier), group in groups.items():
        complete = fragments(group)
        if len(complete) != 1:
            continue
        _, body = complete[0]
        parts = [
            {
                "frame": p.frame,
                "start": p.offset,
                "end": p.offset + len(p.data),
                "more": p.more,
            }
            for p in sorted(group, key=lambda p: p.offset)
        ]
        datagrams.append(
            {
                "id": f"0x{identifier:04x}",
                "src": src,
                "dst": dst,
                "ip_bytes": parts[-1]["end"],
                "application_bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
                "parts": parts,
            }
        )
    return {"kind": "ipv4", "capture": name, "datagrams": datagrams}


def tcp_lesson(rows, name, observations):
    selected = {
        o["frame"]: int(o["fields"]["tcp.stream"])
        for o in observations
        if o["capture"] == name and "tcp.stream" in o["fields"]
    }
    flows = defaultdict(list)
    labels = {}
    for p in rows:
        if p.proto != 6 or p.more or p.offset or not (p.sport or p.dport):
            continue
        key = tuple(sorted(((p.src, p.sport), (p.dst, p.dport))))
        flows[key].append(p)
        if p.frame in selected:
            labels[key] = selected[p.frame]
    items = []
    for key, stream in sorted(labels.items(), key=lambda item: item[1]):
        flow = flows[key]
        first = next((p for p in flow if p.flags & 0x12 == 0x02), flow[0])
        endpoints = [(first.src, first.sport), (first.dst, first.dport)]
        bases, syn_seen = [], []
        for addr in endpoints:
            sent = [p for p in flow if (p.src, p.sport) == addr]
            syn = next((p for p in sent if p.flags & 2), None)
            if not sent:
                break
            bases.append((syn or sent[0]).seq)
            syn_seen.append(syn is not None)
        if len(bases) != 2:
            continue
        segments = []
        for p in flow:
            direction = int((p.src, p.sport) != endpoints[0])
            ack = relative(p.ack, bases[1 - direction]) if p.flags & 16 else None
            segments.append(
                [
                    p.frame,
                    direction,
                    relative(p.seq, bases[direction]),
                    ack,
                    p.flags,
                    len(p.data),
                ]
            )
        items.append(
            {
                "stream": stream,
                "endpoints": [f"{ip}:{port}" for ip, port in endpoints],
                "bases": bases,
                "syn_seen": syn_seen,
                "segments": segments,
            }
        )
    return {"kind": "tcp", "capture": name, "flows": items}


def packet_lesson(lab, evidence, observations):
    if lab == "07":
        name = "实验3-UDP5000分片自抓.pcapng"
        return fragment_lesson(packets(captured(evidence, name)), name)
    if lab == "09":
        name = "tcp.pcapng"
        return tcp_lesson(packets(captured(evidence, name)), name, observations)
    return None
