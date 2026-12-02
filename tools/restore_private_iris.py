"""Recover a verified page from the instructor's own ZIP into private local storage."""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile

EXPECTED="a47612bcf2022b19cd52f4ff0fe5591e953881f22edb021752c40566ede6383f"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    args=parser.parse_args()
    target=Path(__file__).resolve().parents[1]/"runtime"/"instructor-iris.py"
    with ZipFile(args.archive) as z:
        for item in z.infolist():
            if item.filename.lower().endswith(".py") and item.file_size<=100_000:
                data=z.read(item)
                if hashlib.sha256(data).hexdigest()==EXPECTED:
                    target.parent.mkdir(parents=True,exist_ok=True)
                    if target.exists() and target.read_bytes()!=data:
                        raise SystemExit("拒绝覆盖已有的不同页面")
                    target.write_bytes(data)
                    print(target)
                    return
    raise SystemExit("未找到匹配版本的页面")

if __name__=="__main__":
    main()
