#!/usr/bin/env bash
set -euo pipefail
source_dir=$(cd -- "$(dirname "$0")" && pwd)
out=$(cd -- "$1" && pwd)
count=$2
for tool in g++ tshark python3 timeout; do
    command -v "$tool" >/dev/null || { echo "missing required Wi-Fi simulation tool: $tool" >&2; exit 3; }
done
build=$(mktemp -d)
trap 'rm -f -- "$build/wifi" "$build/course-simple"; rmdir -- "$build"' EXIT
prefix=${NETLAB_NS3_PREFIX:-"$HOME/.cache/netlab-course/ns3/root/usr"}
if [[ -d "$prefix/include/ns3" ]]; then
    arch=$(g++ -dumpmachine)
    lib="$prefix/lib/$arch"
    flags=(-I"$prefix/include" -L"$lib" "-Wl,-rpath-link,$lib" "-Wl,-rpath,$lib"
           -lns3-wifi -lns3-mobility -lns3-internet -lns3-network -lns3-core)
    export LD_LIBRARY_PATH="$lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    sed -n 's/^Version: //p' "$lib/pkgconfig/ns3-wifi.pc" > "$out/ns3-version.txt"
else
    if ! command -v pkg-config >/dev/null || ! pkg-config --exists ns3-wifi ns3-internet; then
        echo 'ns-3 development libraries unavailable. Install libns3-dev and pkg-config or set NETLAB_NS3_PREFIX.' >&2
        exit 3
    fi
    pkg-config --modversion ns3-wifi > "$out/ns3-version.txt"
    read -ra flags <<< "$(pkg-config --cflags --libs ns3-wifi ns3-mobility ns3-internet ns3-network ns3-core)"
fi
g++ --version | head -1 >> "$out/ns3-version.txt"
timeout 90 g++ -std=c++20 -O1 "$source_dir/wifi.cc" -o "$build/wifi" "${flags[@]}"
for run in 1 2; do
  for mode in cold traffic-warm arp-only; do
    dir="$out/$mode"
    if [[ $run == 2 ]]; then dir="$out/run2-$mode"; fi
    mkdir -p "$dir"
    ( cd "$dir"; timeout 35 "$build/wifi" "--rngRun=$run" "--mode=$mode" "--count=$count" > callbacks.csv )
    tshark -n -r "$dir/wifi-0-0.pcap" -Y 'arp or udp.port==9 or udp.port==9001' -T fields \
        -e frame.number -e frame.time_epoch -e arp.opcode -e ip.src -e udp.srcport \
        -e udp.dstport -e udp.length -e udp.payload | python3 "$source_dir/fields.py" > "$dir/link.tsv"
  done
done
timeout 90 g++ -std=c++20 -O1 -DNS3_LOG_ENABLE "$source_dir/course-simple-adhoc.cc" \
    -o "$build/course-simple" "${flags[@]}"
mkdir -p "$out/course-broadcast"
(
    cd "$out/course-broadcast"
    timeout 35 "$build/course-simple" --rss=-80 --packetSize=1000 --numPackets=1 --interval=1s \
        --phyMode=DsssRate1Mbps > example.log 2>&1
    for p in *.pcap; do
        tshark -n -r "$p" -Y 'udp.dstport==80' -T fields -e frame.number -e frame.time_epoch \
            -e ip.src -e ip.dst -e udp.length -e radiotap.dbm_antsignal > "${p%.pcap}.tsv"
    done
)
