"""One preview procedure. Text proposals leave source ownership with the caller."""

from pathlib import Path
import re
import stat
import tomllib

from . import migration
from .store import transaction
from .custody import protected_root
from .runtime import execute
from .settings import LIMITS, digest, directory, fields, integer, name, preview, require, text

ACTIONS = ("preview", "propose", "impact", "configure", *migration.ACTIONS)


def propose(request):
    """Return a minimal edit to one simple numeric assignment without reserializing TOML."""
    fields(request, {"path", "before", "key", "value", "request"})
    path = Path(text(request["path"]))
    require(path.is_absolute() and ".." not in path.parts, "absolute settings file required")
    directory(str(path.parent))
    info = path.lstat()
    require(
        stat.S_ISREG(info.st_mode)
        and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        and info.st_size <= 1_048_576,
        "unsupported settings file",
    )
    data = path.read_bytes()
    require(digest(data) == request["before"], "settings file changed")
    key = name(request["key"])
    require(key in LIMITS, "unknown limit")
    value = (
        integer(request["value"], 0, 10)
        if key == "threshold"
        else integer(request["value"], 0 if key == "verification_reserve" else 1)
    )
    lines = data.decode("utf-8").splitlines(keepends=True)
    original = tomllib.loads("".join(lines))
    integer(original.get("version"), 1, 1)
    table = original.get("limits", {})
    require(isinstance(table, dict) and key in table, "missing limit")
    integer(table[key])
    in_table = False
    edits = []
    for i, line in enumerate(lines):
        if line.lstrip().startswith("["):
            in_table = bool(re.fullmatch(r"\s*\[limits\]\s*(?:#.*)?", line.rstrip("\r\n")))
        match = re.fullmatch(rf"[ \t]*{key}[ \t]*=[ \t]*([0-9]+)[ \t]*(?:#[^\r\n]*)?(?:\r?\n)?", line)
        if in_table and match:
            edits.append((i, match.span(1)))
    require(len(edits) == 1, "edit this TOML form in the original editor")
    i, (start, end) = edits[0]
    lines[i] = lines[i][:start] + str(value) + lines[i][end:]
    proposed = "".join(lines)
    previous = table[key]
    table[key] = value
    require(tomllib.loads(proposed) == original, "ambiguous edit")
    return dict(
        request=text(request["request"]),
        path=str(path),
        before=request["before"],
        key=key,
        old=previous,
        value=value,
        toml=proposed,
        after=digest(proposed.encode()),
        applied=False,
    )


def perform(action, request):
    if action == "preview":
        return preview(request)
    if action == "propose":
        return propose(request)
    fields(request, {"coord", "command"})
    command = request["command"]
    require(isinstance(command, dict), "expected a controller request")
    if action == "configure":
        name(command.get("operation"))
    with protected_root(request["coord"]):
        if action in migration.ACTIONS:
            with transaction(request["coord"], readonly=action == "migration-preview", migrating=True) as (
                db,
                run,
                cfg,
            ):
                return migration.transfer(db, run, cfg, action, command)
        return execute(request["coord"], action, command)
