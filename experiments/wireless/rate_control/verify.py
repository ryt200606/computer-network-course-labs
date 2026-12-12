"""Offline, standard-library verification for the specific ns-3.41 captures in this study."""
import argparse
import csv
import hashlib
from io import StringIO
import json
from pathlib import Path
import statistics
import struct


RATES = ("default", "HtMcs0", "HtMcs7")
MODES = ("arp-only", "traffic-warm")


def require(ok, context):
    if not ok:
        raise ValueError(f"Invalid experiment evidence: {context}")


def extract(raw, mode, rate, label):
    # Little-endian microsecond pcap, Radiotap, unaggregated QoS Data, LLC/SNAP.
    require(raw[:4] == bytes.fromhex("d4c3b2a1") and int.from_bytes(raw[20:24], "little") == 127, label)
    pos, frame, arp, warm = 24, 0, 0, []
    data = {}
    while pos < len(raw):
        sec, us, size, original = struct.unpack_from("<4I", raw, pos)
        msg = raw[pos + 16:pos + 16 + size]
        pos += 16 + size
        frame += 1
        require(size == original == len(msg), (label, frame))
        length, present = struct.unpack_from("<HI", msg, 2)
        if msg[length] != 0x88:  # skip MAC acknowledgements
            continue
        llc = msg[length + 26:length + 34]
        require(llc[:6] == bytes.fromhex("aaaa03000000"), (label, frame, llc))
        t = sec * 1000000 + us
        if llc[6:] == b"\x08\x06":
            require(t < 2000000, (label, frame, "ARP during measurement"))
            arp += 1
            continue
        ip = msg[length + 34:]
        require(llc[6:] == b"\x08\x00" and ip[0] == 0x45 and ip[9] == 17, (label, frame))
        sport, dport, udp_len = struct.unpack_from("!3H", ip, 20)
        if 9001 in (sport, dport):
            require(t < 2000000 and udp_len == 72, (label, frame, "warmup"))
            warm.append(dport == 9001)
            continue
        # Radiotap layouts emitted by this ns-3 build for TX and RX of HT data.
        require((present, length) in ((0x8000b, 25), (0x8006b, 27))
                and msg[length - 3] & 2, (label, frame, "missing MCS"))
        mcs = msg[length - 1]
        require(rate == "default" or rate == f"HtMcs{mcs}", (label, frame, "MCS"))
        request = dport == 9
        addresses = bytes((192, 168, 1, 1, 192, 168, 1, 2))
        require(ip[12:20] == (addresses if request else addresses[4:] + addresses[:4])
                and (sport, dport) == ((49153, 9) if request else (9, 49153))
                and udp_len == 1032, (label, frame, "flow"))
        seq = int.from_bytes(ip[28:32], "big")
        require(ip[32:1052] == bytes(1020) and seq in range(5) and (seq, request) not in data,
                (label, frame, seq))
        data[seq, request] = (frame, t, mcs)
    require(len(data) == 10 and (arp, warm) == ((0, []) if mode == "arp-only" else (4, [True, False])),
            (label, "missing frame or unexpected warmup", len(data), arp, warm))
    return data


def derive(root):
    digest = {}

    def read(path):
        buf = path.read_bytes()
        digest[path.relative_to(root).as_posix()] = hashlib.sha256(buf).hexdigest()
        return buf

    config = json.loads(read(root / "configuration.json"))
    require((config["ns3"], config["seed"], config["count"], config["stop_seconds"], config["runs"])
            == ("3.41", 1, 5, 8, list(range(1, 11))), config)
    require(config["station_manager"] == {rate: "ns3::" + ("IdealWifiManager" if rate == "default"
            else "ConstantRateWifiManager") for rate in RATES}, config)
    rows = StringIO()
    writer = csv.writer(rows, lineterminator="\n")
    writer.writerow(("run", "rate", "mode", "seq", "tx_us", "c_req_frame", "c_req_us", "s_req_frame",
                     "s_req_us", "s_resp_frame", "s_resp_us", "c_resp_frame", "c_resp_us", "rx_us",
                     "req_mcs", "resp_mcs", "rtt_us", "forward_us", "turnaround_us", "reverse_us"))
    first = {(rate, mode): [] for rate in RATES for mode in MODES}
    for run_id in config["runs"]:
        for rate, mode in first:
            folder = root / f"run-{run_id:02}" / rate / mode
            callbacks = {}
            for event, seq, time, size in csv.reader(read(folder / "callbacks.csv").decode().splitlines()):
                key = (int(seq), event)
                require(key not in callbacks and event in ("TX", "RX") and int(seq) in range(5)
                        and size == "1024", (folder, key))
                callbacks[key] = int(time)
            require(len(callbacks) == 10, (folder, "callbacks"))
            captures = [extract(read(folder / f"wifi-{i}-0.pcap"), mode, rate, (folder, i)) for i in range(3)]
            for seq in range(5):
                tx, rx = callbacks[seq, "TX"], callbacks[seq, "RX"]
                a, b = captures[0][seq, True], captures[1][seq, True]
                c, d = captures[1][seq, False], captures[0][seq, False]
                require(tx == (2 + seq) * 1000000 and tx <= a[1] < b[1] <= c[1] < d[1] <= rx,
                        (folder, seq, "timestamps"))
                require(a[2] == b[2] == captures[2][seq, True][2] and c[2] == d[2] == captures[2][seq, False][2],
                        (folder, seq, "inconsistent MCS"))
                writer.writerow((run_id, rate, mode, seq, tx, *a[:2], *b[:2], *c[:2], *d[:2], rx,
                                 a[2], c[2], rx - tx, b[1] - a[1], c[1] - b[1], d[1] - c[1]))
                if seq == 0:
                    first[rate, mode].append(rx - tx)
    results = {"scenarios": 60, "echo_pairs": 300, "pcaps": 180,
               "difference": "arp-only minus traffic-warm, first measured Echo, microseconds",
               "rates": {}}
    for rate in RATES:
        a, b = [first[rate, mode] for mode in MODES]
        diff = [x - y for x, y in zip(a, b)]
        results["rates"][rate] = {"arp_only_us": a, "traffic_warm_us": b, "paired_diff_us": diff,
                                  "median_diff_us": statistics.median(diff), "range_us": [min(diff), max(diff)]}
    manifest = "".join(f"{digest[name]}  {name}\n" for name in sorted(digest))
    return {"packets.csv": rows.getvalue(), "summary.json": json.dumps(results, indent=2) + "\n",
            "SHA256SUMS.txt": manifest}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, nargs="?",
                        default=Path(__file__).resolve().parents[2] / "evidence" / "wifi-rate-control")
    parser.add_argument("--record", action="store_true", help="create derived files once in a new run")
    args = parser.parse_args()
    files = derive(args.root)
    for name, text in files.items():
        target = args.root / name
        if args.record:
            with target.open("xb") as stream:
                stream.write(text.encode("utf-8"))
        else:
            require(target.read_bytes() == text.encode("utf-8"), target)
    print("Verified 60 scenarios, 180 captures and 300 Echo pairs.")
    print(files["summary.json"])
