"""Bounded, offline readers for the Ethernet/IPv4 classroom captures."""

import ipaddress
import struct
from collections import defaultdict
from dataclasses import dataclass


def u16(data, offset):
    return struct.unpack_from("!H", data, offset)[0]


def ipv4(data):
    return str(ipaddress.IPv4Address(data))


def frames(data):
    """Yield (frame number, DLT, captured bytes) from pcapng EPBs and classic pcap."""
    if data[:4] != b"\x0a\x0d\x0d\x0a":
        magics = {
            bytes.fromhex(k): e
            for k, e in (("d4c3b2a1", "<"), ("a1b2c3d4", ">"), ("4d3cb2a1", "<"), ("a1b23c4d", ">"))
        }
        endian = magics[data[:4]]
        link = struct.unpack_from(endian + "I", data, 20)[0]
        pos, number = 24, 0
        while pos < len(data):
            size = struct.unpack_from(endian + "I", data, pos + 8)[0]
            if pos + 16 + size > len(data):
                raise ValueError("truncated pcap frame")
            number += 1
            yield number, link, data[pos + 16 : pos + 16 + size]
            pos += 16 + size
        return
    pos, number, endian, links = 0, 0, "<", []
    while pos < len(data):
        if data[pos : pos + 4] == b"\x0a\x0d\x0d\x0a":
            endian = {b"\x4d\x3c\x2b\x1a": "<", b"\x1a\x2b\x3c\x4d": ">"}[data[pos + 8 : pos + 12]]
            links = []
        kind, size = struct.unpack_from(endian + "II", data, pos)
        if (
            size < 12
            or size % 4
            or pos + size > len(data)
            or struct.unpack_from(endian + "I", data, pos + size - 4)[0] != size
        ):
            raise ValueError("invalid pcapng block")
        if kind == 1:
            links.append(struct.unpack_from(endian + "H", data, pos + 8)[0])
        if kind == 6:
            interface, _, _, captured, _ = struct.unpack_from(endian + "IIIII", data, pos + 8)
            if captured > size - 32 or interface >= len(links):
                raise ValueError("invalid interface or frame length")
            number += 1
            yield number, links[interface], data[pos + 28 : pos + 28 + captured]
        pos += size


@dataclass
class Packet:
    frame: int
    data: bytes
    src: str = ""
    dst: str = ""
    ip_id: int = 0
    proto: int = 0
    flags: int = 0
    offset: int = 0
    more: bool = False
    ttl: int = 0
    sport: int = 0
    dport: int = 0
    seq: int = 0
    ack: int = 0
    arp: bool = False

    def key(self):
        return (self.src, self.sport, self.dst, self.dport)


def packets(data):
    for number, link, frame in frames(data):
        formats = {1: (12, 14), 113: (14, 16), 276: (0, 20)}
        if link not in formats:
            raise ValueError(f"unsupported link type {link}")
        off, start = formats[link]
        kind = u16(frame, off)
        while kind in (0x8100, 0x88A8):
            kind = u16(frame, start + 2)
            start += 4
        if kind == 0x806:
            yield Packet(number, frame[start:], arp=True)
        if kind != 0x800:
            continue
        ip = frame[start:]
        if len(ip) < 20 or ip[0] >> 4 != 4:
            continue
        ihl = (ip[0] & 15) * 4
        payload = ip[ihl : u16(ip, 2)]
        frag = u16(ip, 6)
        p = Packet(
            number,
            payload,
            ipv4(ip[12:16]),
            ipv4(ip[16:20]),
            u16(ip, 4),
            ip[9],
            offset=(frag & 8191) * 8,
            more=bool(frag & 8192),
            ttl=ip[8],
        )
        if p.offset or p.more:
            yield p
            continue
        if p.proto == 6 and len(payload) >= 20:
            p.sport, p.dport, p.seq, p.ack = struct.unpack_from("!HHII", payload)
            p.flags = payload[13]
            p.data = payload[(payload[12] >> 4) * 4 :]
        if p.proto == 17 and len(payload) >= 8:
            p.sport, p.dport, size = struct.unpack_from("!HHH", payload)
            p.data = payload[8:size]
        yield p


def streams(rows):
    grouped = defaultdict(list)
    for p in rows:
        if p.proto == 6 and p.data and not p.more and not p.offset:
            grouped[p.key()].append(p)
    result = {}
    for key, group in grouped.items():
        ordered = sorted(group, key=lambda p: p.seq)
        next_seq = ordered[0].seq
        parts = []
        for p in ordered:
            if p.seq > next_seq:
                # Mark capture gaps; never concatenate distant bytes into a valid control message.
                parts.append(b"\0[GAP]\0")
            trim = max(0, next_seq - p.seq)
            parts.append(p.data[trim:])
            next_seq = max(next_seq, p.seq + len(p.data))
        result[key] = b"".join(parts)
    return result


def fragments(rows):
    groups = defaultdict(list)
    for p in rows:
        if p.more or p.offset:
            groups[(p.src, p.dst, p.proto, p.ip_id)].append(p)
    rebuilt = []
    for key, group in groups.items():
        expected = 0
        ordered = sorted(group, key=lambda p: p.offset)
        result = []
        for i, p in enumerate(ordered):
            if p.offset != expected or p.more != (i < len(ordered) - 1) or (p.more and len(p.data) % 8):
                break
            result.append(p.data)
            expected += len(p.data)
        else:
            body = b"".join(result)
            if key[2] == 17 and len(body) >= 8 and u16(body, 4) == len(body):
                rebuilt.append((tuple(p.frame for p in ordered), body[8:]))
    return rebuilt


def dhcp_messages(rows):
    result = []
    for p in rows:
        data = p.data
        if p.proto != 17 or {p.sport, p.dport} != {67, 68} or data[236:240] != bytes.fromhex("63825363"):
            continue
        offset = 240
        while offset < len(data):
            tag = data[offset]
            offset += 1
            if tag == 0:
                continue
            if tag == 255 or offset >= len(data):
                break
            size = data[offset]
            offset += 1
            if offset + size > len(data):
                raise ValueError("truncated DHCP option")
            if tag == 53 and size == 1:
                result.append((p.frame, data[4:8], data[28 : 28 + min(16, data[2])], data[offset]))
                break
            offset += size
    return result


def dhcp_cycle(rows):
    """Bind a state-machine cycle to one hardware address and each changing DHCP XID."""
    events = dhcp_messages(rows)
    # Discard retransmissions of an already-seen state inside the same exchange.
    for device in {e[2] for e in events}:
        selected = []
        for event in events:
            if event[2] == device and (not selected or selected[-1][1:] != event[1:]):
                selected.append(event)
        for start in range(max(0, len(selected) - 10)):
            window = selected[start : start + 11]
            if [e[3] for e in window] != [1, 2, 3, 5, 3, 5, 7, 1, 2, 3, 5]:
                continue
            if (
                len({e[1] for e in window[:4]})
                == len({e[1] for e in window[4:6]})
                == len({e[1] for e in window[7:]})
                == 1
            ):
                return [e[0] for e in window]
    return []
