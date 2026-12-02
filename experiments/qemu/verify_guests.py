"""Join guest send/receive logs to the pcap payload, using run ID and application sequence."""
import json
import sys
from collections import defaultdict
from pathlib import Path
out = Path(sys.argv[1])
frames = defaultdict(list)
for line in (out/"packets.tsv").read_text().splitlines():
    frame, src, dst, ttl, raw = line.split("\t")
    run, sequence = bytes.fromhex(raw.replace(":","")).decode("ascii").rsplit(":",1)
    frames[run].append((int(frame),int(sequence),src,dst,ttl))

checks = []
for label, src, negative in (("a-b","10.77.0.11",False),("b-a","10.77.0.12",False),("other","10.77.0.11",True)):
    read = lambda name: json.loads((out/f"{label}-{name}.log").read_text().splitlines()[-1])
    sent, received = read("send"), read("receive")
    packets = frames[sent["run"]]
    okay = (sent["run"] == received["run"]
            and [p[1] for p in packets] == sent["sequences"]
            and all(p[2:]==(src,"239.255.79.8","1") for p in packets)
            and received["sequences"] == ([] if negative else sent["sequences"]))
    checks.append(dict(label=label,passed=okay,detail=f"{label}-send.log, {label}-receive.log, packets.tsv",
                       frames=[p[0] for p in packets]))
summary = dict(source="同一宿主两台 QEMU 虚拟机，独立内核、专用二层网络，TTL 1",
               status="passed" if all(c["passed"] for c in checks) else "failed",
               assertions=checks,metrics=[dict(label="链路应用报文",value=sum(len(x) for x in frames.values()),unit="包")])
(out/"result.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
sys.exit(0 if all(c["passed"] for c in checks) else 1)
