"""Expiry of workflow-owned bytes. A failed disposal stays pending until confirmed."""

import os
from pathlib import Path
import re
import secrets
import shutil
import stat

from .custody import result_file
from .settings import decode, digest, encode, fields, require

SCHEMA = """
CREATE TABLE owned (
    task TEXT, lifetime TEXT, filename TEXT, identity TEXT,
    PRIMARY KEY(task, lifetime, filename)
);
CREATE TABLE pending_write (filename TEXT PRIMARY KEY, staging TEXT UNIQUE, data BLOB, token TEXT);
CREATE TABLE pending_ref (repo TEXT, identity TEXT, name TEXT, expected TEXT, problem TEXT,
PRIMARY KEY(repo,name));
CREATE TABLE pending_removal (filename TEXT PRIMARY KEY, identity TEXT, problem TEXT);
CREATE TABLE failure_summary (task TEXT PRIMARY KEY, failed_attempts INTEGER, summary TEXT);
CREATE TABLE spent (pool TEXT PRIMARY KEY, amount INTEGER);
CREATE TABLE clearance (task TEXT PRIMARY KEY, number INTEGER, candidate TEXT, reviewer TEXT, verifier TEXT);
CREATE TABLE sequence (closed INTEGER);
INSERT INTO sequence VALUES (0);
"""


def identity(path):
    info = path.lstat()
    require(
        not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
        "redirected removal target",
    )
    directory = stat.S_ISDIR(info.st_mode)
    require(directory or (stat.S_ISREG(info.st_mode) and info.st_nlink == 1), "unsafe removal target")
    return encode([info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None), directory])


def claim(db, root, filename):
    """Check pending receipts and ownership before creating or reusing bytes."""
    require(
        not db.execute("SELECT 1 FROM pending_removal WHERE filename=?", (filename,)).fetchone(),
        "cleanup pending for this result",
    )
    existing = db.execute("SELECT identity FROM owned WHERE filename=?", (filename,)).fetchone()
    if existing:
        require(
            os.path.lexists(root / filename) and identity(root / filename) == existing[0],
            "replaced shared result",
        )
    else:
        require(not os.path.lexists(root / filename), "unowned result conflict")


def prepare(db, root, filename, data):
    """Reserve the final name and a private nonce before any filesystem effect."""
    claim(db, root, filename)
    if os.path.lexists(root / filename):
        with result_file(root, filename, create=False) as stream:
            require(stream.read(len(data) + 1) == data, "receipt conflict")
        return
    nonce = "creating-" + secrets.token_hex(16)
    db.execute("INSERT INTO pending_write VALUES(?,?,?,NULL)", (filename, nonce, data))


def prepare_result(db, root, task, number, candidate, payload):
    from .custody import artifact

    require(isinstance(payload, str) and payload, "native result required")
    data = payload.encode("utf-8")
    require(digest(data) == candidate, "result digest mismatch")
    filename = artifact(task, number, candidate)
    prepare(db, root, filename, data)
    return filename


def publication(path, target, token, data):
    if not os.path.lexists(target):
        require(identity(path) == token, "staging file replaced")
        with result_file(path.parent, path.name, create=False) as stream:
            partial = stream.read(len(data) + 1)
        require(data.startswith(partial), "staging bytes changed")
        if partial != data:
            with path.open("ab") as out:
                require(
                    os.path.samestat(os.fstat(out.fileno()), path.lstat()) and identity(path) == token,
                    "staging file changed",
                )
                out.write(data[len(partial) :])
                out.flush()
                os.fsync(out.fileno())
        # Publish without replacing an existing destination on either platform.
        if os.name == "nt":
            path.rename(target)
        else:
            os.link(path, target, follow_symlinks=False)
    if os.path.lexists(path):
        info = path.lstat()
        require(
            info.st_nlink == 2
            and os.path.samestat(info, target.lstat())
            and [info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None), False] == decode(token),
            "result publication conflict",
        )
        path.unlink()
    require(identity(target) == token, "published result replaced")
    with result_file(target.parent, target.name, create=False) as stream:
        require(stream.read(len(data) + 1) == data, "published bytes changed")


def finish_writes(db, root):
    # The request receipt and ownership reservation are already durable. Each
    # restart takes the SQLite writer lock and re-reads the outstanding work.
    while row := db.execute("SELECT * FROM pending_write LIMIT 1").fetchone():
        filename, nonce, data, token = row
        require(
            Path(filename).name == filename and re.fullmatch(r"creating-[0-9a-f]{32}", nonce),
            "invalid publication path",
        )
        target = root / filename
        path = root / nonce if data is not None else target
        if token is None:
            # Before the identity commit even an empty entry could belong to
            # somebody else. Report the exact obstruction and never adopt it.
            require(not os.path.lexists(path), "unconfirmed creation at " + path.name)
            if data is None:
                path.mkdir(mode=0o700)
                token = identity(path)
                require(decode(token)[-1] and not any(path.iterdir()), "scratch reservation changed")
            else:
                with result_file(root, nonce, create=True) as stream:
                    token = identity(path)
                    require(
                        os.path.samestat(os.fstat(stream.fileno()), path.lstat()), "staging file replaced"
                    )
            db.execute("UPDATE pending_write SET token=? WHERE filename=?", (token, filename))
            db.commit()
            db.execute("BEGIN IMMEDIATE")
            continue
        if data is None:
            require(identity(target) == token, "scratch replaced during creation")
        else:
            publication(path, target, token, data)
        db.execute("UPDATE owned SET identity=? WHERE filename=? AND identity IS NULL", (token, filename))
        db.execute("DELETE FROM pending_write WHERE filename=?", (filename,))


def own(db, root, task, lifetime, filename):
    require(Path(filename).name == filename and filename not in {".", ".."}, "invalid owned filename")
    token = (
        None
        if db.execute("SELECT 1 FROM pending_write WHERE filename=?", (filename,)).fetchone()
        else identity(root / filename)
    )
    require(
        not db.execute("SELECT 1 FROM pending_removal WHERE filename=?", (filename,)).fetchone(),
        "cleanup pending for this result",
    )
    previous = db.execute("SELECT identity FROM owned WHERE filename=?", (filename,)).fetchone()
    require(not previous or previous[0] == token, "replaced shared result")
    db.execute("INSERT OR IGNORE INTO owned VALUES(?,?,?,?)", (task, lifetime, filename, token))


def scratch(db, root, task, args):
    fields(args, {"lifetime"})
    lifetime = args["lifetime"]
    require(lifetime in ("failure", "review", "delivery"), "unknown lifetime")
    filename = "scratch-" + secrets.token_hex(16)
    prepare(db, root, filename, None)
    own(db, root, task, lifetime, filename)
    return {"path": str(root / filename)}


def release(db, task, lifetime, *, only=None):
    match = "task=? AND lifetime=? AND (? IS NULL OR filename=?)"
    args = (task, lifetime, only, only)
    records = db.execute("SELECT filename,identity FROM owned WHERE " + match, args).fetchall()
    db.execute("DELETE FROM owned WHERE " + match, args)
    for filename, token in records:
        if not db.execute("SELECT 1 FROM owned WHERE filename=?", (filename,)).fetchone():
            db.execute("INSERT INTO pending_removal VALUES(?,?,NULL)", (filename, token))


def pending(db):
    return [dict(r) for r in db.execute("SELECT filename,problem FROM pending_removal ORDER BY filename")] + [
        dict(r) for r in db.execute("SELECT repo,name,problem FROM pending_ref ORDER BY repo,name")
    ]


def remove(root, filename, token):
    require(
        Path(filename).name == filename
        and re.fullmatch(
            r"(scratch-[a-f0-9]{32}|result-(?:[a-f0-9]{32}-[0-9]+-)?[a-f0-9]{64}\.txt(?:\.gz)?|progress\.html)",
            filename,
        ),
        "unknown cleanup target",
    )
    path = root / filename
    try:
        actual = identity(path)
    except FileNotFoundError:
        return
    require(token == actual, "cleanup target replaced")
    if decode(actual)[-1]:
        require(filename.startswith("scratch-"), "unexpected directory")
        remove_tree(path, token)
    else:
        path.unlink()
    require(not os.path.lexists(path), "cleanup incomplete")


def remove_tree(path, token):
    require(identity(path) == token and decode(token)[-1], "cleanup target replaced")
    for folder, dirs, files in path.walk(on_error=raise_error):
        for name in dirs + files:
            identity(folder / name)
    require(identity(path) == token, "cleanup target changed")
    shutil.rmtree(path, onexc=remove_readonly)


def remove_readonly(operation, raw, error):
    # Git protects loose objects with the Windows read-only attribute.
    path = Path(raw)
    if os.name != "nt" or operation is not os.unlink or not isinstance(error, PermissionError):
        raise error
    token = identity(path)
    if decode(token)[-1] or not path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
        raise error
    path.chmod(stat.S_IWRITE)
    require(identity(path) == token, "cleanup target changed")
    operation(path)


def raise_error(error):
    raise error


def expire_view(db, root, run):
    filename = "progress.html"
    if not os.path.lexists(root / filename):
        return
    marker = ("<!-- Private progress " + digest(encode([run, str(root)]).encode()) + " -->\n").encode()
    with result_file(root, filename, create=False) as stream:
        if stream.read(len(marker)) == marker:
            db.execute(
                "INSERT OR IGNORE INTO pending_removal VALUES(?,?,NULL)",
                (filename, identity(root / filename)),
            )


def release_refs(db, root, task, number, closing=False):
    from . import git_port

    record = db.execute(
        "SELECT proof,candidate FROM snapshot WHERE task=? AND number=?", (task, number)
    ).fetchone()
    if not record:
        return
    proof = decode(record[0])
    spec = proof["spec"]
    repo = spec["repo"]
    refs = [git_port.receipt(record[1])]
    if closing:
        refs.append(git_port.artifact(spec["change"]))
    for ref in refs:
        db.execute(
            "INSERT INTO pending_ref VALUES(?,?,?,?,NULL)",
            (repo, identity(root / (repo + ".git")), ref, proof["preview"]),
        )


def drain(db, root, guards):
    # Commit the release before unlinking. Exclude a new claimant during disposal.
    db.commit()
    guards.close()
    if any(r[1] == "independent_review" for r in db.execute("PRAGMA database_list")):
        db.execute("DETACH DATABASE independent_review")
    db.execute("BEGIN IMMEDIATE")
    finish_writes(db, root)
    from . import git_port

    for repo, token, ref, expected in db.execute(
        "SELECT repo,identity,name,expected FROM pending_ref"
    ).fetchall():
        try:
            require(identity(root / (repo + ".git")) == token, "delivery repository replaced")
            store = git_port.Repository({"coord": str(root)}, repo)
            if ref in store.refs:
                require(store.refs[ref] == expected, "delivery ref replaced")
                store.git("update-ref", "--no-deref", "-d", ref, expected)
            require(
                ref not in git_port.Repository({"coord": str(root)}, repo).refs, "delivery ref still present"
            )
        except (OSError, ValueError) as error:
            db.execute(
                "UPDATE pending_ref SET problem=? WHERE repo=? AND name=?", (str(error)[:256], repo, ref)
            )
        else:
            db.execute("DELETE FROM pending_ref WHERE repo=? AND name=?", (repo, ref))
    for filename, token in db.execute("SELECT filename,identity FROM pending_removal").fetchall():
        try:
            remove(root, filename, token)
        except (OSError, ValueError) as error:
            db.execute("UPDATE pending_removal SET problem=? WHERE filename=?", (str(error)[:256], filename))
        else:
            db.execute("DELETE FROM pending_removal WHERE filename=?", (filename,))
    return pending(db)


class PinRequired(Exception):
    def __init__(self, pins):
        self.pins = pins


def queue_pins(db, pins):
    for ref, oid in pins["refs"].items():
        db.execute("INSERT INTO pending_ref VALUES(?,?,?,?,NULL)", (pins["repo"], pins["identity"], ref, oid))


def protect_pass(db, cfg, task, number, pins):
    from . import git_port

    row = db.execute(
        "SELECT proof,candidate FROM snapshot WHERE task=? AND number=?", (task, number)
    ).fetchone()
    if not row:
        require(pins is None, "delivery changed during retention")
        return
    proof = decode(row["proof"])
    name = proof["spec"]["repo"]
    repo = git_port.Repository(cfg, name)
    token = identity(repo.path)
    if pins is None:
        prefix = git_port.PREFIX + "passing/" + secrets.token_hex(16) + "/"
        refs = {prefix + k: proof[k] for k in ("preview", "head")}
        require(not refs.keys() & repo.refs.keys(), "occupied passing refs")
        raise PinRequired(dict(repo=name, identity=token, candidate=row["candidate"], refs=refs))
    require(
        pins["repo"] == name and pins["identity"] == token and pins["candidate"] == row["candidate"],
        "delivery changed during retention",
    )
    for ref, oid in pins["refs"].items():
        require(
            db.execute(
                "DELETE FROM pending_ref WHERE repo=? AND identity=? AND name=? AND expected=? AND problem IS NULL",
                (name, token, ref, oid),
            ).rowcount
            == 1,
            "retention interrupted, retry",
        )
    repo.pin(proof, pins["refs"])


def confirm_pass(cfg, saved):
    from . import git_port

    pins = saved.get("pins")
    if pins:
        repo = git_port.Repository(cfg, pins["repo"])
        require(
            identity(repo.path) == pins["identity"] and pins["refs"].items() <= repo.refs.items(),
            "retained Git delivery changed",
        )


def retained(db, task, *, fallback=False):
    row = db.execute(
        "SELECT number,source FROM decision WHERE task=? AND action=?",
        (task, "fallback" if fallback else "improve"),
    ).fetchone()
    return dict(decode(row["source"]), number=row["number"]) if row else None


def move_fallback(db, task, *, restore=False):
    """Separate the validated fallback from the delivery being corrected."""
    source, target = ("fallback", "improve") if restore else ("improve", "fallback")
    before, after = ("fallback", "passing") if restore else ("passing", "fallback")
    require(not retained(db, task, fallback=not restore), "delivery slot already occupied")
    moved = db.execute("UPDATE decision SET action=? WHERE task=? AND action=?", (target, task, source))
    require(moved.rowcount == 1, "missing protected delivery")
    for suffix in ("", "-proof"):
        db.execute(
            "UPDATE owned SET lifetime=? WHERE task=? AND lifetime=?", (after + suffix, task, before + suffix)
        )


def end_correction(db, task, saved):
    """Keep the validated base as an ordinary pass, without reissuing its grant."""
    record = {k: v for k, v in saved.items() if k != "number"}
    record["correction"] = None
    changed = db.execute(
        "UPDATE decision SET source=? WHERE task=? AND number=? AND action='improve'",
        (encode(record), task, saved["number"]),
    )
    require(changed.rowcount == 1, "missing protected delivery")
    discard_pass(db, task, fallback=True)


def discard_pass(db, task, *, fallback):
    saved = retained(db, task, fallback=fallback)
    if not saved:
        return
    action, lifetime = ("fallback", "fallback") if fallback else ("improve", "passing")
    if saved.get("pins"):
        queue_pins(db, saved["pins"])
    db.execute("DELETE FROM decision WHERE task=? AND action=?", (task, action))
    db.execute("UPDATE OR IGNORE owned SET lifetime='old' WHERE task=? AND lifetime=?", (task, lifetime))
    release(db, task, lifetime)
    release(db, task, lifetime + "-proof")


def forget_pass(db, task, *, restore_fallback=False):
    discard_pass(db, task, fallback=False)
    if restore_fallback and retained(db, task, fallback=True):
        move_fallback(db, task, restore=True)
    else:
        discard_pass(db, task, fallback=True)


def prune_attempts(db, task, before, keep=0):
    for entry in db.execute(
        "SELECT number FROM inputs WHERE task=? AND number<? AND number!=?", (task, before, keep)
    ).fetchall():
        release(db, task, "input/" + str(entry[0]))
    key = (task, before, keep)
    require(
        not db.execute(
            "SELECT 1 FROM reservation WHERE task=? AND number<? AND number!=? AND consumed IS NULL", key
        ).fetchone(),
        "unsettled charges",
    )
    db.execute(
        """INSERT INTO spent SELECT pool,sum(consumed) FROM reservation
                WHERE task=? AND number<? AND number!=? GROUP BY pool
                ON CONFLICT(pool) DO UPDATE SET amount=amount+excluded.amount""",
        key,
    )
    db.execute(
        "DELETE FROM landing WHERE candidate IN (SELECT candidate FROM snapshot WHERE task=? AND number<? AND number!=?)",
        key,
    )
    for table in (
        "reservation",
        "terminal",
        "inputs",
        "measurement",
        "evidence",
        "assessment",
        "decision",
        "snapshot",
        "challenge",
        "drift",
    ):
        db.execute(f"DELETE FROM {table} WHERE task=? AND number<? AND number!=?", key)
    db.execute("DELETE FROM attempt WHERE task=? AND number<? AND number!=?", key)
    db.execute("DELETE FROM effect WHERE task=? AND number<? AND number!=?", key)
    db.execute("DELETE FROM refusal WHERE task=? AND number<? AND number!=?", key)


def summarize(db, task, count, failed, changed, demonstrated):
    summary = encode(
        {
            k: " ".join(v.split())[:144]
            for k, v in (("failed", failed), ("changed", changed), ("demonstrated", demonstrated))
        }
    )
    db.execute(
        """INSERT INTO failure_summary VALUES(?,?,?)
        ON CONFLICT(task) DO UPDATE SET failed_attempts=failed_attempts+excluded.failed_attempts,
        summary=excluded.summary""",
        (task, count, summary),
    )


def verified(db, task, number, *, discard_through=None):
    saved = retained(db, task)
    keep = saved["number"] if saved else number
    before = number if discard_through is None else discard_through + 1
    fallback = retained(db, task, fallback=True)
    if fallback:
        # Rollup can finish before the corrected delivery has passed validation.
        before = min(before, fallback["number"])
    selection = (task, before, keep)
    count = db.execute(
        "SELECT count(*) FROM attempt WHERE task=? AND number<? AND number!=?", selection
    ).fetchone()[0]
    if count:
        earlier = db.execute(
            "SELECT evidence FROM assessment WHERE task=? AND number<? AND number!=? AND NOT passed ORDER BY number DESC LIMIT 1",
            selection,
        ).fetchone()
        issues = decode(earlier[0])["objections"] if earlier else []
        changed, criteria = db.execute(
            "SELECT result_ref,criteria FROM attempt JOIN outcome ON task=id WHERE task=? AND number=?",
            (task, number),
        ).fetchone()
        count -= db.execute(
            "SELECT count(*) FROM attempt a WHERE task=? AND number<? AND number!=? AND "
            "(SELECT count(*) FROM assessment r WHERE r.task=a.task AND r.number=a.number AND passed)=2",
            selection,
        ).fetchone()[0]
        if changed and count:
            summarize(
                db,
                task,
                count,
                issues[0] if issues else "Prior delivery incomplete",
                changed,
                ", ".join(decode(criteria).values()),
            )
    root = Path(decode(db.execute("SELECT config FROM run").fetchone()[0])["coord"])
    for earlier in db.execute(
        "SELECT number FROM snapshot WHERE task=? AND number<? AND number!=?", selection
    ).fetchall():
        release_refs(db, root, task, earlier[0])
    prune_attempts(db, task, before, keep)
    release(db, task, "failure")
    release(db, task, "old")


def require_review(db, root, task, candidate, review, floor, scoring, *, consume=True):
    """Validate an explicitly commissioned independent review inside a private review allocation."""
    from . import independent
    from .custody import protected_root

    fields(review, {"path", "binding", "decision"})
    location = Path(review["path"])
    owner = location.parent.parent
    require(
        owner.parent == root and location.parent.name == ".orchestration",
        "private review allocation required",
    )
    grant = db.execute(
        "SELECT identity FROM owned WHERE task=? AND lifetime='review' AND filename=?",
        (task["id"], owner.name),
    ).fetchone()
    require(grant and identity(owner) == grant[0], "unowned review")
    with protected_root(str(location)) as live:
        path = live / "review.sqlite3"
        identity(path)
        # Use the same SQLite commit for consuming the review and accepting the delivery.
        db.execute("ATTACH DATABASE ? AS independent_review", (path.as_uri() + "?mode=rw",))
        require(
            not db.execute("SELECT 1 FROM independent_review.sqlite_master WHERE name='consumed'").fetchone(),
            "review already consumed",
        )
        if consume:
            db.execute("CREATE TABLE independent_review.consumed (sealed INTEGER)")
        stages = dict(db.execute("SELECT name,sha FROM independent_review.stage"))
        current = independent.latest(stages)
        require(
            stages.get("contract") == review["binding"]
            and current in stages
            and stages[current] == review["decision"],
            "current independent decision required",
        )
        from .custody import read_result

        records = {k: decode(read_result(live, k, 1, sha)) for k, sha in stages.items()}
        cfg = records["contract"]["settings"]
        require(
            "contract" in stages and cfg["origin"] not in {cfg["assessor"], cfg["adjudicator"]},
            "independent reviewers required",
        )
        packet = records["contract"]["packet"]
        require(packet.get("scoring") == scoring, "independent scoring scale mismatch")
        inventory = packet["inventory"]
        snapshot = db.execute(
            "SELECT proof FROM snapshot WHERE task=? AND number=? AND candidate=?",
            (task["id"], task["current"], candidate),
        ).fetchone()
        if snapshot:
            from .git_port import Repository

            proof = decode(snapshot[0])
            repo = Repository({"coord": str(root)}, proof["spec"]["repo"])
            matches = digest(snapshot[0].encode()) == candidate and repo.reviewed(proof, inventory)
        else:
            matches = independent.identity(inventory) == candidate
        require(
            packet["scope"] == "full" and matches and independent.snapshot(live, cfg) == inventory,
            "review of this delivery required",
        )
        expected = decode(task["criteria"])
        require(
            expected.keys() == packet["criteria"].keys()
            and all(v in packet["criteria"][k]["cases"].values() for k, v in expected.items()),
            "acceptance criteria mismatch",
        )
        report = records[current]["report"]
        require(
            report["verdict"] == "Ready"
            and report["overall_score"] >= floor
            and packet["threshold"] >= floor,
            "independent review held",
        )
        return {
            "overall": report["overall_score"],
            "dimensions": {d["name"]: d["score"] for d in report["dimensions"]},
        }


def approve(db, task, number, candidate, rows):
    judges = {r["role"]: r["actor"] for r in rows if r["passed"]}
    require(
        set(judges) == {"reviewer", "verifier"} and len(set(judges.values())) == 2,
        "missing independent assessment",
    )
    db.execute(
        "INSERT OR REPLACE INTO clearance VALUES(?,?,?,?,?)",
        (task, number, candidate, judges["reviewer"], judges["verifier"]),
    )
    db.execute("DELETE FROM assessment WHERE task=?", (task,))
    db.execute("DELETE FROM evidence WHERE task=?", (task,))
    release(db, task, "review")


def close(db, task, number):
    prune_attempts(db, task, number + 1)
    for lifetime in ("failure", "old", "review", "delivery", "result"):
        release(db, task, lifetime)
    for table in (
        "clearance",
        "spent_permit",
        "failure_summary",
        "binding_history",
        "proposal",
        "checkpoint",
        "selection",
        "transfer",
        "label",
        "delivery",
        "notice_resolution",
        "notice",
        "hold_event",
        "correction",
        "criteria_history",
        "budget",
        "subscription",
        "refusal",
        "effect",
    ):
        db.execute(f"DELETE FROM {table} WHERE task=?", (task,))
    db.execute("UPDATE sequence SET closed=closed+1")
    # Keep a prerequisite only while a live consumer can still invalidate it.
    while True:
        unused = db.execute("""SELECT id FROM outcome WHERE state='retired'
              AND id NOT IN (SELECT upstream FROM edge UNION SELECT upstream FROM subscription)
              LIMIT 1""").fetchone()
        if not unused:
            break
        for table in ("edge", "extension", "reliance", "verification"):
            db.execute(f"DELETE FROM {table} WHERE task=?", (unused[0],))
        db.execute("DELETE FROM outcome WHERE id=?", (unused[0],))
