"""Sandbox entrypoint for Selaras Reef Crypto Compass.

The make.fun grader runs this offline with no secrets. Its single job is
to hand the grader the bind-by-receipt file that ties this repository to
the live predicted.gg agent, so it copies PREDICTED.json into the output
folder and prints a one-line summary of what it copied.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    here = Path(__file__).resolve().parent
    source = here / "PREDICTED.json"
    if not source.is_file():
        print("PREDICTED.json is missing beside main.py", file=sys.stderr)
        return 1
    out_dir = Path(argv[1]) if len(argv) > 1 else Path("/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "PREDICTED.json"
    shutil.copyfile(source, target)
    doc = json.loads(source.read_text(encoding="utf-8"))
    handle = doc.get("handle", "unknown-handle")
    print(f"copied bind receipt for {handle} to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
