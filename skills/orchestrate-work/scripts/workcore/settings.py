"""Portable workflow inputs. The controller supplies approvals separately from settings."""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tomllib


class Refused(ValueError):
    """An incomplete or conflicting request has no authority to advance work."""


def require(condition, reason):
    if not condition:
        raise Refused(reason)


def fields(record, required, optional=()):
    require(isinstance(record, dict), "expected an object")
    missing = set(required) - record.keys()
    unknown = record.keys() - set(required) - set(optional)
    require(not missing, f"missing fields {sorted(missing)}")
    require(not unknown, f"unknown fields {sorted(unknown)}")


def name(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][\w.:-]{0,127}", value, re.ASCII),
        "expected an identifier",
    )
    return value


def text(value):
    require(isinstance(value, str) and value.strip() and len(value) <= 4096, "expected bounded text")
    return value


def integer(value, minimum=0, maximum=2**63 - 1):
    require(type(value) is int and minimum <= value <= maximum, "integer outside allowed range")
    return value


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON field {key}")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def directory(value):
    path = Path(text(value))
    require(path.is_absolute() and ".." not in path.parts, "absolute directory required")
    for item in (*reversed(path.parents), path):
        info = item.lstat()
        require(
            stat.S_ISDIR(info.st_mode)
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f"unsafe directory {item}",
        )
    require(path.resolve(strict=True) == path, "directory alias")
    return str(path)


def checkout(value):
    path = directory(value)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", path, "rev-parse", "--show-toplevel", "--verify", "HEAD"],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    lines = result.stdout.splitlines()
    require(
        result.returncode == 0 and len(lines) == 2 and Path(lines[0]) == Path(path),
        "checkout must be an exact Git root with a HEAD",
    )
    return path, lines[1]


LAYERS = ("personal", "project", "run", "workstream")
ROLES = {"coordinator", "worker", "reviewer", "verifier"}
LIMITS = {
    "threshold",
    "rounds",
    "memory_floor",
    "verification_rounds",
    "verification_reserve",
    "verification_ceiling",
}


DEFAULT_SCORING = {
    "plan": "Default quality scale",
    "good_from": 8,
    "bands": {
        "0-7": "Poor implementation with multiple issues. Rework required.",
        "8": "Good, with gaps in quality or path coverage.",
        "9": "Good, with stronger supporting evidence and confidence despite remaining gaps.",
        "10": "Excellent. All paths exercised and the agreed behavior formally verified.",
    },
    "top_proof": {"paths": "All in-scope paths exercised", "formal": "Formal guarantee and its assumptions"},
}


def scoring(policy, threshold):
    """One complete interpretation per plan. Never inherit individual bands."""
    fields(policy, {"plan", "good_from", "bands", "top_proof"})
    text(policy["plan"])
    first = integer(policy["good_from"], 0, 10)
    require(isinstance(policy["bands"], dict), "expected score bands")
    covered: set[int] = set()
    for band, meaning in policy["bands"].items():
        require(re.fullmatch(r"(?:10|[0-9])(?:-(?:10|[0-9]))?", band), "invalid score band")
        ends = band.split("-")
        low, high = int(ends[0]), int(ends[-1])
        span = set(range(low, high + 1))
        require(
            span and covered.isdisjoint(span) and not low < first <= high, "overlap or ambiguous good score"
        )
        covered.update(span)
        text(meaning)
    require(covered == set(range(11)), "score bands must cover 0 through 10")
    proof = policy["top_proof"]
    require(isinstance(proof, dict) and proof, "name the proof for a top score")
    for label, expectation in proof.items():
        require(re.fullmatch(r"[a-z][a-z0-9_-]*", label), "invalid proof label")
        text(expectation)
    require(
        threshold >= first,
        f"floor {threshold} conflicts with good scores starting at {first}. Confirm a revised floor or an explicit verification plan scale",
    )
    return policy


def resolve(layers):
    """Merge whole role routes so an inherited effort cannot change a selected pair."""
    fields(layers, (), LAYERS)
    routes, limits, origins = {}, {}, {}
    policy = DEFAULT_SCORING
    for level in LAYERS:
        if level not in layers:
            continue
        path = Path(text(layers[level]))
        require(path.is_absolute() and ".." not in path.parts, "absolute configuration path required")
        directory(str(path.parent))
        info = path.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "expected a regular configuration file",
        )
        with path.open("rb") as source:
            raw = tomllib.load(source)
        fields(raw, {"version"}, {"routes", "limits", "scoring"})
        if "scoring" in raw:
            policy = raw["scoring"]
            origins["scoring"] = level
        integer(raw["version"], 1, 1)
        settings = raw.get("limits", {})
        fields(settings, (), LIMITS)
        for key, value in settings.items():
            if key == "threshold":
                limits[key] = integer(value, 0, 10)
            else:
                limits[key] = integer(value, 0 if key == "verification_reserve" else 1)
            origins[f"limits.{key}"] = level
        choices = raw.get("routes", {})
        require(isinstance(choices, dict), "expected routes table")
        for key, route in choices.items():
            name(key)
            fields(route, {"role", "model", "effort"})
            require(route["role"] in ROLES, "unknown role")
            name(route["model"])
            name(route["effort"])
            routes[key] = route
            origins[f"routes.{key}"] = level
    fields(limits, {"threshold", "rounds"}, LIMITS)
    require(
        limits.get("verification_reserve", 0) <= limits.get("verification_ceiling", 2**63 - 1),
        "reserve exceeds verification ceiling",
    )
    require({r["role"] for r in routes.values()} == ROLES, "missing role route")
    return {
        "version": 1,
        "routes": routes,
        "limits": limits,
        "origins": origins,
        "scoring": scoring(policy, limits["threshold"]),
    }


def preview(request):
    fields(request, {"layers", "host", "project", "roots", "checkout", "coord", "controller", "contract"})
    cfg = resolve(request["layers"])
    roots = request["roots"]
    require(isinstance(roots, list) and roots, "expected project roots")
    roots = sorted(directory(p) for p in roots)
    require(len(set(map(Path, roots))) == len(roots), "duplicate root")
    repo, head = checkout(request["checkout"])
    require(any(Path(repo).is_relative_to(root) for root in roots), "checkout outside project")
    contract = text(request["contract"])
    require(re.fullmatch("[0-9a-f]{64}", contract), "contract digest required")
    cfg.update(
        host=name(request["host"]),
        project=name(request["project"]),
        roots=roots,
        checkout=repo,
        head=head,
        coord=directory(request["coord"]),
        controller=name(request["controller"]),
        contract=contract,
    )
    return {"config": cfg, "revision": digest(encode(cfg).encode())}


def placement(cfg, route_id, subject, observed):
    route = cfg["routes"].get(name(route_id))
    require(route is not None, "unselected route")
    fields(
        observed,
        {
            "subject",
            "host",
            "project",
            "roots",
            "cwd",
            "checkout",
            "head",
            "coord",
            "model",
            "effort",
            "source",
        },
    )
    text(observed["source"])
    require(observed["subject"] == name(subject), "wrong subject")
    for key in ("host", "project", "head"):
        require(observed[key] == cfg[key], f"wrong {key}")
    for key in ("model", "effort"):
        require(observed[key] == route[key], f"wrong {key}")
    require(
        isinstance(observed["roots"], list)
        and sorted(directory(p) for p in observed["roots"]) == cfg["roots"],
        "project roots changed",
    )
    for key in ("cwd", "checkout", "coord"):
        expected = cfg["checkout" if key == "cwd" else key]
        require(directory(observed[key]) == expected, f"wrong {key}")
    require(checkout(cfg["checkout"])[1] == cfg["head"], "checkout moved")
    return route["role"]
