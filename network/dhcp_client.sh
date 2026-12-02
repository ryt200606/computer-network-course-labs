#!/usr/bin/env bash
# Called in a private mount namespace inside an already isolated network namespace.
set -euo pipefail
work=$1
dev=$2
mount --bind "$work/state" /var/lib/dhcpcd
mount --bind "$work/run" /run
client=(dhcpcd --ipv4only --config /dev/null --script /bin/true)
pid=
stop() {
    if [[ -n $pid ]] && kill -0 "$pid" 2>/dev/null; then
        kill "$pid" 2>/dev/null || true
        wait "$pid" || true
    fi
}
trap stop EXIT
acquire() {
    "${client[@]}" --nobackground --timeout 15 --waitip=4 "$dev" &
    pid=$!
    for _ in {1..80}; do
        if ip -4 -o addr show dev "$dev" | grep -q '192.0.2.100/'; then return 0; fi
        kill -0 "$pid"
        sleep .2
    done
    return 1
}
acquire
echo INITIAL
ip -4 -o addr show dev "$dev"
"${client[@]}" --renew "$dev"
sleep 2
"${client[@]}" --release "$dev"
wait "$pid" || true
pid=
echo RELEASED
ip -4 -o addr show dev "$dev"
acquire
echo REACQUIRED
ip -4 -o addr show dev "$dev"
