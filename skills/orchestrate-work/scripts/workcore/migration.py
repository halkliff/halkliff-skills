"""Transfer a quiescent portable workflow between two independently qualified installations."""

import hashlib
from pathlib import Path
import re
import stat

from . import continuity, resources
from .custody import result_file
from .settings import checkout, decode, digest, directory, encode, fields, integer, name, require, text

ACTIONS = ("migration-preview", "migration-stage", "migration-verify", "migration-apply", "migration-abort")

SCHEMA = """
CREATE TABLE runtime_selection (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1), epoch INTEGER NOT NULL, active TEXT NOT NULL,
    pending TEXT REFERENCES handover(id)
);
CREATE TABLE handover (
    id TEXT PRIMARY KEY, proposal TEXT NOT NULL, approval TEXT NOT NULL,
    verifier TEXT, evidence TEXT, disposition TEXT, decision TEXT
);
CREATE TABLE migration_receipt (
    operation TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, receipt TEXT NOT NULL
);
"""

SKILLS = Path(__file__).resolve().parents[3]
WORKFLOW = "orchestrate-work/scripts/workflow.py"
CONFIGURE = "configure-orchestration/scripts/configure.py"
CORE = "orchestrate-work/scripts/workcore/"
GUARDS = (
    WORKFLOW,
    CONFIGURE,
    *(
        CORE + key + ".py"
        for key in (
            "configuration",
            "migration",
            "runtime",
            "store",
            "views",
            "settings",
            "custody",
            "assurance",
        )
    ),
)


def identity(value):
    return digest(encode(value).encode())


def runtime(root=SKILLS):
    """Bind the two entry points and their local modules, including their physical location."""
    root = Path(directory(str(root)))
    scripts = Path(directory(str(root / CORE)))
    inputs = {WORKFLOW, CONFIGURE, *(CORE + path.name for path in scripts.glob("*.py"))}
    manifest = {}
    for parent in {(root / key).parent for key in inputs}:
        directory(str(parent))
    for key in sorted(inputs):
        path = root / key
        info = path.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            and info.st_nlink == 1,
            "unsafe runtime input",
        )
        manifest[key] = digest(path.read_bytes())
    required = {
        CORE + key + ".py"
        for key in (
            "continuity",
            "dashboard",
            "git_port",
            "knowledge",
            "landing",
            "resources",
            "retirement",
            "verification",
        )
    }
    require(set(GUARDS) | required <= manifest.keys(), "incompatible runtime, use verified handoff")
    return dict(
        root=str(root), contents=identity(manifest), guards=identity({k: manifest[k] for k in GUARDS})
    )


def selection(db):
    require(
        db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='runtime_selection'").fetchone(),
        "unbound legacy workflow, use its original pin and verified handoff",
    )
    row = db.execute("SELECT * FROM runtime_selection WHERE singleton=1").fetchone()
    require(row is not None, "missing runtime selection")
    return dict(epoch=row["epoch"], active=decode(row["active"]), pending=row["pending"])


def guard(db, epoch, writing):
    selected = selection(db)
    require(selected["active"] == runtime(), "wrong runtime pin")
    if writing:
        require(not selected["pending"], "migration in progress")
        require(integer(epoch) == selected["epoch"], "stale runtime epoch")


def checkpoint(root, records):
    fields(records, {"plan", "verification", "custody"})
    require(len(set(text(value).casefold() for value in records.values())) == 3, "distinct records required")
    hashes = {}
    for key, filename in records.items():
        require(
            re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*\.(md|json|txt)", filename), "expected local record"
        )
        with result_file(root, filename, create=False) as stream:
            data = stream.read(8_388_609)
            require(0 < len(data) <= 8_388_608, "empty or oversized record")
            hashes[key] = digest(data)
    return hashes


def snapshot(db, cfg):
    """Fingerprint the operational tables in one transaction. Migration bookkeeping is separate."""
    require(checkout(cfg["checkout"])[1] == cfg["head"], "checkout changed")
    require(not db.execute("SELECT 1 FROM attempt WHERE live").fetchone(), "live attempt")
    require(
        not db.execute("SELECT 1 FROM outcome WHERE examiner IS NOT NULL").fetchone(), "active examination"
    )
    require(
        not db.execute("SELECT 1 FROM reservation WHERE consumed IS NULL").fetchone(), "unsettled charges"
    )
    require(
        not db.execute(
            "SELECT 1 FROM landing WHERE permit IS NOT NULL AND withdrawn IS NULL AND observed IS NULL"
        ).fetchone(),
        "unresolved landing authority",
    )
    rows = db.execute("SELECT id,hold,state FROM outcome").fetchall()
    require(all(row["hold"] or row["state"] == "retired" for row in rows), "hold every open outcome")
    root = Path(cfg["coord"])
    require(
        not db.execute(
            "SELECT 1 FROM pending_removal UNION ALL SELECT 1 FROM pending_ref UNION ALL SELECT 1 FROM pending_write"
        ).fetchone(),
        "cleanup pending",
    )
    require(
        not db.execute("SELECT 1 FROM verification WHERE running IS NOT NULL").fetchone(),
        "active examination",
    )
    for filename, candidate in db.execute(
        "SELECT artifact,candidate FROM verification WHERE artifact IS NOT NULL"
    ):
        resources.read_content(root, filename, candidate)
    # Only live bindings survive retirement.
    for row in db.execute("SELECT task,number FROM inputs"):
        resources.confirm_inputs(db, root, *row)
    for row in db.execute("SELECT task,number,candidate FROM attempt WHERE candidate IS NOT NULL"):
        resources.payload(db, root, *row)
    state = hashlib.sha256()
    tables = db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name")
    for table, sql in tables:
        if table in {"runtime_selection", "handover", "migration_receipt"}:
            continue
        require(re.fullmatch("[a-z_]+", table), "unexpected table")
        state.update(encode([table, sql]).encode())
        for row in db.execute(f'SELECT * FROM "{table}" ORDER BY rowid'):
            state.update(encode(list(row)).encode())
    return state.hexdigest()


def proposal(db, cfg, selected, args):
    fields(args, {"target", "records"})
    old = selected["active"]
    new = runtime(directory(args["target"]))
    require(old == runtime(old["root"]), "source pin changed")
    require(not Path(new["root"]).samefile(old["root"]), "same runtime")
    require(new["guards"] == old["guards"], "incompatible runtime, use verified handoff")
    return dict(
        source=old,
        target=new,
        epoch=selected["epoch"],
        records=args["records"],
        files=checkpoint(Path(cfg["coord"]), args["records"]),
        state=snapshot(db, cfg),
    )


def transfer(db, run, cfg, action, command):
    fields(
        command, {"actor", "run", "revision", "args"}, () if action == "migration-preview" else ("operation",)
    )
    require(command["run"] == run["id"] and command["revision"] == run["revision"], "wrong run or revision")
    actor = name(command["actor"])
    if action == "migration-verify":
        continuity.require_role(db, actor, "verifier")
    else:
        require(actor == cfg["controller"], "controller required")
    args = command["args"]
    selected = selection(db)
    caller = runtime()
    if action == "migration-preview":
        require(
            caller == selected["active"] and not selected["pending"],
            "current runtime required with no pending transfer",
        )
        plan = proposal(db, cfg, selected, args)
        return dict(proposal=plan, expected=identity(plan))
    op = name(command.get("operation"))
    key = identity([caller, action, command])
    prior = db.execute("SELECT * FROM migration_receipt WHERE operation=?", (op,)).fetchone()
    if prior:
        require(prior["fingerprint"] == key, "different migration operation")
        return decode(prior["receipt"])
    if action == "migration-stage":
        fields(args, {"proposal", "approval"})
        require(
            caller == selected["active"] and not selected["pending"],
            "current runtime required with no pending transfer",
        )
        request = args["proposal"]
        fields(request, {"source", "target", "epoch", "records", "files", "state"})
        fields(request["target"], {"root", "contents", "guards"})
        plan = proposal(db, cfg, selected, dict(target=request["target"]["root"], records=request["records"]))
        require(encode(plan) == encode(request), "stale preview")
        db.execute(
            "INSERT INTO handover(id,proposal,approval) VALUES(?,?,?)",
            (op, encode(plan), text(args["approval"])),
        )
        db.execute("UPDATE runtime_selection SET pending=?", (op,))
        result = dict(id=op, stage="staged", expected=identity(plan))
    else:
        fields(args, {"id", "expected", "source"})
        source = text(args["source"])
        stage = name(args["id"])
        require(selected["pending"] == stage, "not the staged transfer")
        row = db.execute("SELECT * FROM handover WHERE id=?", (stage,)).fetchone()
        plan = decode(row["proposal"])
        require(identity(plan) == args["expected"], "wrong checkpoint")
        require(
            plan["source"] == selected["active"] and selected["epoch"] == plan["epoch"], "superseded transfer"
        )
        if action == "migration-abort":
            require(caller == selected["active"], "only source may abort")
            db.execute("UPDATE runtime_selection SET pending=NULL,epoch=epoch+1")
            result = dict(id=stage, stage="aborted", epoch=selected["epoch"] + 1)
        else:
            require(caller == plan["target"], "run from the proposed runtime")
            observed = proposal(db, cfg, selected, dict(target=caller["root"], records=plan["records"]))
            require(observed == plan, "checkpoint changed")
            if action == "migration-verify":
                require(row["verifier"] is None, "already verified")
                db.execute("UPDATE handover SET verifier=?,evidence=? WHERE id=?", (actor, source, stage))
                result = dict(id=stage, stage="verified", expected=identity(plan))
            else:
                require(action == "migration-apply" and row["verifier"], "independent verification required")
                continuity.require_role(db, row["verifier"], "verifier")
                db.execute(
                    "UPDATE runtime_selection SET active=?,pending=NULL,epoch=epoch+1", (encode(caller),)
                )
                result = dict(id=stage, stage="selected", epoch=selected["epoch"] + 1)
        if action != "migration-verify":
            db.execute(
                "UPDATE handover SET disposition=?,decision=? WHERE id=?", (result["stage"], source, stage)
            )
    db.execute("INSERT INTO migration_receipt VALUES(?,?,?)", (op, key, encode(result)))
    return result
