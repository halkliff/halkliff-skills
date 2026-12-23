"""Single-controller state. SQLite serializes independent controller invocations."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
import stat

from . import assurance, continuity, landing, migration, resources, retirement, verification
from .settings import decode, digest, directory, encode, name, preview, require, text, fields


SCHEMA = (
    """
CREATE TABLE run (
    id TEXT PRIMARY KEY, config TEXT NOT NULL, revision TEXT NOT NULL, approval TEXT NOT NULL
);
CREATE TABLE participant (
    id TEXT PRIMARY KEY, route TEXT NOT NULL, role TEXT NOT NULL, source TEXT NOT NULL, selected TEXT NOT NULL
);
CREATE TABLE outcome (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES participant,
    criteria TEXT NOT NULL, responsibilities TEXT NOT NULL, authority TEXT NOT NULL, rounds INTEGER DEFAULT 0, round_cap INTEGER NOT NULL,
    current INTEGER DEFAULT 0, state TEXT DEFAULT 'ready', hold TEXT,
    generation INTEGER DEFAULT 0, blocked INTEGER DEFAULT 0, cycle INTEGER DEFAULT 0, verification_cap INTEGER DEFAULT 3, examined INTEGER DEFAULT 0, reserved_check INTEGER DEFAULT 0, examiner TEXT, independent_review INTEGER DEFAULT 0
);
CREATE TABLE attempt (
    task TEXT REFERENCES outcome, number INTEGER, worker TEXT REFERENCES participant,
    grant_ref TEXT UNIQUE NOT NULL, resource TEXT NOT NULL, memory INTEGER NOT NULL,
    live INTEGER DEFAULT 1, stop_ref TEXT, candidate TEXT, result_ref TEXT, artifact TEXT,
    PRIMARY KEY(task, number)
);
CREATE UNIQUE INDEX exclusive_resource ON attempt(resource) WHERE live;
CREATE UNIQUE INDEX exclusive_worker ON attempt(worker) WHERE live;
CREATE TABLE assessment (
    task TEXT, number INTEGER, role TEXT, actor TEXT REFERENCES participant,
    candidate TEXT NOT NULL, scores TEXT NOT NULL, evidence TEXT NOT NULL,
    passed INTEGER NOT NULL, PRIMARY KEY(task, number, role), UNIQUE(task, number, actor),
    FOREIGN KEY(task, number) REFERENCES attempt
);
CREATE TABLE decision (
    task TEXT, number INTEGER, action TEXT, actor TEXT NOT NULL, source TEXT NOT NULL,
    PRIMARY KEY(task, number, action), FOREIGN KEY(task, number) REFERENCES attempt
);
CREATE TABLE hold_event (
    task TEXT REFERENCES outcome, id TEXT, action TEXT, source TEXT NOT NULL,
    PRIMARY KEY(task, id, action)
);
CREATE TABLE refusal (
    id INTEGER PRIMARY KEY, task TEXT NOT NULL, number INTEGER, action TEXT NOT NULL,
    actor TEXT NOT NULL, request_hash TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE TABLE effect (
    id TEXT PRIMARY KEY, request_hash TEXT, action TEXT, task TEXT, actor TEXT,
    number INTEGER, receipt TEXT
);
"""
    + assurance.SCHEMA
    + continuity.SCHEMA
    + landing.SCHEMA
    + resources.SCHEMA
    + retirement.SCHEMA
    + verification.SCHEMA
    + migration.SCHEMA
)


def state_path(coord):
    root = Path(directory(coord))
    path = root / "workflow.sqlite3"
    for suffix in ("", "-journal", "-shm", "-wal"):
        target = path.with_name(path.name + suffix)
        try:
            info = target.lstat()
        except FileNotFoundError:
            continue
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f"unsafe state path {target}",
        )
    return path


def initialize(coord, request):
    fields(request, {"run", "settings", "revision", "approval"})
    run = name(request["run"])
    approval = text(request["approval"])
    resolved = preview(request["settings"])
    require(resolved["revision"] == request["revision"], "preview changed")
    require(resolved["config"]["coord"] == directory(coord), "wrong coordination root")
    pin = migration.runtime()
    path = state_path(coord)
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA auto_vacuum=FULL")
        db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA)
        db.execute("INSERT INTO runtime_selection VALUES(1,0,?,NULL)", (encode(pin),))
        db.execute(
            "INSERT INTO run VALUES (?,?,?,?)",
            (run, encode(resolved["config"]), resolved["revision"], approval),
        )
    return {"run": run, "revision": resolved["revision"]}


@contextmanager
def transaction(coord, *, readonly=False, epoch=0, migrating=False, publishing=False):
    path = state_path(coord)
    mode = "ro" if readonly else "rw"
    with closing(sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN" if readonly else "BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM run").fetchone()
        require(row and digest(row["config"].encode()) == row["revision"], "configuration changed")
        cfg = decode(row["config"])
        require(cfg["coord"] == str(path.parent), "coordination root changed")
        if not migrating:
            migration.guard(db, epoch, not readonly or publishing)
        yield db, row, cfg


def project_outcomes(db, rows):
    return [dict(row, dependency_pending=continuity.unsettled(db, row["id"])) for row in rows]


def waiting(db, owner=None):
    return [
        dict(r)
        for r in db.execute(
            """
        SELECT task,topic,serial FROM delivery JOIN outcome ON task=id
        WHERE ack IS NULL AND (? IS NULL OR owner=?) ORDER BY task,topic,serial
    """,
            (owner, owner),
        )
    ]


def status(db, run, cfg):
    rows = db.execute("""
        SELECT o.id, o.owner, o.current AS attempt, o.state, o.hold, o.rounds,o.cycle,o.examiner,
               o.round_cap + coalesce((SELECT sum(extra) FROM extension WHERE task=o.id),0) AS round_limit,
               a.worker, a.candidate, a.result_ref, a.live, a.resource, a.memory, o.blocked, o.generation,
               (SELECT name FROM label WHERE task=o.id ORDER BY rowid DESC LIMIT 1) AS label
        FROM outcome o LEFT JOIN attempt a ON a.task=o.id AND a.number=o.current
        ORDER BY o.id
    """)
    return {
        "run": run["id"],
        "revision": run["revision"],
        "runtime": migration.selection(db),
        "runtime_history": [
            dict(row) | {"proposal": decode(row["proposal"])}
            for row in db.execute("SELECT * FROM handover ORDER BY rowid")
        ],
        **resources.accounting(db),
        **verification.status(db),
        **landing.inventory(db),
        "config": cfg,
        "outcomes": project_outcomes(db, rows),
        "cleanup_pending": retirement.pending(db),
        "publication_pending": [r[0] for r in db.execute("SELECT filename FROM pending_write")],
        "unconfirmed_creations": [
            r[0]
            for r in db.execute(
                "SELECT CASE WHEN data IS NULL THEN filename ELSE staging END FROM pending_write WHERE token IS NULL"
            )
        ],
        "failure_summaries": [dict(row) for row in db.execute("SELECT * FROM failure_summary")],
        "next_generation": db.execute("SELECT closed FROM sequence").fetchone()[0],
        "participants": [dict(row) for row in db.execute("SELECT * FROM participant ORDER BY id")],
        "passing": [
            dict(
                task=r[0],
                attempt=r[1],
                candidate=decode(r[2])["candidate"],
                finding=decode(r[2])["finding"],
                refs=(decode(r[2]).get("pins") or {}).get("refs", {}),
            )
            for r in db.execute(
                "SELECT task,number,source FROM decision WHERE action IN ('improve','fallback') ORDER BY task,number DESC"
            )
        ],
        "attempts": [dict(row) for row in db.execute("SELECT * FROM attempt ORDER BY task,number")],
        "dependencies": [dict(row) for row in db.execute("SELECT * FROM edge ORDER BY task,upstream")],
        "transfers": [dict(row) for row in db.execute("SELECT * FROM transfer ORDER BY rowid")],
        "extensions": [dict(row) for row in db.execute("SELECT * FROM extension ORDER BY task,source")],
        "criteria_history": [
            dict(r) for r in db.execute("SELECT * FROM criteria_history ORDER BY task,generation")
        ],
        "awaiting_ack": waiting(db),
        "reconciled": [
            dict(r) for r in db.execute("SELECT * FROM notice_resolution ORDER BY task,topic,serial")
        ],
        "deliveries": [dict(r) for r in db.execute("SELECT * FROM delivery ORDER BY task,topic,serial")],
        "corrections": [
            dict(row) for row in db.execute("SELECT * FROM correction ORDER BY task, generation")
        ],
        "pending": [
            dict(row) for row in db.execute("SELECT * FROM notice WHERE pending ORDER BY task,topic")
        ],
        "effects": [
            dict(row) for row in db.execute("SELECT id,actor,action,task,number FROM effect ORDER BY id")
        ],
        "premises": [dict(row) for row in db.execute("SELECT * FROM premise ORDER BY id, version")],
        "challenges": [dict(row) for row in db.execute("SELECT * FROM challenge ORDER BY task,number")],
        "refusals": db.execute("SELECT COUNT(*) FROM refusal").fetchone()[0],
    }


def recover(db, run, cfg, request):
    """Return a controller-filtered read model. This operation cannot wake or dispatch."""
    fields(request, {"actor", "run", "revision"}, {"epoch"})
    require(request["run"] == run["id"] and request["revision"] == run["revision"], "wrong run or revision")
    if request["actor"] == cfg["controller"]:
        return status(db, run, cfg)
    owner = name(request["actor"])
    continuity.require_role(db, owner, "coordinator")
    rows = db.execute(
        """
        SELECT o.id,o.owner,o.state,o.blocked,o.cycle,o.hold IS NOT NULL AS held,o.current AS attempt,
            CASE WHEN o.owner=? THEN a.worker END AS worker,
            CASE WHEN o.owner=? THEN a.live END AS live
        FROM outcome o LEFT JOIN attempt a ON a.task=o.id AND a.number=o.current
        WHERE o.owner=? OR o.id IN (
            SELECT upstream FROM edge JOIN outcome ON task=id WHERE owner=?
            UNION SELECT upstream FROM subscription JOIN outcome ON task=id WHERE owner=?
        ) ORDER BY o.id
    """,
        (owner,) * 5,
    )
    notes = db.execute(
        """SELECT task,topic,serial FROM notice JOIN outcome ON task=id
        WHERE owner=? AND pending ORDER BY task,topic""",
        (owner,),
    )
    return {
        "revision": run["revision"],
        "epoch": migration.selection(db)["epoch"],
        "outcomes": project_outcomes(db, rows),
        "pending": [dict(row) for row in notes],
        "awaiting_ack": waiting(db, owner),
    }
