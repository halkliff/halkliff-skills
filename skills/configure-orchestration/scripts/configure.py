#!/usr/bin/env python3
"""Stand-alone, explicit entry. Only the named operations are reachable."""

import argparse
from pathlib import Path
import sqlite3
import sys

if sys.version_info < (3, 14):
    sys.exit("This workflow requires Python 3.14 or later")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "orchestrate-work" / "scripts"))

from workcore.settings import decode, encode, require
from workcore.configuration import perform, ACTIONS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=ACTIONS)
    options = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(1_048_577)
        require(len(raw) <= 1_048_576, "request too large")
        result = perform(options.action, decode(raw.decode("utf-8")))
    except (ValueError, TypeError, OSError, sqlite3.Error) as exc:
        result = {"refused": str(exc)}
        code = 2
    else:
        code = 0
    sys.stdout.buffer.write(encode(result).encode() + b"\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
