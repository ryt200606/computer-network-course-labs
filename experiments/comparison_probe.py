"""Check the network worksheet against the precise Windows/Linux snapshots it presents."""
import hashlib
import json
from pathlib import Path
from streamlit.testing.v1 import AppTest

def examine():
    root = Path(__file__).resolve().parent
    comparison = AppTest.from_file(str(root/"compare_network.py"),default_timeout=40).run()
    rows = []
    for metric in ("串行第二请求","并发第二请求"):
        comparison.radio[0].set_value(metric).run()
        shown = [w.value for w in comparison.metric]
        values, source_hashes = [], []
        for folder in ("web","web-linux"):
            raw = (root/"evidence"/folder/"result.json").read_bytes()
            source_hashes.append(hashlib.sha256(raw).hexdigest())
            values.append(next(v["value"] for v in json.loads(raw)["metrics"] if v["label"]==metric))
        a,b = values
        expected = [f"{a:.3f} ms",f"{b:.3f} ms",f"{b-a:+.3f} ms"]
        rows.append(dict(metric=metric,shown=shown,expected=expected,source_sha256=source_hashes,
                         passed=not comparison.exception and shown==expected))
    return rows

if __name__=="__main__":
    print(json.dumps(examine(),ensure_ascii=True))
