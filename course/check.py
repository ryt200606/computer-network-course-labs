"""Verify all public exercises, or privately use the explicitly selected course archive."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from .catalog import labs
from .replay import replay


def main():
    with TemporaryDirectory() as tmp:
        results = []
        for lab in labs():
            result = replay(lab["id"], Path(tmp) / lab["id"])
            ok = all(check["passed"] is not False for check in result["assertions"])
            results.append({"lab": lab["id"], "source": result["source"], "passed": ok})
        print(json.dumps(results, ensure_ascii=False, indent=2))
        if len(results) != 19 or not all(r["passed"] for r in results):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
