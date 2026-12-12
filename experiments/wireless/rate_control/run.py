"""Run the 60 paired ns-3.41 scenarios without changing the baseline source."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "wifi.cc"
SOURCE_HASH = "0be65319c17f7258644b1cd4be7c5ce962786f6a7f011167d003285e2a3246c0"


def controlled_source():
    # Pin the LF-normalized source. The two insertions only select and log the manager.
    source = BASE.read_text(encoding="utf-8")
    if hashlib.sha256(source.encode()).hexdigest() != SOURCE_HASH:
        raise RuntimeError("wifi.cc changed. Review the baseline before repeating this study.")
    anchor = "    auto devices = wifi.Install(phy, mac, nodes);"
    before = """
    const std::string rate = std::getenv("WIFI_STUDY_RATE");
    if (rate != "default") {
        wifi.SetRemoteStationManager("ns3::ConstantRateWifiManager",
                                     "DataMode", StringValue(rate));
    }
"""
    after = """
    std::cerr << DynamicCast<WifiNetDevice>(devices.Get(0))->GetRemoteStationManager()
                      ->GetInstanceTypeId().GetName() << std::endl;
"""
    return "#include <cstdlib>\n" + source.replace(anchor, before + anchor + after)


def output(*args):
    return subprocess.check_output(args, timeout=10, text=True).strip()


def run(destination):
    if destination.exists():
        raise FileExistsError(f"Choose a new output directory: {destination}")
    env = os.environ.copy()
    prefix = Path(env.get("NETLAB_NS3_PREFIX", Path.home() / ".cache/netlab-course/ns3/root/usr"))
    lib = prefix / "lib" / output("g++", "-dumpmachine")
    version_file = lib / "pkgconfig/ns3-wifi.pc"
    if version_file.exists():
        version = next(x.split()[1] for x in version_file.read_text().splitlines()
                       if x.startswith("Version:"))
        flags = [f"-I{prefix}/include", f"-L{lib}", f"-Wl,-rpath-link,{lib}",
                 "-lns3-wifi", "-lns3-mobility", "-lns3-internet", "-lns3-network", "-lns3-core"]
        env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, (str(lib), env.get("LD_LIBRARY_PATH"))))
    else:
        version = output("pkg-config", "--modversion", "ns3-wifi")
        flags = output("pkg-config", "--cflags", "--libs", "ns3-wifi", "ns3-mobility",
                       "ns3-internet", "ns3-network", "ns3-core").split()
    if version != "3.41":
        raise RuntimeError(f"Requires ns-3.41, found {version}")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "controlled.cc"
        source.write_text(controlled_source(), encoding="utf-8")
        exe = Path(tmp) / "wifi"
        subprocess.run(["g++", "-std=c++20", "-O1", source, "-o", exe, *flags],
                       check=True, timeout=90, env=env)
        destination.mkdir(parents=True)
        managers = {}
        for run_id in range(1, 11):
            for rate in ("default", "HtMcs0", "HtMcs7"):
                for mode in ("arp-only", "traffic-warm"):
                    folder = destination / f"run-{run_id:02}" / rate / mode
                    folder.mkdir(parents=True)
                    with (folder / "callbacks.csv").open("wb") as log:
                        p = subprocess.run([exe, f"--mode={mode}", "--count=5", f"--rngRun={run_id}"],
                                           cwd=folder, env={**env, "WIFI_STUDY_RATE": rate},
                                           stdout=log, stderr=subprocess.PIPE, text=True, timeout=10)
                    manager = p.stderr.strip()
                    if p.returncode or not manager.startswith("ns3::") or "\n" in manager:
                        raise RuntimeError(f"{folder}: exit {p.returncode}, {manager}")
                    if managers.setdefault(rate, manager) != manager:
                        raise RuntimeError(f"Unexpected rate manager change in {folder}")
            print(f"Finished run {run_id}/10", flush=True)
        meta = {"ns3": version, "compiler": output("g++", "--version").splitlines()[0],
                "baseline_sha256_lf": SOURCE_HASH, "derived_source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "station_manager": managers, "seed": 1, "runs": list(range(1, 11)),
                "count": 5, "payload_bytes": 1024, "udp_port": 9, "stop_seconds": 8}
        (destination / "configuration.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, "-B", HERE / "verify.py", destination, "--record"],
                   check=True, timeout=150)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 run.py NEW_DIRECTORY")
    run(Path(sys.argv[1]).resolve())
