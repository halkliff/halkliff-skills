"""Admission and terminal accounting for local, controller-mediated operations."""

import gzip
from pathlib import Path
import zlib
import re

from .custody import artifact, read_result, result_file
from .settings import Refused, decode, digest, encode, fields, integer, name, require, text

SCHEMA = """
CREATE TABLE allocation (
    id TEXT PRIMARY KEY, parent TEXT REFERENCES allocation, unit TEXT,
    ceiling INTEGER, authority TEXT
);
CREATE TABLE budget (
    task TEXT REFERENCES outcome, unit TEXT, pool TEXT REFERENCES allocation,
    PRIMARY KEY(task,unit)
);
CREATE TABLE reservation (
    task TEXT, number INTEGER, pool TEXT REFERENCES allocation, reserved INTEGER,
    consumed INTEGER, PRIMARY KEY(task,number,pool),
    FOREIGN KEY(task,number) REFERENCES attempt
);
CREATE TABLE terminal (
    task TEXT, number INTEGER, disposition TEXT, source TEXT,
    primary_failure TEXT, reporter_failure TEXT, observed TEXT, total INTEGER,
    PRIMARY KEY(task,number), FOREIGN KEY(task,number) REFERENCES attempt
);
CREATE TABLE inputs (
    task TEXT, number INTEGER, bindings TEXT, PRIMARY KEY(task,number),
    FOREIGN KEY(task,number) REFERENCES attempt
);
CREATE TABLE measurement (
    task TEXT, number INTEGER, source TEXT, available INTEGER, used INTEGER,
    PRIMARY KEY(task,number,source), FOREIGN KEY(task,number) REFERENCES attempt
);
"""


def allocate(db, args):
    fields(args, {"id", "unit", "ceiling", "authority"}, {"parent"})
    key = name(args["id"])
    unit = name(args["unit"])
    amount = integer(args["ceiling"])
    parent = None
    if "parent" in args:
        parent = name(args["parent"])
        row = db.execute("SELECT * FROM allocation WHERE id=?", (parent,)).fetchone()
        require(row and row["unit"] == unit, "wrong parent allocation")
        require(not db.execute("SELECT 1 FROM budget WHERE pool=?", (parent,)).fetchone(), "already assigned")
        used = db.execute(
            "SELECT coalesce(sum(ceiling),0) FROM allocation WHERE parent=?", (parent,)
        ).fetchone()[0]
        require(used + amount <= row["ceiling"], "parent ceiling exceeded")
    db.execute(
        "INSERT INTO allocation VALUES(?,?,?,?,?)", (key, parent, unit, amount, text(args["authority"]))
    )
    return {"allocated": amount, "unit": unit}


def bind(db, task, args):
    fields(args, {"pool"})
    pool = name(args["pool"])
    row = db.execute("SELECT unit FROM allocation WHERE id=?", (pool,)).fetchone()
    require(
        row and not db.execute("SELECT 1 FROM allocation WHERE parent=?", (pool,)).fetchone(),
        "expected leaf allocation",
    )
    require(task["current"] == 0, "accounting already started")
    db.execute("INSERT INTO budget VALUES(?,?,?)", (task["id"], row[0], pool))
    return {"pool": pool}


def remaining(db, pool):
    return db.execute(
        """
        SELECT ceiling - coalesce((SELECT sum(coalesce(consumed,reserved))
            FROM reservation WHERE pool=id),0) - coalesce((SELECT amount FROM spent WHERE pool=id),0) FROM allocation WHERE id=?
    """,
        (pool,),
    ).fetchone()[0]


def budgets(db, key):
    return {r["unit"]: r["pool"] for r in db.execute("SELECT * FROM budget WHERE task=?", (key,))}


def available(db, key):
    if db.execute("SELECT 1 FROM reservation WHERE task=? AND consumed IS NULL", (key,)).fetchone():
        return False
    return all(remaining(db, pool) > 0 for pool in budgets(db, key).values())


def manifest(root, raw):
    """Upgrade legacy aliases in their own namespace, before reserving any capacity."""
    fields(raw, {"version", "current", "shared"}, {"historical", "prior_tree", "original_stock"})
    version = integer(raw["version"], 1, 2)
    aliases = raw.keys() & {"historical", "prior_tree", "original_stock"}
    require(len(aliases) == 1 and (version == 1 or "historical" in aliases), "ambiguous historical namespace")
    (history,) = aliases
    result: dict[str, dict] = {}
    for scope in ("current", "historical", "shared"):
        entries = raw[history if scope == "historical" else scope]
        require(isinstance(entries, dict), "expected named inputs")
        result[scope] = {}
        for key, entry in entries.items():
            name(key)
            fields(entry, {"file", "sha256"})
            filename = text(entry["file"])
            require(re.fullmatch(r"[A-Za-z0-9_-]+[.](?:txt|json|bin)", filename), "unsafe input path")
            with result_file(root, filename, create=False) as stream:
                data = stream.read(1_048_577)
                require(len(data) <= 1_048_576 and digest(data) == entry["sha256"], "input digest mismatch")
            result[scope][key] = entry
    return {"version": 2, **result}


def confirm_inputs(db, root, task, number):
    row = db.execute("SELECT bindings FROM inputs WHERE task=? AND number=?", (task, number)).fetchone()
    if row:
        try:
            manifest(root, decode(row[0]))
        except OSError as exc:
            raise Refused("retained input unavailable") from exc


def read_content(root, filename, candidate):
    require(re.fullmatch("[0-9a-f]{64}", candidate), "invalid evidence identity")
    raw = "result-" + candidate + ".txt"
    require(filename in (raw, raw + ".gz"), "wrong result reference")
    with result_file(root, filename, create=False) as stream:
        data = stream.read(1_048_577)
    require(len(data) <= 1_048_576, "oversized result")
    if filename.endswith(".gz"):
        decoder = zlib.decompressobj(wbits=31)
        try:
            data = decoder.decompress(data, 1_048_577)
        except zlib.error as exc:
            raise Refused("damaged result archive") from exc
        require(
            decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail, "damaged result archive"
        )
    require(len(data) <= 1_048_576 and digest(data) == candidate, "result bytes changed")
    return data.decode("utf-8")


def retain_content(db, root, candidate, payload):
    """Share only the bytes. The controller keeps separate attempt and decision rows."""
    require(isinstance(payload, str) and payload, "native result required")
    data = payload.encode("utf-8")
    require(len(data) <= 1_048_576 and digest(data) == candidate, "result digest mismatch")
    filename = "result-" + candidate + ".txt"
    compressed = gzip.compress(data, mtime=0)
    if len(compressed) < len(data):
        data = compressed
        filename += ".gz"
    from .retirement import prepare

    prepare(db, root, filename, data)
    return filename


def payload(db, root, key, number, candidate):
    ref = db.execute(
        "SELECT artifact FROM attempt WHERE task=? AND number=? AND candidate=?", (key, number, candidate)
    ).fetchone()
    require(ref and ref[0], "no matching result")
    if ref[0] == artifact(key, number, candidate):
        return read_result(root, key, number, candidate)
    return read_content(root, ref[0], candidate)


def reserve(db, cfg, key, number, args):
    pools = budgets(db, key)
    costs = args.get("reserve", {})
    fields(costs, pools.keys())
    for unit, pool in pools.items():
        amount = integer(costs[unit], 1)
        require(amount <= remaining(db, pool), "allocation exhausted")
        db.execute("INSERT INTO reservation VALUES(?,?,?,?,NULL)", (key, number, pool, amount))
    if "inputs" in args:
        from . import retirement

        root = Path(cfg["coord"])
        frozen = manifest(root, args["inputs"])
        for scope in ("current", "historical", "shared"):
            for item in frozen[scope].values():
                filename = item["file"]
                require(
                    not db.execute(
                        "SELECT 1 FROM pending_removal WHERE filename=? COLLATE NOCASE", (filename,)
                    ).fetchone(),
                    "input removal pending",
                )
                owner = db.execute(
                    "SELECT filename FROM owned WHERE filename=? COLLATE NOCASE", (filename,)
                ).fetchone()
                if owner:
                    require(owner[0] == filename, "use the registered input name")
                    retirement.own(db, root, key, "input/" + str(number), filename)
        db.execute("INSERT INTO inputs VALUES(?,?,?)", (key, number, encode(frozen)))


def settle(db, key, number, charges):
    rows = db.execute(
        """
        SELECT pool,unit,reserved FROM reservation JOIN allocation ON id=pool
        WHERE task=? AND number=? AND consumed IS NULL
    """,
        (key, number),
    ).fetchall()
    fields(charges, {r["unit"] for r in rows})
    for row in rows:
        amount = integer(charges[row["unit"]], 0, row["reserved"])
        db.execute(
            "UPDATE reservation SET consumed=? WHERE task=? AND number=? AND pool=?",
            (amount, key, number, row["pool"]),
        )


def finish(db, key, number, disposition, args):
    # An unresolved charge keeps the original reservation. Never infer zero from silence.
    if "charges" in args or disposition == "submitted":
        settle(db, key, number, args.get("charges", {}))
    observed = args.get("observed", [])
    require(
        isinstance(observed, list) and len({name(case) for case in observed}) == len(observed),
        "invalid observed cases",
    )
    total = args.get("total")
    if total is not None:
        require(disposition == "submitted" and integer(total, 1) == len(observed), "incomplete population")
    if disposition == "failed":
        text(args.get("primary"))
    db.execute(
        "INSERT INTO terminal VALUES(?,?,?,?,?,?,?,?)",
        (
            key,
            number,
            disposition,
            text(args["source"]),
            text(args["primary"]) if "primary" in args else None,
            text(args["reporter"]) if "reporter" in args else None,
            encode(observed),
            total,
        ),
    )


def measure(db, cfg, task, args):
    fields(args, {"source", "available", "used"})
    key = task["id"]
    require(task["state"] == "active" and not task["hold"] and not task["blocked"], "not running")
    free = integer(args["available"])
    db.execute(
        "INSERT INTO measurement VALUES(?,?,?,?,?)",
        (key, task["current"], text(args["source"]), free, integer(args["used"])),
    )
    stop = free < cfg["limits"].get("memory_floor", 0)
    if stop:
        db.execute("UPDATE outcome SET state='stopping' WHERE id=?", (key,))
    return {"stop_required": stop}


def accounting(db):
    return {
        "allocations": [
            dict(row, remaining=remaining(db, row["id"]) if not row["children"] else None)
            for row in db.execute(
                "SELECT *,EXISTS(SELECT 1 FROM allocation c WHERE c.parent=a.id) AS children FROM allocation a ORDER BY id"
            )
        ],
        "charges": [dict(row) for row in db.execute("SELECT * FROM reservation ORDER BY task,number,pool")],
        "terminal": [dict(row) for row in db.execute("SELECT * FROM terminal ORDER BY task,number")],
        "samples": [dict(row) for row in db.execute("SELECT * FROM measurement ORDER BY task,number,source")],
    }
