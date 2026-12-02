"""Only the installed course replay function is reachable from this child."""

import json
from pathlib import Path
import sys

if __name__ == "__main__":
    from course.replay import replay

    lab_id, out = sys.argv[1:]
    folder = Path(out)
    result = replay(lab_id, folder)
    if not (folder / "result.json").is_file():
        (folder / "result.json").write_text(
            json.dumps(result, ensure_ascii=False), encoding="utf-8"
        )
