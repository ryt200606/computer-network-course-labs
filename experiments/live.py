"""Run a bounded course scenario. Usage: python -m experiments.live SCENARIO OUT [JSON]."""
import argparse
import csv
import importlib.util
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys

from .checks import HERE, check, http, metric, multicast, result, save, web

PARAMETERS = {"mail": ("count",2,8,3), "web": ("workers",2,8,4), "multicast": ("count",3,40,8),
              "http": ("payload_bytes",64,1048576,4096), "iris": ("k",1,15,3), "wifi": ("count",3,30,5)}

class DependencyMissing(RuntimeError):
    pass

def wsl_command():
    return ["wsl.exe","-d",os.environ.get("NETLAB_WSL_DISTRO","Ubuntu-24.04"),"--exec"]

def linux_path(path):
    command = subprocess.run([*wsl_command(),"wslpath","-a",str(path)],capture_output=True,timeout=12)
    if command.returncode:
        raise DependencyMissing("无法在所选 WSL 发行版转换路径，检查 NETLAB_WSL_DISTRO")
    return command.stdout.decode().strip()

def mail(out,count):
    script = HERE/"mail_lab.py"
    if importlib.util.find_spec("aiosmtpd"):
        command = [sys.executable,str(script),str(out),str(count)]
    elif os.name=="nt":
        base = wsl_command()
        probe = subprocess.run([*base,"python3","-c","import aiosmtpd"],capture_output=True,timeout=15)
        if probe.returncode:
            raise DependencyMissing("SMTP 需要在 Python 或所选 WSL 中安装 aiosmtpd")
        command = [*base,"python3",linux_path(script),linux_path(out),str(count)]
    else:
        raise DependencyMissing("SMTP 需要 Python 包 aiosmtpd")
    proc = subprocess.run(command,capture_output=True,timeout=45)
    (out/"mail.log").write_bytes(proc.stdout+proc.stderr)
    proc.check_returncode()
    data = json.loads((out/"mail-summary.json").read_text(encoding="utf-8"))
    rows = data["rows"]
    return result("本机回环 SMTP→POP3 多封邮件实测 · 独立临时邮箱",[
        check("投递计数与独立 Message-ID",data["stat_count"]==count==data["unique_ids"],"mail-summary.json"),
        check("逆序收取与逐封正文含点号行完整", [r["ordinal"] for r in rows]==list(range(count,0,-1))
              and all(r["passed"] for r in rows),"retrieved-*.eml 与 mail-transactions.json"),
        check("重新登录 UIDL 稳定与无此编号的阴性对照",data["stable_uids"] and data["negative"],"mail-summary.json")],
        [metric("投递与取回",len(rows),"封"),metric("邮箱正文与首部合计",data["stat_bytes"],"B")])

def iris(out, k):
    python = os.environ.get("NETLAB_IRIS_PYTHON", sys.executable)
    if "NETLAB_IRIS_PYTHON" not in os.environ and not importlib.util.find_spec("streamlit") and os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA","")) / "NetLabCourse/iris-venv/Scripts/python.exe"
        if local.is_file():
            python = str(local)
    verify = subprocess.run([python,"-c","import streamlit, pandas, sklearn"],capture_output=True,timeout=40)
    if verify.returncode:
        raise DependencyMissing("Iris 需要 Streamlit、pandas 和 scikit-learn；可设置 NETLAB_IRIS_PYTHON")
    proc = subprocess.run([python,"-X","utf8",HERE/"iris_probe.py",str(k)],capture_output=True,timeout=100)
    (out/"sessions.json").write_bytes(proc.stdout)
    (out/"streamlit.log").write_bytes(proc.stderr)
    proc.check_returncode()
    data = json.loads(proc.stdout)
    rows = data["rows"]
    return result("本机 Streamlit AppTest · 两个独立会话", [
        check("课程页面 SHA-256", data["app_sha256"] in {"5eb9f0ef6bf3bdaf4dcf723e3cea7356d9c491e1358b54043b8868a4eb97658c","a47612bcf2022b19cd52f4ff0fe5591e953881f22edb021752c40566ede6383f"},
              data["app_sha256"]),
        check("两会话独立输入且与参考 KNN 一致", all(row["passed"] for row in rows),"sessions.json"),
        check("网络对照页面两种指标与原始实测吻合", all(row["passed"] for row in data["comparisons"]),"sessions.json")],
        [metric("会话数",2,"个"),metric("控件断言组",len(rows),"组")])

def sequence_analysis(events):
    """Associate RTTs by the sequence transported inside the payload, ignoring duplicate replies."""
    tx, replies = {}, {}
    duplicates = reordered = unexpected = 0
    for kind, seq, when, size in events:
        if size != 1024:
            raise ValueError("unexpected application payload size")
        if kind == "TX":
            if seq in tx:
                raise ValueError("duplicate TX sequence")
            tx[seq] = when
        elif kind == "RX":
            if seq not in tx or when < tx[seq]:
                unexpected += 1
            elif seq in replies:
                duplicates += 1
            else:
                if replies and seq < max(replies):
                    reordered += 1
                replies[seq] = (when-tx[seq])/1000
        else:
            raise ValueError(f"unknown event {kind}")
    return dict(sent=len(tx),received=len(replies),lost=sorted(tx.keys()-replies.keys()),
                duplicates=duplicates,reordered=reordered,unexpected=unexpected,rtt_ms=replies)

def wifi(out, count):
    script = HERE/"wireless/run.sh"
    if os.name == "nt":
        command = [*wsl_command(),"bash",linux_path(script),linux_path(out),str(count)]
    else:
        command = ["bash",str(script),str(out),str(count)]
    proc = subprocess.run(command, capture_output=True, timeout=220)
    (out/"simulator.log").write_bytes(proc.stdout + proc.stderr)
    if proc.returncode == 3:
        raise DependencyMissing(proc.stderr.decode("utf-8",errors="replace").splitlines()[-1])
    proc.check_returncode()
    assertions, metrics = [], []
    for scenario in ("cold","traffic-warm","arp-only","run2-cold","run2-traffic-warm","run2-arp-only"):
        with (out/scenario/"callbacks.csv").open() as f:
            events = [(kind,int(seq),int(t),int(n)) for kind,seq,t,n in csv.reader(f)]
        data = sequence_analysis(events)
        save(out/scenario/"stats.json",data)
        rtts = data["rtt_ms"]
        caps = list((out/scenario).glob("wifi-*.pcap"))
        assertions.append(check(f"{scenario} 正式应用包与三节点抓包",
                                data["sent"]==count and len(rtts)==count and data["unexpected"]==0
                                and len(caps)==3 and all(p.stat().st_size>24 for p in caps),
                                f"{scenario}/callbacks.csv 与 {scenario}/stats.json"))
        with (out/scenario/"link.tsv").open() as f:
            link = list(csv.DictReader(f,delimiter="\t"))
        times = {}
        for row in link:
            if row["sequence"]:
                direction = "request" if row["dport"]=="9" else "reply"
                times.setdefault(int(row["sequence"]),{}).setdefault(direction,float(row["seconds"]))
        pairs = all(set(times.get(i,{}))=={"request","reply"} for i in range(count))
        assertions.append(check(f"{scenario} 链路与应用序号对应",pairs
                                and all(row["udp_length"]=="1032" for row in link if row["sequence"]),
                                f"{scenario}/link.tsv，每行带原始 pcap 帧号"))
        if pairs:
            metrics.append(metric(f"{scenario} 首包链路请求至应答",round(1000*(times[0]["reply"]-times[0]["request"]),6),"ms"))
        arp_count = sum(bool(row["arp"]) for row in link)
        assertions.append(check(f"{scenario} ARP 与预热流量", (arp_count==0)==scenario.endswith("arp-only")
                               and any("9001" in (row["sport"],row["dport"]) for row in link)==scenario.endswith("traffic-warm"),
                               f"{scenario}/link.tsv，ARP 帧 {arp_count}"))
        if 0 in rtts:
            metrics.append(metric(f"{scenario} 首包 RTT",rtts[0],"ms"))
        steady = [v for seq,v in rtts.items() if seq>0]
        if steady:
            metrics.append(metric(f"{scenario} 后续包中位 RTT",statistics.median(steady),"ms"))
    broadcast = out/"course-broadcast"
    with (broadcast/"wifi-simple-adhoc-0-0.tsv").open() as f:
        receiver = list(csv.reader(f,delimiter="\t"))
    with (broadcast/"wifi-simple-adhoc-1-0.tsv").open() as f:
        sender = list(csv.reader(f,delimiter="\t"))
    assertions.append(check("指导书两节点 802.11b 单包广播",
                            len(receiver)==len(sender)==1 and receiver[0][2:5]==sender[0][2:5]
                            and receiver[0][3:6]==["255.255.255.255","1008","-80"]
                            and (broadcast/"example.log").read_text().count("Received one packet!")==1,
                            "course-broadcast/：两端原始 pcap、回调和逐帧字段"))
    return result("ns-3 三节点 802.11n 配对仿真、两节点 802.11b 课程广播",assertions,metrics)

def run(scenario, out, params):
    key, low, high, default = PARAMETERS[scenario]
    allowed = {key,"header_delay_ms"} if scenario=="http" else {key}
    if not isinstance(params,dict) or params.keys()-allowed:
        raise ValueError(f"supported parameters: {', '.join(sorted(allowed))}")
    value = params.get(key,default)
    if type(value) is not int or not low<=value<=high:
        raise ValueError(f"expected integer {key} in [{low},{high}]")
    delay = params.get("header_delay_ms")
    if "header_delay_ms" in params and (type(delay) is not int or not 50<=delay<=2000):
        raise ValueError("expected integer header_delay_ms in [50,2000]")
    out = Path(out).resolve()
    out.mkdir(parents=True,exist_ok=True)
    if (out/"result.json").exists():
        raise FileExistsError("result.json exists; provide a fresh run directory")
    execute = {"mail":mail,"web":web,"http":http,"multicast":multicast,"iris":iris,"wifi":wifi}[scenario]
    try:
        data = execute(out,value,delay) if scenario=="http" else execute(out,value)
    except (FileNotFoundError,DependencyMissing) as exc:
        data = result(f"{scenario} 环境检查",[check("依赖未就绪",False,str(exc))],[])
        data.update(status="blocked",reason=str(exc))
    except (OSError,ValueError,AssertionError,subprocess.SubprocessError) as exc:
        data = result(f"{scenario} 现场运行", [check("运行或前置条件",False,f"{type(exc).__name__}: {exc}")],[])
    data.setdefault("status","passed" if all(row["passed"] for row in data["assertions"]) else "failed")
    path = out/"result.json"
    temporary = out/".result.json.tmp"
    save(temporary,data)
    temporary.replace(path)
    return data["status"]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=PARAMETERS)
    parser.add_argument("out",type=Path)
    parser.add_argument("params",nargs="?",default="{}")
    args = parser.parse_args()
    state = run(args.scenario,args.out,json.loads(args.params))
    return {"passed":0,"blocked":3,"failed":1}[state]

if __name__ == "__main__":
    raise SystemExit(main())
