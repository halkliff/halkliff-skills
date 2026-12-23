"""Authority and receipts for a local, protected integration workflow."""

from . import continuity, git_port, resources, retirement
from .custody import read_result
from .settings import Refused, decode, digest, encode, fields, name, require, text
from pathlib import Path

PUBLICATIONS = {"integrate", "retire"}

SCHEMA = """
CREATE TABLE proposal (
    task TEXT PRIMARY KEY REFERENCES outcome, repo TEXT, change_id TEXT, target TEXT, spec TEXT,
    policy TEXT, authority TEXT, UNIQUE(repo,change_id)
);
CREATE TABLE binding_history (
    task TEXT REFERENCES proposal, spec TEXT, policy TEXT, authority TEXT,
    PRIMARY KEY(task,authority)
);
CREATE TABLE snapshot (
    task TEXT, number INTEGER, proof TEXT, candidate TEXT UNIQUE, origin TEXT,
    PRIMARY KEY(task,number), FOREIGN KEY(task,number) REFERENCES attempt
);
CREATE TABLE landing (
    candidate TEXT PRIMARY KEY REFERENCES snapshot(candidate), permit TEXT UNIQUE,
    authority TEXT, withdrawn TEXT, observed TEXT, verifier TEXT, results TEXT
);
CREATE TABLE spent_permit (fingerprint TEXT PRIMARY KEY, task TEXT REFERENCES outcome);
CREATE TABLE drift (
    task TEXT REFERENCES proposal, number INTEGER, observed TEXT, reason TEXT,
    PRIMARY KEY(task,number,observed)
);
"""
ACTIONS = {"inspect-delivery", "bind-change", "preview-change", "authorize-land", "land", "check-landed"}
ADMIN = {"withdraw-land", "observe-landing", "sync-target", "refresh-preview"}


class Drift(Refused):
    """A stale observation must survive rollback of the rejected operation."""

    def __init__(self, reason, repository):
        super().__init__(reason)
        self.repository = repository


def lookup(db, table, key, number=None):
    if table == "proposal":
        return db.execute("SELECT * FROM proposal WHERE task=?", (key,)).fetchone()
    return db.execute(
        """SELECT s.*,l.permit,l.authority,l.withdrawn,l.observed,l.verifier,l.results
             FROM snapshot s LEFT JOIN landing l ON s.candidate=l.candidate
             WHERE s.task=? AND s.number=?""",
        (key, number),
    ).fetchone()


def inventory(db):
    return {
        "proposals": [dict(r) for r in db.execute("SELECT * FROM proposal ORDER BY task")],
        "bindings": [dict(r) for r in db.execute("SELECT * FROM binding_history ORDER BY rowid")],
        "previews": [
            dict(r)
            for r in db.execute(
                "SELECT s.* FROM snapshot s JOIN outcome o ON o.id=s.task AND o.current=s.number ORDER BY s.task"
            )
        ],
        "landings": [dict(r) for r in db.execute("SELECT * FROM landing ORDER BY candidate")],
        "target_changes": [dict(r) for r in db.execute("SELECT * FROM drift ORDER BY rowid")],
    }


def supersede_previews(db, task, number):
    """Drop replaced, unexamined work when a valid successor enters the queue."""
    # Reassignment already requires released readers. Decisions and actual
    # landing receipts have their own retention boundary at verification.
    previous = db.execute(
        """SELECT s.number,a.artifact FROM snapshot s JOIN attempt a USING(task,number)
        WHERE s.task=? AND s.number<? AND NOT a.live
          AND NOT EXISTS (SELECT 1 FROM landing l WHERE l.candidate=s.candidate)
          AND NOT EXISTS (SELECT 1 FROM decision d WHERE d.task=s.task AND d.number=s.number
                          AND d.action IN ('improve','fallback'))
          AND NOT EXISTS (SELECT 1 FROM assessment r WHERE r.task=s.task AND r.number=s.number)""",
        (task, number),
    ).fetchall()
    for old, filename in previous:
        if filename:
            retirement.release(db, task, "old", only=filename)
            db.execute(
                "UPDATE attempt SET candidate=NULL,artifact=NULL,result_ref=NULL WHERE task=? AND number=?",
                (task, old),
            )
        db.execute("DELETE FROM snapshot WHERE task=? AND number=?", (task, old))
    db.execute("DELETE FROM drift WHERE task=? AND number<?", (task, number))


def plan(db, cfg, task, actor, action, args):
    require(actor == cfg["controller"], "controller required")
    if action == "inspect-delivery" and args == {"mode": "local"}:
        return {"mode": "local", "actions": []}
    fields(args, {"spec"} if action == "inspect-delivery" else {"spec", "expected", "authority"})
    spec = args["spec"]
    fields(spec, {"repo", "change", "target", "stream", "consumer", "maintainer", "method"}, {"dependencies"})
    if "dependencies" in spec:
        require(isinstance(spec["dependencies"], list), "dependency manifest required")
        for path in [spec["consumer"], *spec["dependencies"]]:
            require(
                not text(path).startswith("/")
                and "\\" not in path
                and not ({"", ".", ".."} & set(path.split("/"))),
                "invalid dependency path",
            )
    name(spec["stream"])
    text(spec["consumer"])
    continuity.require_role(db, name(spec["maintainer"]), "worker")
    require(spec["method"] in ("merge", "squash"), "unsupported delivery mode")
    repo = git_port.Repository(cfg, spec["repo"])
    pair = repo.identity(spec)
    key = task["id"]
    require(
        not db.execute(
            "SELECT 1 FROM pending_ref WHERE repo=? AND name=?",
            (spec["repo"], git_port.artifact(spec["change"])),
        ).fetchone(),
        "preview cleanup pending",
    )
    previous = lookup(db, "proposal", key)
    review = dict(
        task=key,
        current=decode(previous["spec"]) if previous else None,
        spec=spec,
        pair=pair,
        protections=repo.rules,
        permissions=["preview", "request-landing"],
        changes_to_protections=[],
    )
    expected = digest(encode(review).encode())
    if action == "inspect-delivery":
        return dict(review, expected=expected)
    require(args["expected"] == expected, "delivery impact changed")
    authority = text(args["authority"])
    require(task["state"] in {"ready", "rework", "stopped"}, "binding frozen")
    if previous:
        require_reconciled(db, cfg, task)
        require(
            (spec["repo"], spec["change"]) == (previous["repo"], previous["change_id"]),
            "different contribution",
        )
    else:
        require(task["current"] == 0, "late delivery mode")
    db.execute(
        """INSERT INTO proposal VALUES(?,?,?,?,?,?,?) ON CONFLICT(task)
             DO UPDATE SET target=excluded.target,spec=excluded.spec,policy=excluded.policy,
                           authority=excluded.authority""",
        (key, spec["repo"], spec["change"], spec["target"], encode(spec), repo.policy, authority),
    )
    db.execute("INSERT INTO binding_history VALUES(?,?,?,?)", (key, encode(spec), repo.policy, authority))
    return {"bound": key, "expected": expected}


def drift(db, task, number, reason, observed):
    db.execute("DELETE FROM drift WHERE task=?", (task,))
    db.execute("INSERT INTO drift VALUES(?,?,?,?)", (task, number, observed, reason))
    row = db.execute("SELECT blocked,current FROM outcome WHERE id=?", (task,)).fetchone()
    if not row["blocked"] and row["current"] == number:
        continuity.invalidate(db, [task], "delivery/" + reason)


def current(repo, spec, proof):
    try:
        pair = repo.identity(spec)
        valid = (
            all(pair[k] == proof[k] for k in pair)
            and repo.ref(git_port.artifact(spec["change"])) == proof["preview"]
        )
    except Refused as exc:
        raise Drift(str(exc), repo) from exc
    if not valid:
        raise Drift("stale delivery pair", repo)


def confirmed(repo, proof, candidate):
    return repo.refs.get(git_port.receipt(candidate)) == proof["preview"]


def require_tip(repo, spec, proof, candidate):
    if not confirmed(repo, proof, candidate):
        raise Drift("missing prior receipt", repo)
    if (
        repo.refs.get(git_port.head(spec["target"])) != proof["preview"]
        or git_port.retired(spec["target"]) in repo.refs
        or repo.policy != proof["rules"]
    ):
        raise Drift("landed target changed", repo)


def require_reconciled(db, cfg, task):
    item = lookup(db, "snapshot", task["id"], task["current"])
    if item and item["permit"] and not item["withdrawn"] and not item["observed"]:
        proof = decode(item["proof"])
        repo = git_port.Repository(cfg, proof["spec"]["repo"])
        require(not confirmed(repo, proof, item["candidate"]), "observe prior landing first")


def approvals(db, item):
    row = db.execute(
        "SELECT reviewer,verifier FROM clearance WHERE task=? AND number=? AND candidate=?",
        (item["task"], item["number"], item["candidate"]),
    ).fetchone()
    require(row and row[0] != row[1], "missing independent assessment")
    for role in ("reviewer", "verifier"):
        continuity.require_role(db, row[role], role)


def check(db, cfg, task, action, args):
    """Link the native candidate and the ordinary acceptance gates to the exact preview."""
    key = task["id"]
    proposal = lookup(db, "proposal", key)
    if not proposal:
        return
    spec = decode(proposal["spec"])
    if action == "assign":
        require_reconciled(db, cfg, task)
        require(args.get("worker") == spec["maintainer"], "wrong maintainer")
        return
    if action not in PUBLICATIONS and action not in {"submit", "assess", "accept", "keep-pass"}:
        return
    item = lookup(db, "snapshot", key, task["current"])
    require(item and item["candidate"] == args.get("candidate"), "verified preview required")
    proof = decode(item["proof"])
    repo = git_port.Repository(cfg, spec["repo"])
    if action in PUBLICATIONS:
        require(item["observed"] and item["results"], "landed verification required")
        approvals(db, item)
        continuity.require_role(db, item["verifier"], "verifier")
        require_tip(repo, spec, proof, item["candidate"])
    else:
        if action == "keep-pass":
            # A rival can occupy these two movable refs. That alone is not
            # a change to the original target or its acceptance conditions.
            pair = repo.identity(spec)
            if pair["base"] == proof["base"] and pair["rules"] == proof["rules"]:
                require(
                    pair["head"] == proof["head"]
                    and repo.refs.get(git_port.artifact(spec["change"])) == proof["preview"],
                    "restore the retained contribution and preview first",
                )
        current(repo, spec, proof)


def observation(repo, spec, candidate):
    refs = (
        git_port.head(spec["target"]),
        git_port.head(spec["change"]),
        git_port.artifact(spec["change"]),
        git_port.retired(spec["target"]),
        git_port.retired(spec["change"]),
        git_port.receipt(candidate),
        git_port.RULES,
    )
    return encode({ref: repo.refs.get(ref) for ref in refs})


def recover(db, repo, item, proof, source):
    """Record the exact authorized effect even if its tip has since moved."""
    if item["permit"] and not item["withdrawn"] and confirmed(repo, proof, item["candidate"]):
        if not item["observed"]:
            db.execute("UPDATE landing SET observed=? WHERE candidate=?", (source, item["candidate"]))
        return True
    return False


def check_observation(db, repo, item, proof, source):
    spec, candidate = proof["spec"], item["candidate"]
    if recover(db, repo, item, proof, source) or item["observed"]:
        require_tip(repo, spec, proof, candidate)
    elif git_port.receipt(candidate) in repo.refs:
        raise Drift("unexpected landing receipt", repo)
    else:
        current(repo, spec, proof)


def reconcile_others(db, repo, spec, item):
    # A contribution can itself be another proposal's target. Rules cover the entire repository.
    rows = db.execute(
        """SELECT p.task,p.spec,p.authority,o.current,o.state,o.blocked
           FROM proposal p JOIN outcome o ON o.id=p.task
           WHERE p.repo=? AND p.task!=? AND o.state NOT IN ('integrated','retired')""",
        (spec["repo"], item["task"]),
    ).fetchall()
    for row in rows:
        other = decode(row["spec"])
        sibling = lookup(db, "snapshot", row["task"], row["current"])
        proof = decode(sibling["proof"]) if sibling else None
        if not proof or proof["approval"] != row["authority"] or other != proof["spec"]:
            if git_port.retired(other["target"]) in repo.refs:
                drift(
                    db,
                    row["task"],
                    row["current"],
                    "superseded target",
                    repo.refs[git_port.retired(other["target"])],
                )
            continue
        if not row["blocked"] and row["state"] not in {"active", "submitted", "verified", "accepted"}:
            continue
        candidate = sibling["candidate"]
        try:
            check_observation(db, repo, sibling, proof, "Git receipt during repository reconciliation")
        except Drift as exc:
            drift(db, row["task"], row["current"], str(exc), observation(repo, other, candidate))


def observe(db, repo, spec, item, source):
    proof = decode(item["proof"])
    require(recover(db, repo, item, proof, source), "no landing receipt")
    reconcile_others(db, repo, spec, item)
    row = db.execute("SELECT state FROM outcome WHERE id=?", (item["task"],)).fetchone()
    if row["state"] in {"active", "submitted", "verified", "accepted"}:
        try:
            require_tip(repo, spec, proof, item["candidate"])
        except Drift as exc:
            drift(db, item["task"], item["number"], str(exc), observation(repo, spec, item["candidate"]))
    return {"landed": proof["preview"], "candidate": item["candidate"]}


def record_drift(db, task, number, error, fingerprint):
    """Persist facts learned by a refused command after its tentative writes roll back."""
    item = lookup(db, "snapshot", task, number)
    repo = error.repository
    if item:
        proof = decode(item["proof"])
        spec = proof["spec"]
        recover(db, repo, item, proof, "Git receipt during reconciliation")
        reconcile_others(db, repo, spec, item)
        fingerprint = observation(repo, spec, item["candidate"])
    drift(db, task, number, str(error), fingerprint)


def protect_publication(db, cfg, task, number, stack):
    item = lookup(db, "snapshot", task, number)
    if not item:
        return None
    proof = decode(item["proof"])
    spec = proof["spec"]
    repo = git_port.Repository(cfg, spec["repo"])
    candidate = item["candidate"]
    require_tip(repo, spec, proof, candidate)
    try:
        return stack.enter_context(repo.hold_landing(spec, proof, candidate))
    except Refused:
        # A contention or hook refusal with an unchanged pair can be retried.
        require_tip(git_port.Repository(cfg, spec["repo"]), spec, proof, candidate)
        raise


def refresh(db, cfg, task, repo, proposal, item, proof, spec, args):
    """Rebind a reviewed contribution only across a demonstrated independent target move."""
    fields(args, {"source", "candidate", "impact"})
    source = text(args["source"])
    key, number, old = task["id"], task["current"], item["candidate"]
    require(
        task["blocked"]
        and proof["spec"] == spec
        and proof["approval"] == proposal["authority"]
        and "dependencies" in spec,
        "explicit dependency scope required",
    )
    causes = db.execute("SELECT cause FROM correction WHERE task=? AND resolution IS NULL", (key,)).fetchall()
    require([r[0] for r in causes] == ["delivery/stale delivery pair"], "another correction pending")
    require(
        not item["observed"]
        and (not item["permit"] or item["withdrawn"])
        and not confirmed(repo, proof, old),
        "withdraw current authority first",
    )
    root = Path(cfg["coord"])
    resources.confirm_inputs(db, root, key, number)
    pair = repo.preview(spec)
    require(
        pair["head"] == proof["head"] and pair["rules"] == proof["rules"] and pair["base"] != proof["base"],
        "contribution or rules changed",
    )
    repo.git("merge-base", "--is-ancestor", proof["base"], pair["base"])

    def changed(a, b):
        return {
            s.casefold()
            for s in repo.git("diff", "--no-renames", "--name-only", "-z", a, b, "--").split("\0")
            if s
        }

    assessment = args["impact"]
    fields(assessment, {"base", "head", "criteria", "independent", "evidence"})
    require(
        assessment["independent"] is True
        and assessment["base"] == pair["base"]
        and assessment["head"] == pair["head"],
        "unresolved dependency impact",
    )
    fields(assessment["criteria"], decode(task["criteria"]))
    for result in assessment["criteria"].values():
        text(result)
    text(assessment["evidence"])
    watched = changed(proof["base"], proof["preview"]) | {
        s.casefold() for s in [spec["consumer"], *spec["dependencies"]]
    }
    for path in changed(proof["base"], pair["base"]):
        require(
            not any(path == w or path.startswith(w + "/") or w.startswith(path + "/") for w in watched),
            "dependency changed, examination required",
        )
    require(
        changed(pair["base"], pair["preview"]) == changed(proof["base"], proof["preview"]),
        "contribution changed",
    )
    payload = encode({**proof, **pair, "generation": task["generation"]})
    candidate = digest(payload.encode())
    filename = retirement.prepare_result(db, root, key, number, candidate, payload)
    retirement.own(db, root, key, "revised", filename)
    retirement.release(db, key, "result")
    db.execute("UPDATE owned SET lifetime='result' WHERE task=? AND lifetime='revised'", (key,))
    db.execute("DELETE FROM landing WHERE candidate=?", (old,))
    db.execute(
        "UPDATE snapshot SET candidate=?,proof=?,origin=? WHERE candidate=?",
        (candidate, payload, source, old),
    )
    db.execute(
        "UPDATE attempt SET candidate=?,artifact=?,result_ref=? WHERE task=? AND number=?",
        (candidate, filename, source, key, number),
    )
    db.execute("UPDATE clearance SET candidate=? WHERE task=?", (candidate, key))
    db.execute("DELETE FROM correction WHERE task=? AND resolution IS NULL", (key,))
    db.execute("DELETE FROM drift WHERE task=?", (key,))
    db.execute("UPDATE outcome SET blocked=0 WHERE id=?", (key,))
    return {"candidate": candidate, "refreshed": True}


def execute(db, cfg, task, action, actor, args):
    if action in {"inspect-delivery", "bind-change"}:
        return plan(db, cfg, task, actor, action, args)
    key, number = task["id"], task["current"]
    proposal = lookup(db, "proposal", key)
    require(proposal, "delivery not bound")
    spec = decode(proposal["spec"])
    controller = actor == cfg["controller"]
    if action in ADMIN or action == "authorize-land":
        require(controller, "controller required")
    elif action == "check-landed":
        continuity.require_role(db, actor, "verifier")
    else:
        continuity.require_role(db, actor, "worker")
        require(actor == spec["maintainer"], "wrong maintainer")
    item = lookup(db, "snapshot", key, number)
    repo = git_port.Repository(cfg, spec["repo"])
    if action == "preview-change":
        fields(args, {"grant", "source"})
        require(task["state"] == "active", "active worker required")
        attempt = db.execute(
            "SELECT grant_ref,worker FROM attempt WHERE task=? AND number=? AND live", (key, number)
        ).fetchone()
        require(attempt and tuple(attempt) == (text(args["grant"]), actor), "wrong grant or worker")
        require(repo.policy == proposal["policy"], "delivery rules changed")
        if item:
            current(repo, spec, decode(item["proof"]))
            return {"candidate": item["candidate"], "payload": item["proof"]}
        proof = repo.preview(spec)
        proof.update(
            spec=spec,
            task=key,
            attempt=number,
            approval=proposal["authority"],
            run=db.execute("SELECT id FROM run").fetchone()[0],
            generation=task["generation"],
        )
        payload = encode(proof)
        candidate = digest(payload.encode())
        db.execute(
            "INSERT INTO snapshot VALUES(?,?,?,?,?)", (key, number, payload, candidate, text(args["source"]))
        )
        supersede_previews(db, key, number)
        return {"candidate": candidate, "payload": payload}
    require(item, "no delivery preview")
    candidate = item["candidate"]
    proof = decode(item["proof"])
    if action == "sync-target":
        fields(args, {"source"})
        source = text(args["source"])
        require(
            task["blocked"] or task["state"] in ("active", "submitted", "verified", "accepted", "integrated"),
            "refresh or replace obsolete attempt",
        )
        require(proof["approval"] == proposal["authority"] and proof["spec"] == spec, "obsolete binding")
        reconcile_others(db, repo, spec, item)
        try:
            check_observation(db, repo, item, proof, source)
        except Drift as exc:
            observed = observation(repo, spec, candidate)
            drift(db, key, number, str(exc), observed)
            return {"stale": True, "observed": decode(observed)}
        blocked = db.execute("SELECT blocked FROM outcome WHERE id=?", (key,)).fetchone()[0]
        return {"stale": bool(blocked)}
    require(args.get("candidate") == candidate, "wrong landing candidate")
    if action == "observe-landing":
        fields(args, {"candidate", "source"})
        require(item["permit"], "missing order")
        return observe(db, repo, proof["spec"], item, text(args["source"]))
    if action == "withdraw-land":
        fields(args, {"candidate", "permit", "source"})
        require(item["permit"] == text(args["permit"]) and not item["withdrawn"], "no active permit")
        require(not item["observed"] and not confirmed(repo, proof, candidate), "landing already executed")
        db.execute("UPDATE landing SET withdrawn=? WHERE candidate=?", (text(args["source"]), candidate))
        if not task["blocked"] and task["state"] == "accepted":
            continuity.invalidate(db, [key], "landing permit withdrawn")
        return {"withdrawn": candidate}
    require(task["state"] == "accepted", "independent checks and acceptance required")
    approvals(db, item)
    continuity.require_role(db, spec["maintainer"], "worker")
    read_result(Path(cfg["coord"]), key, number, candidate)
    if action == "refresh-preview":
        return refresh(db, cfg, task, repo, proposal, item, proof, spec, args)
    if action == "check-landed":
        fields(args, {"candidate", "commit", "tree", "consumer", "boundary", "cases", "source"})
        require(not item["results"], "landed evidence already recorded")
        require(
            args["boundary"] == "local-git" and args["consumer"] == spec["consumer"], "unsupported assurance"
        )
        require(args["tree"] == proof["tree"], "wrong landed tree")
        require(item["observed"] and args["commit"] == proof["preview"], "wrong landed identity")
        require_tip(repo, spec, proof, candidate)
        criteria = decode(task["criteria"])
        fields(args["cases"], criteria)
        for criterion, expected in criteria.items():
            case = args["cases"][criterion]
            fields(case, {"actual", "reference"})
            text(case["reference"])
            require(case["actual"] == expected, "landed assertion failed")
        db.execute(
            "UPDATE landing SET verifier=?,results=? WHERE candidate=?",
            (actor, encode(dict(args, source=text(args["source"]))), candidate),
        )
        return {"verified": candidate, "boundary": "local-git", "commit": args["commit"]}
    if action == "authorize-land":
        fields(args, {"candidate", "permit", "source"})
        require(not item["permit"], "existing landing order")
        require(not confirmed(repo, proof, candidate), "unexpected landing receipt")
        # A superseded preview can expire while its authority still needs replay protection.
        db.execute("INSERT INTO spent_permit VALUES(?,?)", (digest(text(args["permit"]).encode()), key))
        current(repo, spec, proof)
        db.execute(
            "INSERT INTO landing(candidate,permit,authority) VALUES(?,?,?)",
            (candidate, text(args["permit"]), text(args["source"])),
        )
        return {"authorized": candidate}
    fields(args, {"candidate", "permit"})
    require(item["permit"] == text(args["permit"]) and not item["withdrawn"], "inactive landing permit")
    if confirmed(repo, proof, candidate):
        require_tip(repo, spec, proof, candidate)
        return observe(db, repo, spec, item, "previous Git receipt")
    require(not item["observed"], "missing prior receipt")
    current(repo, spec, proof)
    try:
        repo.land(spec, proof, candidate)
    except Refused:
        latest = git_port.Repository(cfg, spec["repo"])
        if confirmed(latest, proof, candidate):
            return observe(db, latest, spec, item, "Git effect after interruption")
        current(latest, spec, proof)
        raise
    return observe(db, git_port.Repository(cfg, spec["repo"]), spec, item, "atomic Git receipt")
