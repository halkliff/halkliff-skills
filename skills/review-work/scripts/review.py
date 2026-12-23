#!/usr/bin/env python3
"""Stand-alone, explicit entry. Only the named operations are reachable."""

import argparse
from pathlib import Path
import sqlite3
import subprocess
import sys

if sys.version_info < (3, 14):
    sys.exit("This workflow requires Python 3.14 or later")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "orchestrate-work" / "scripts"))

from workcore.settings import decode, encode, require
from workcore.independent import run, ACTIONS

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_report import validate, render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--coord", required=True)
    options = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(1_048_577)
        require(len(raw) <= 1_048_576, "request too large")
        result = run(options.coord, options.action, decode(raw.decode("utf-8")), validate, render)
    except (ValueError, TypeError, OSError, sqlite3.Error, subprocess.TimeoutExpired, RecursionError) as exc:
        result = {"refused": str(exc)}
        code = 2
    else:
        code = 0
    sys.stdout.buffer.write(encode(result).encode() + b"\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
