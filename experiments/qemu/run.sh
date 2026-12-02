#!/usr/bin/env bash
set -euo pipefail

out=$(realpath "$1")
base=$(realpath "$2")
classes=$(realpath "$3")
work=$(mktemp -d)
cpids=()
ports=(22461 22462)
data_port=22463
hosts=(group-a group-b)
firmware=/usr/share/OVMF
acceleration=${QEMU_ACCEL:-kvm}
if [[ $acceleration == kvm ]]; then cpu=host; else cpu=max; fi

cleanup() {
    for pid in "${cpids[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
    for pid in "${cpids[@]}"; do wait "$pid" 2>/dev/null || true; done
    for name in "${hosts[@]}"; do
        if [[ -f $work/$name.serial ]]; then cp "$work/$name.serial" "$out/QEMU-$name-serial.txt"; fi
        if [[ -f $work/$name.qemu ]]; then cp "$work/$name.qemu" "$out/QEMU-$name-hypervisor.txt"; fi
    done
    if [[ -f $work/lab.pcap ]]; then cp "$work/lab.pcap" "$out/组播双虚拟机.pcap"; fi
    rm -r -- "$work"
}
trap cleanup EXIT

ssh-keygen -q -t ed25519 -N '' -f "$work/key"
key=$(cat "$work/key.pub")
qemu-system-x86_64 --version >"$out/QEMU环境.txt"
sha256sum "$base" | cut -d' ' -f1 >>"$out/QEMU环境.txt"
printf 'accel=%s\n' "$acceleration" >>"$out/QEMU环境.txt"

for i in 0 1; do
    name=${hosts[$i]}
    idx=$((i + 11))
    mac=$(printf '52:54:00:11:00:%02x' "$idx")
    mgmt=$(printf '52:54:00:22:00:%02x' "$idx")
    printf 'instance-id: netlab-%s\nlocal-hostname: %s\n' "$name" "$name" >"$work/$name.meta"
    cat >"$work/$name.user" <<EOF
#cloud-config
users:
  - name: lab
    lock_passwd: true
    sudo: ALL=(ALL) NOPASSWD:ALL
    ssh_authorized_keys:
      - $key
ssh_pwauth: false
EOF
    cat >"$work/$name.network" <<EOF
version: 2
ethernets:
  labnic:
    match:
      macaddress: $mac
    set-name: lab0
    addresses: [10.77.0.$idx/24]
    dhcp4: false
    dhcp6: false
    accept-ra: false
    routes:
      - to: 224.0.0.0/4
        scope: link
    optional: true
  mgnic:
    match:
      macaddress: $mgmt
    dhcp4: true
    dhcp6: false
    accept-ra: false
EOF
    cloud-localds -N "$work/$name.network" "$work/$name.seed" "$work/$name.user" "$work/$name.meta"
    qemu-img create -q -f qcow2 -F qcow2 -b "$base" "$work/$name.qcow2"
    cp "$firmware/OVMF_VARS_4M.fd" "$work/$name.vars"
    if (( i == 0 )); then
        lab_net="socket,id=lab,listen=127.0.0.1:$data_port"
        capture=(-object "filter-dump,id=cap,netdev=lab,file=$work/lab.pcap")
    else
        lab_net="socket,id=lab,connect=127.0.0.1:$data_port"
        capture=()
    fi
    qemu-system-x86_64 -name "$name" -machine "q35,accel=$acceleration" -cpu "$cpu" -m 1024 -smp 2 \
      -display none -monitor none -serial "file:$work/$name.serial" -no-reboot \
      -drive "if=pflash,format=raw,readonly=on,file=$firmware/OVMF_CODE_4M.fd" \
      -drive "if=pflash,format=raw,file=$work/$name.vars" \
      -drive "if=virtio,format=qcow2,file=$work/$name.qcow2" \
      -drive "if=virtio,format=raw,readonly=on,file=$work/$name.seed" \
      -netdev "$lab_net" -device "virtio-net-pci,netdev=lab,mac=$mac" "${capture[@]}" \
      -netdev "user,id=manage,restrict=on,hostfwd=tcp:127.0.0.1:${ports[$i]}-:22" \
      -device "virtio-net-pci,netdev=manage,mac=$mgmt" >"$work/$name.qemu" 2>&1 &
    cpids+=("$!")
    sleep .6
    kill -0 "${cpids[$i]}" || { cat "$work/$name.qemu"; exit 1; }
done

ssh_options=(-q -o BatchMode=yes -o ConnectTimeout=2 -o UserKnownHostsFile="$work/known" \
             -o StrictHostKeyChecking=accept-new -i "$work/key")
guest() { local i=$1; shift; ssh "${ssh_options[@]}" -p "${ports[$i]}" lab@127.0.0.1 "$@"; }
for i in 0 1; do
    ready=no
    for try in {1..100}; do
        if guest "$i" 'test -e /var/lib/cloud/instance/boot-finished'; then ready=yes; break; fi
        kill -0 "${cpids[$i]}" || break
        sleep 1
    done
    [[ $ready == yes ]] || { tail -30 "$work/${hosts[$i]}.serial"; exit 1; }
    # Dereference symlinks to the distro Java configuration on the WSL machine.
    tar -chzf - -C /usr/lib/jvm java-17-openjdk-amd64 | guest "$i" 'mkdir -p ~/jdk && tar -xzf - -C ~/jdk'
    guest "$i" 'cat > ~/SequencePeer.class' <"$classes/SequencePeer.class"
    guest "$i" 'hostname; uname -r; cloud-init query instance_id; ip -br link show lab0; ip -br addr show lab0; ~/jdk/java-17-openjdk-amd64/bin/java -version' \
      >"$out/QEMU-${hosts[$i]}-身份.txt" 2>&1
done

count=${4:-8}
[[ $count =~ ^[0-9]+$ ]] && (( count >= 3 && count <= 40 ))
perform() {
    local sender=$1 recipient=$2 joined=$3 label=$4
    local run_id="netlab-$BASHPID-$label"
    local dest="$out/$label-receive.log"
    guest "$recipient" "cd ~ && ~/jdk/java-17-openjdk-amd64/bin/java -Djava.net.preferIPv4Stack=true SequencePeer receive 10.77.0.$((recipient+11)) $joined $run_id $count" >"$dest" &
    local receiver=$!
    for attempt in {1..80}; do
        grep -q "^JOINED" "$dest" && break
        sleep .08
    done
    grep -q "^JOINED" "$dest"
    guest "$recipient" "ip maddr show dev lab0" >"$out/$label-membership.log"
    guest "$sender" "cd ~ && ~/jdk/java-17-openjdk-amd64/bin/java -Djava.net.preferIPv4Stack=true SequencePeer send 10.77.0.$((sender+11)) 239.255.79.8 $run_id $count" >"$out/$label-send.log"
    wait "$receiver"
}
perform 0 1 239.255.79.8 a-b
perform 1 0 239.255.79.8 b-a
perform 0 1 239.255.79.9 other
for i in 0 1; do guest "$i" 'sudo systemctl poweroff' || true; done
for pid in "${cpids[@]}"; do
    for try in {1..15}; do kill -0 "$pid" 2>/dev/null || break; sleep .4; done
    if kill -0 "$pid" 2>/dev/null; then kill -TERM "$pid"; fi
    wait "$pid" || true
done
cpids=()
cp "$work/lab.pcap" "$out/组播双虚拟机.pcap"
tshark -n -r "$out/组播双虚拟机.pcap" -Y "udp.dstport == 6789" -T fields -e frame.number -e ip.src -e ip.dst -e ip.ttl -e udp.payload >"$out/packets.tsv"
python3 "$(dirname "$0")/verify_guests.py" "$out"
