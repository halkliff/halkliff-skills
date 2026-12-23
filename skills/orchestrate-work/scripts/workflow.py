#!/usr/bin/env python3
"""Read one controller request from standard input and return one JSON result."""

import argparse
import sqlite3
import sys
from pathlib import Path

if sys.version_info < (3, 14):
    sys.exit("workflow requires Python 3.14 or later")

sys.path.insert(0, str(Path(__file__).resolve().parent))

from workcore import continuity, landing, views, verification
from workcore.custody import protected_root
from workcore.runtime import execute
from workcore.settings import decode, encode, preview, require
from workcore.store import initialize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=(
            "preview",
            "init",
            "status",
            "recover",
            "enroll",
            "refresh",
            "open",
            "assign",
            "interrupt",
            "stopped",
            "failed",
            "submit",
            "confirm-readiness",
            "validation",
            "correct",
            "compare-assessment",
            "reassess",
            "hold",
            "resume",
            "assess",
            "begin-assessment",
            "abandon-assessment",
            "improve",
            "keep-pass",
            "accept",
            "integrate",
            "retire",
            "scratch",
            "cleanup",
            *sorted(
                views.ACTIONS
                | verification.ACTIONS
                | continuity.CONTROLS
                | continuity.ACTIONS
                | landing.ACTIONS
                | landing.ADMIN
            ),
        ),
    )
    parser.add_argument("--coord", help="absolute coordination directory")
    options = parser.parse_args()
    try:
        if options.action == "status":
            request = {}
        else:
            raw = sys.stdin.buffer.read(1_048_577)
            require(len(raw) <= 1_048_576, "request too large")
            request = decode(raw.decode("utf-8"))
        if options.action == "preview":
            result = preview(request)
        else:
            with protected_root(options.coord):
                if options.action == "init":
                    result = initialize(options.coord, request)
                elif options.action in views.ACTIONS:
                    result = views.read(options.coord, options.action, request)
                else:
                    result = execute(options.coord, options.action, request)
    except (ValueError, TypeError, OSError, sqlite3.Error) as error:
        result = {"refused": str(error)}
        code = 2
    else:
        code = 0
    sys.stdout.buffer.write(encode(result).encode() + b"\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
