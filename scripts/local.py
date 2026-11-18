"""Explicit .env loader and portable module runner; existing environment wins."""
import os
from pathlib import Path
import re
import runpy
import sys


def load_env(path=Path(".env")):
    if not path.exists():
        return
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
            raise ValueError(f"Invalid environment entry on line {number}")
        os.environ.setdefault(key, value.strip())


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"init_db", "seed_dev", "start", "verify_setup", "verify_portable"}:
        raise SystemExit("Usage: python -m scripts.local {init_db|seed_dev|start|verify_setup|verify_portable}")
    load_env()
    runpy.run_module(f"scripts.{sys.argv[1]}", run_name="__main__")
