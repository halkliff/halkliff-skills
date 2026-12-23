"""Explicit, run-local recall of a selected version of a non-authoritative fact."""

from .settings import fields, integer, name, require, text

SCHEMA = """
CREATE TABLE memory_choice (
    enabled INTEGER NOT NULL, source TEXT UNIQUE NOT NULL
);
CREATE TABLE selection (
    task TEXT REFERENCES outcome, premise TEXT, version INTEGER, role TEXT,
    source TEXT UNIQUE, PRIMARY KEY(task,premise,version,role),
    FOREIGN KEY(premise,version) REFERENCES premise
);
CREATE TABLE checkpoint (
    task TEXT REFERENCES outcome, generation INTEGER, attempt INTEGER, kind TEXT,
    detail TEXT, source TEXT UNIQUE, resolved TEXT UNIQUE
);
"""
CONTROLS = {"recall-policy", "select-fact", "flag", "clear-flag"}


def enabled(db):
    current = db.execute("SELECT enabled FROM memory_choice ORDER BY rowid DESC LIMIT 1").fetchone()
    return bool(current and current[0])


def control(db, args, action):
    source = text(args.get("source"))
    if action == "recall-policy":
        fields(args, {"enabled", "source"})
        require(type(args["enabled"]) is bool, "expected boolean")
        db.execute("INSERT INTO memory_choice VALUES(?,?)", (int(args["enabled"]), source))
        return {"enabled": args["enabled"]}
    task = name(args.get("task"))
    row = db.execute("SELECT * FROM outcome WHERE id=?", (task,)).fetchone()
    require(row, "unknown outcome or retired")
    if action == "select-fact":
        fields(args, {"task", "premise", "version", "role", "source"})
        require(enabled(db), "recall disabled")
        key = name(args["premise"])
        version = integer(args["version"], 1)
        role = args["role"]
        require(role in ("coordinator", "worker"), "unsupported audience")
        item = db.execute("SELECT * FROM premise WHERE id=? ORDER BY version DESC LIMIT 1", (key,)).fetchone()
        require(
            item and version == item["version"] and item["kind"] in ("observation", "estimate", "proposal"),
            "only current non-authoritative context may be selected",
        )
        db.execute("INSERT INTO selection VALUES(?,?,?,?,?)", (task, key, version, role, source))
        return {"selected": key, "version": version, "task": task, "role": role}
    if action == "clear-flag":
        fields(args, {"task", "flag", "source"})
        count = db.execute(
            "UPDATE checkpoint SET resolved=? WHERE task=? AND source=? AND resolved IS NULL",
            (source, task, text(args["flag"])),
        ).rowcount
        require(count == 1, "unknown or resolved flag")
        return {"resolved": args["flag"]}
    fields(args, {"task", "attempt", "generation", "kind", "detail", "source"})
    require(row["state"] != "retired", "outcome retired")
    require(
        integer(args["attempt"]) == row["current"] and integer(args["generation"]) == row["generation"],
        "obsolete observation",
    )
    kind = args["kind"]
    require(kind in ("author", "risk", "fact", "aging"), "unknown flag")
    if kind == "aging":
        require(row["state"] not in ("integrated", "retired"), "queue already closed")
        db.execute(
            "INSERT INTO challenge(task,number,reason) VALUES(?,?,?)",
            (task, row["current"], text(args["detail"])),
        )
    db.execute(
        "INSERT INTO checkpoint VALUES(?,?,?,?,?,?,NULL)",
        (task, row["generation"], row["current"], kind, text(args["detail"]), source),
    )
    return {"flag": source, "owner": row["owner"]}


def recall(db, cfg, actor, args):
    fields(args, {"task", "project", "subjects"})
    require(args["project"] == cfg["project"], "wrong project")
    task = name(args["task"])
    subjects = args["subjects"]
    require(isinstance(subjects, list) and 0 < len(subjects) <= 32, "choose up to 32 subjects")
    keys = {name(key) for key in subjects}
    row = db.execute(
        """SELECT o.owner,o.hold,o.state,o.blocked,a.worker,a.live FROM outcome o
                       LEFT JOIN attempt a ON o.id=a.task AND o.current=a.number WHERE o.id=?""",
        (task,),
    ).fetchone()
    require(
        row and not row["hold"] and not row["blocked"] and row["state"] != "retired", "no current assignment"
    )
    if actor == row["owner"]:
        role = "coordinator"
    else:
        require(row["live"] and row["worker"] == actor and row["state"] == "active", "not the current worker")
        role = "worker"
    from .continuity import require_role

    require_role(db, actor, role)
    facts = []
    if enabled(db):
        for key in sorted(keys):
            item = db.execute(
                """SELECT p.id,p.version,p.scope,p.kind,p.wording FROM premise p
                JOIN selection s ON s.premise=p.id AND s.version=p.version
                WHERE s.task=? AND s.role=? AND p.id=? AND
                NOT EXISTS(SELECT 1 FROM premise newer WHERE newer.id=p.id AND newer.version>p.version)""",
                (task, role, key),
            ).fetchone()
            if item:
                facts.append(dict(item))
    return {"enabled": enabled(db), "facts": facts, "authority": False}
