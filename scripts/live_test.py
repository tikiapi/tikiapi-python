"""Runs tests/test_live.py with a key read from an env file, without printing it.

    python scripts/live_test.py PATH_TO_ENV_FILE VARIABLE_NAME
"""

from __future__ import annotations

import os
import subprocess
import sys


def main() -> int:
    path, name = sys.argv[1], sys.argv[2]
    key = None
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.startswith(f"{name}="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key:
        print(f"{name} not found", file=sys.stderr)
        return 2
    env = {**os.environ, "TIKIAPI_API_KEY": key}
    return subprocess.call([sys.executable, "-m", "pytest", "-v", "tests/test_live.py"], env=env)


if __name__ == "__main__":
    raise SystemExit(main())
