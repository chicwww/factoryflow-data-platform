#!/usr/bin/env python3
"""Block until PostgreSQL accepts the project's credentials (used by make demo).

Usage:
    python scripts/wait_for_postgres.py [--timeout 60]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from factoryflow.ingest import get_connection  # noqa: E402
from factoryflow.readiness import wait_for_postgres  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()
    try:
        attempts = wait_for_postgres(get_connection, timeout=args.timeout)
    except TimeoutError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"PostgreSQL ready (attempt {attempts})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
