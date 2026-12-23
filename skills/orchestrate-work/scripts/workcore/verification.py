"""One active examination and one replaceable ready revision per behavior."""

from pathlib import Path

from . import assurance, resources, retirement
from .settings import decode, encode, fields, integer, name, require, text

ACTIONS = {
    "plan-check",
    "compare-check",
    "ready",
    "start-check",
    "finish-check",
    "abandon-check",
    "grant-check",
    "charge-check",
    "investigate",
    "resolve-finding",
    "suspend",
    "release-group",
    "repair",
    "strategy-proof",
}
SCHEMA = """
CREATE TABLE verification (
    task TEXT REFERENCES outcome, criterion TEXT, verifier TEXT, prerequisites TEXT,
    repair INTEGER, payer TEXT, allowance INTEGER, used INTEGER DEFAULT 0, extra INTEGER DEFAULT 0,
    serial INTEGER DEFAULT 0, candidate TEXT, artifact TEXT, source TEXT,
    running TEXT, proof TEXT, failure TEXT, strategy TEXT, PRIMARY KEY(task,criterion)
);
CREATE TABLE verification_usage (ordinary INTEGER, exceptional INTEGER);
INSERT INTO verification_usage VALUES (0,0);
CREATE TABLE finding (
    task TEXT REFERENCES outcome, criterion TEXT, reviewer TEXT, concern TEXT, evidence TEXT,
    systemic INTEGER, PRIMARY KEY(task,criterion,reviewer)
);
CREATE TABLE suspension (owner TEXT PRIMARY KEY, task TEXT, source TEXT);
"""


def status(db):
    return {
        "verification": [dict(r) for r in db.execute("SELECT * FROM verification ORDER BY task,criterion")],
        "verification_usage": dict(db.execute("SELECT * FROM verification_usage").fetchone()),
        "findings": [dict(r) for r in db.execute("SELECT * FROM finding")],
        "suspensions": [dict(r) for r in db.execute("SELECT * FROM suspension")],
    }


def limits(db, cfg):
    values = cfg["limits"]
    reserve = values.get("verification_reserve", 0)
    ceiling = values.get("verification_ceiling", 2**63 - 1)
    ordinary, exceptional = db.execute("SELECT * FROM verification_usage").fetchone()
    allocated = db.execute("SELECT coalesce(sum(extra),0) FROM verification").fetchone()[0]
    allocated += db.execute("SELECT coalesce(sum(reserved_check),0) FROM outcome").fetchone()[0]
    require(
        ordinary + reserve <= ceiling and exceptional + allocated <= reserve,
        "verification allocation exceeds limits",
    )
    return ceiling - reserve - ordinary, reserve - exceptional - allocated


def has_capacity(db, cfg, task):
    """Can every obligation be examined once more within approved limits?"""
    ordinary, reserve = limits(db, cfg)
    planned = checks(db, task["id"])
    if not planned:
        return bool((ordinary and task["examined"] < task["verification_cap"]) or reserve)
    eligible = sum(r["used"] < r["allowance"] for r in planned.values())
    return min(ordinary, eligible) + reserve >= len(planned)


def suspended(db, owner):
    return db.execute("SELECT 1 FROM suspension WHERE owner=?", (owner,)).fetchone() is not None


def row(db, key):
    return db.execute("SELECT * FROM verification WHERE task=? AND criterion=?", key).fetchone()


def checks(db, task):
    return {r["criterion"]: r for r in db.execute("SELECT * FROM verification WHERE task=?", (task,))}


def invalidate_dependents(db, task, criterion):
    affected = {criterion}
    graph = checks(db, task)
    while True:
        more = {key for key, item in graph.items() if affected.intersection(decode(item["prerequisites"]))}
        if more <= affected:
            break
        affected.update(more)
    for key in affected - {criterion}:
        retirement.release(db, task, "ready/" + key)
        db.execute(
            """UPDATE verification SET proof=NULL,artifact=NULL,candidate=NULL,source=NULL
                     WHERE task=? AND criterion=?""",
            (task, key),
        )


def admitted(db, task, candidate):
    planned = checks(db, task)
    if not planned:
        return True
    criteria = decode(db.execute("SELECT criteria FROM outcome WHERE id=?", (task,)).fetchone()[0])
    return planned.keys() == criteria.keys() and all(
        r["proof"]
        and not r["running"]
        and not r["failure"]
        and r["candidate"] == candidate
        and decode(r["proof"])["actual"] == criteria[key]
        for key, r in planned.items()
    )


def confirm(db, root, task, candidate):
    require(admitted(db, task, candidate), "verification incomplete")
    for r in checks(db, task).values():
        resources.read_content(root, r["artifact"], candidate)


def require_examination(task, actor, args):
    require(task["examiner"] == actor, "start the examination first")
    token = args.get("examination")
    require(type(token) is int and token == task["examined"], "wrong examination")


def rollup(db, task, actor, args):
    planned = checks(db, task["id"])
    if planned:
        require("examination" not in args, "planned observations already examined")
        for criterion, r in planned.items():
            proof = decode(r["proof"])
            require(
                args["cases"][criterion] == {k: proof[k] for k in ("actual", "reference")},
                "rollup must use the examined observations",
            )
        return
    require_examination(task, actor, args)
    db.execute("UPDATE outcome SET examiner=NULL WHERE id=?", (task["id"],))


def begin(db, cfg, task, actor, attempt, args):
    fields(args, {"candidate"}, {"probe"})
    require(task["state"] == "submitted", "not awaiting assessment")
    require(args["candidate"] == attempt["candidate"], "wrong assessment candidate")
    require(not task["examiner"], "examination already active")
    require(
        not db.execute(
            "SELECT 1 FROM assessment WHERE task=? AND number=? AND role='verifier'",
            (task["id"], task["current"]),
        ).fetchone(),
        "already assessed",
    )
    root = Path(cfg["coord"])
    resources.confirm_inputs(db, root, task["id"], task["current"])
    confirm(db, root, task["id"], attempt["candidate"])
    payload = resources.payload(db, root, task["id"], task["current"], attempt["candidate"])
    if checks(db, task["id"]):
        return {"reuse": True}
    fields(args, {"candidate", "probe"})
    assurance.prepare(db, task, actor, args)
    if task["examined"] < task["verification_cap"] and limits(db, cfg)[0] > 0:
        db.execute("UPDATE verification_usage SET ordinary=ordinary+1")
    else:
        require(task["reserved_check"], "verification exhausted")
        db.execute("UPDATE verification_usage SET exceptional=exceptional+1")
    db.execute("UPDATE outcome SET examined=examined+1,reserved_check=0 WHERE id=?", (task["id"],))

    db.execute("UPDATE outcome SET examiner=? WHERE id=?", (actor, task["id"]))
    return {
        "candidate": attempt["candidate"],
        "payload": payload,
        "used": task["examined"] + 1,
        "examination": task["examined"] + 1,
    }


def unopposed(db, task):
    require(
        not db.execute("SELECT 1 FROM finding WHERE task=?", (task,)).fetchone(),
        "unresolved material finding",
    )


def expire(db, task, final=False):
    require(
        not db.execute("SELECT examiner FROM outcome WHERE id=?", (task,)).fetchone()[0],
        "active examination needs verifier release",
    )
    require(
        not db.execute("SELECT 1 FROM verification WHERE task=? AND running IS NOT NULL", (task,)).fetchone(),
        "active examination needs verifier release",
    )
    for r in db.execute("SELECT * FROM verification WHERE task=?", (task,)).fetchall():
        for kind in ("checking/", "ready/"):
            retirement.release(db, task, kind + r["criterion"])
    if final:
        for criterion in checks(db, task):
            retirement.release(db, task, "failed-code/" + criterion)
        # A live dependent can reopen this exact prerequisite. Keep only
        # obligation keys, their prerequisite edges and spent allowances until
        # the last dependent leaves. A fresh plan must designate a verifier.
        db.execute(
            """UPDATE verification SET verifier=NULL,repair=NULL,payer=NULL,extra=0,
                     serial=0,candidate=NULL,artifact=NULL,source=NULL,running=NULL,
                     proof=NULL,failure=NULL,strategy=NULL WHERE task=?""",
            (task,),
        )
        db.execute("DELETE FROM finding WHERE task=?", (task,))
    else:
        db.execute(
            """UPDATE verification SET running=NULL,proof=NULL,candidate=NULL,artifact=NULL,
                   source=NULL,payer=NULL,extra=0 WHERE task=?""",
            (task,),
        )


def revise(db, task, review):
    """Move planned identities and dependency edges together, without renewing allowances."""
    key = task["id"]
    previous = decode(task["criteria"])
    revised = review["criteria"]
    planned = checks(db, key)
    require(
        not task["examiner"] and not any(r["running"] for r in planned.values()),
        "active examination needs verifier release",
    )
    if not planned and not db.execute("SELECT 1 FROM finding WHERE task=?", (key,)).fetchone():
        return
    mapping = review.get("mapping", {label: label for label in previous})
    fields(mapping, previous)
    require(
        all(name(target) in revised for target in mapping.values())
        and len(set(mapping.values())) == len(previous),
        "explicit criterion mapping required",
    )
    expire(db, key)
    for old in previous:
        for table in ("verification", "finding"):
            db.execute(f"UPDATE {table} SET criterion=? WHERE task=? AND criterion=?", ("@" + old, key, old))
        db.execute(
            "UPDATE owned SET lifetime=? WHERE task=? AND lifetime=?", ("@" + old, key, "failed-code/" + old)
        )
    for old, new in mapping.items():
        for table in ("verification", "finding"):
            db.execute(f"UPDATE {table} SET criterion=? WHERE task=? AND criterion=?", (new, key, "@" + old))
        db.execute(
            "UPDATE owned SET lifetime=? WHERE task=? AND lifetime=?", ("failed-code/" + new, key, "@" + old)
        )
        if old in planned:
            dependencies = [mapping[d] for d in decode(planned[old]["prerequisites"])]
            db.execute(
                "UPDATE verification SET prerequisites=? WHERE task=? AND criterion=?",
                (encode(dependencies), key, new),
            )
    for step in db.execute(
        "SELECT task,criterion,payer FROM verification WHERE payer IS NOT NULL"
    ).fetchall():
        route = decode(step["payer"])
        if route["task"] == key:
            route["criterion"] = mapping[route["criterion"]]
            db.execute(
                "UPDATE verification SET payer=? WHERE task=? AND criterion=?",
                (encode(route), step["task"], step["criterion"]),
            )


def accepted(db, task, root, candidate):
    confirm(db, root, task, candidate)
    unopposed(db, task)
    expire(db, task)


def plan(db, task, args, criteria, participant):
    fields(args, {"criterion", "verifier", "requires", "repair", "source"})
    key = task["id"], args["criterion"]
    verifier = name(args["verifier"])
    participant(verifier, "verifier")
    text(args["source"])
    old = row(db, key)
    require(not old or not old["running"], "examination active")
    require(
        task["examined"] == 0 and not task["reserved_check"],
        "cannot change an implicit obligation to reset capacity",
    )
    deps = args["requires"]
    require(
        type(args["repair"]) is bool
        and isinstance(deps, list)
        and all(name(d) in criteria and d != key[1] for d in deps),
        "invalid verification dependencies",
    )
    for dependency in deps:
        require(row(db, (key[0], dependency)), "plan prerequisites first")
    if old:
        require(decode(old["prerequisites"]) == deps, "change the underlying contract first")
        db.execute(
            "UPDATE verification SET verifier=?,repair=? WHERE task=? AND criterion=?",
            (verifier, args["repair"], *key),
        )
    else:
        db.execute(
            """INSERT INTO verification(task,criterion,verifier,prerequisites,repair,allowance)
                   VALUES(?,?,?,?,?,?)""",
            (*key, verifier, encode(deps), args["repair"], task["verification_cap"]),
        )
    return {"criterion": key[1], "verifier": verifier}


def payer(db, item):
    if not item["payer"]:
        return item
    route = decode(item["payer"])
    current = db.execute("SELECT cycle FROM outcome WHERE id=?", (route["task"],)).fetchone()
    paid = row(db, (route["task"], route["criterion"]))
    require(current and current[0] == route["cycle"] and paid, "billing obligation unavailable")
    return paid


def act(db, cfg, task, actor, action, args, participant):
    task_id, number, owner = task["id"], task["current"], task["owner"]
    root = Path(cfg["coord"])
    if action in {"suspend", "release-group"}:
        require(actor == owner, "coordinator required")
        fields(args, {"source"})
        source = text(args["source"])
        if action == "suspend":
            require(
                db.execute("SELECT 1 FROM finding WHERE task=? AND systemic", (task_id,)).fetchone(),
                "systemic evidence required",
            )
            db.execute("INSERT INTO suspension VALUES(?,?,?)", (owner, task_id, source))
        else:
            require(
                db.execute("DELETE FROM suspension WHERE owner=? AND task=?", (owner, task_id)).rowcount,
                "no matching suspension",
            )
        return {"owner": owner, "suspended": action == "suspend"}
    criteria = decode(task["criteria"])
    criterion = name(args.get("criterion"))
    require(criterion in criteria, "unknown criterion")
    key = task_id, criterion
    if action == "investigate":
        fields(args, {"criterion", "finding", "evidence", "systemic"}, {"purpose"})
        if "purpose" in args:
            text(args["purpose"])
        participant(actor, "reviewer")
        require(type(args["systemic"]) is bool, "systemic must be boolean")
        db.execute(
            "INSERT INTO finding VALUES(?,?,?,?,?,?)",
            (*key, actor, text(args["finding"]), text(args["evidence"]), args["systemic"]),
        )
        return {"approval_blocked": True, "recommend_suspend": args["systemic"]}
    if action == "resolve-finding":
        fields(args, {"criterion", "evidence"})
        participant(actor, "reviewer")
        text(args["evidence"])
        require(
            db.execute(
                "DELETE FROM finding WHERE task=? AND criterion=? AND reviewer=?", (*key, actor)
            ).rowcount,
            "no matching finding",
        )
        return {"resolved": criterion}
    if action == "grant-check" and not checks(db, task_id):
        fields(args, {"criterion", "reason"})
        text(args["reason"])
        require(actor == cfg["controller"], "controller required")
        require(not task["examiner"], "active examination")
        require(
            task["state"] in {"active", "submitted"}
            and not task["reserved_check"]
            and not db.execute(
                "SELECT 1 FROM assessment WHERE task=? AND number=? AND role='verifier'", (task_id, number)
            ).fetchone(),
            "no outstanding examination",
        )
        ordinary, available = limits(db, cfg)
        require(not ordinary or task["examined"] >= task["verification_cap"], "ordinary allowance remains")
        require(available > 0, "verification reserve exhausted")
        db.execute("UPDATE outcome SET reserved_check=1 WHERE id=?", (task_id,))
        return {"granted": task_id}
    require(task["state"] == "active" or action == "abandon-check", "live assignment required")
    if action == "plan-check":
        require(actor == owner, "coordinator required")
        return plan(db, task, args, criteria, participant)
    r = row(db, key)
    require(r and r["verifier"], "unplanned verification")

    if action == "compare-check":
        return compare_check(db, root, task, actor, args, r, participant)

    def update(clause, *values):
        db.execute("UPDATE verification SET " + clause + " WHERE task=? AND criterion=?", (*values, *key))

    if action == "charge-check":
        require(actor == cfg["controller"], "controller required")
        fields(args, {"criterion", "task", "obligation", "reason", "source", "serial", "candidate"})
        require(
            not r["running"]
            and r["artifact"]
            and not r["proof"]
            and r["serial"] == args["serial"]
            and r["candidate"] == args["candidate"],
            "current queued delivery required",
        )
        require(
            args["reason"] in {"regression", "rebase", "retarget", "correction"},
            "ordinary recheck belongs to child",
        )
        text(args["source"])
        account = db.execute("SELECT cycle FROM outcome WHERE id=?", (name(args["task"]),)).fetchone()
        require(account and row(db, (args["task"], name(args["obligation"]))), "unknown billing obligation")
        update(
            "payer=?",
            encode(
                dict(
                    task=args["task"],
                    criterion=args["obligation"],
                    cycle=account[0],
                    reason=args["reason"],
                    source=args["source"],
                )
            ),
        )
        return {"charge": args["task"], "obligation": args["obligation"]}
    if action == "repair":
        require(actor == owner and r["failure"], "coordinator and failure required")
        fields(args, {"criterion", "source"})
        text(args["source"])
        update("repair=1")
        return {"repair": criterion}
    if action == "strategy-proof":
        participant(actor, "verifier")
        require(actor == r["verifier"] and r["strategy"] == "required", "independent strategy check required")
        fields(args, {"criterion", "cause", "approach", "control", "before", "after"})
        for value in args.values():
            text(value)
        require(
            args["before"] != args["after"]
            and args["after"] == criteria[criterion]
            and args["cause"] != args["approach"],
            "discriminating result required",
        )
        update("strategy=?", encode(args))
        return {"checked": criterion}
    if action == "grant-check":
        require(actor == cfg["controller"], "controller required")
        fields(args, {"criterion", "reason"})
        text(args["reason"])
        account = payer(db, r)
        require(
            (
                account["used"] >= account["allowance"] + account["extra"]
                or (not limits(db, cfg)[0] and account["extra"] == 0)
            )
            and not r["running"],
            "ordinary allowance remains",
        )
        require(r["strategy"] != "required", "changed strategy required")
        require(limits(db, cfg)[1] > 0, "verification reserve exhausted")
        require(not r["proof"] and (r["failure"] or r["artifact"]), "no unresolved check")
        db.execute(
            "UPDATE verification SET extra=extra+1 WHERE task=? AND criterion=?",
            (account["task"], account["criterion"]),
        )
        return {"granted": criterion}
    if action == "ready":
        fields(args, {"criterion", "grant", "candidate", "payload", "source", "readiness"})
        require(
            db.execute(
                "SELECT 1 FROM attempt WHERE task=? AND number=? AND worker=? AND grant_ref=? AND live",
                (task_id, number, actor, args["grant"]),
            ).fetchone(),
            "wrong grant or worker",
        )
        require(not r["failure"] or r["repair"], "repair requires coordinator")
        assurance.ready(db, task, actor, args)
        for dependency in decode(r["prerequisites"]):
            previous = row(db, (task_id, dependency))
            require(
                previous["proof"] and previous["candidate"] == args["candidate"],
                "verification dependency pending",
            )
            resources.read_content(root, previous["artifact"], args["candidate"])
        candidate = text(args["candidate"])
        require(candidate != r["candidate"] or (not r["artifact"] and not r["proof"]), "already delivered")
        filename = resources.retain_content(db, root, candidate, args["payload"])
        invalidate_dependents(db, task_id, criterion)
        serial = r["serial"] + 1
        retirement.own(db, root, task_id, "next/" + criterion, filename)
        retirement.release(db, task_id, "failed-code/" + criterion)
        retirement.release(db, task_id, "ready/" + criterion)
        db.execute(
            "UPDATE owned SET lifetime=? WHERE task=? AND lifetime=?",
            ("ready/" + criterion, task_id, "next/" + criterion),
        )
        update(
            "serial=?,candidate=?,artifact=?,source=?,proof=NULL,payer=NULL",
            serial,
            candidate,
            filename,
            text(args["source"]),
        )
        return {"criterion": criterion, "serial": serial, "candidate": candidate}
    participant(actor, "verifier")
    require(actor == r["verifier"], "assigned verifier required")
    ticket = {
        "criterion": criterion,
        "serial": integer(args.get("serial"), 1),
        "candidate": text(args.get("candidate")),
    }
    current = ticket["serial"] == r["serial"] and ticket["candidate"] == r["candidate"]
    if current and action == "finish-check":
        for dependency in decode(r["prerequisites"]):
            previous = row(db, (task_id, dependency))
            require(
                previous["proof"] and previous["candidate"] == ticket["candidate"],
                "verification dependency pending",
            )
            resources.read_content(root, previous["artifact"], ticket["candidate"])
    if action == "start-check":
        fields(args, {*ticket, "probe"})
        require(current, "superseded delivery")
        require(not r["running"] and r["artifact"] and not r["proof"], "already started or finished")
        assurance.prepare(db, task, actor, args)
        require(r["strategy"] != "required", "changed strategy required")
        account = payer(db, r)
        require(account["used"] < account["allowance"] + account["extra"], "verification exhausted")
        bucket = (account["task"], account["criterion"])
        if account["used"] < account["allowance"] and limits(db, cfg)[0] > 0:
            db.execute("UPDATE verification_usage SET ordinary=ordinary+1")
        else:
            require(account["extra"] > 0, "verification ceiling exhausted")
            db.execute("UPDATE verification_usage SET exceptional=exceptional+1")
            db.execute(
                "UPDATE verification SET extra=extra-1,allowance=allowance+1 WHERE task=? AND criterion=?",
                bucket,
            )
        db.execute("UPDATE verification SET used=used+1 WHERE task=? AND criterion=?", bucket)
        for dependency in decode(r["prerequisites"]):
            previous = row(db, (task_id, dependency))
            require(
                previous["proof"] and previous["candidate"] == args["candidate"],
                "verification dependency pending",
            )
            resources.read_content(root, previous["artifact"], args["candidate"])
        require(not r["failure"] or r["repair"], "repair requires coordinator")
        payload = resources.read_content(root, r["artifact"], ticket["candidate"])
        retirement.own(db, root, task_id, "checking/" + criterion, r["artifact"])
        update("running=?,payer=NULL", encode(dict(ticket, artifact=r["artifact"])))
        return {
            "used": account["used"] + 1,
            "charged": list(bucket),
            "payload": payload,
            "expected": criteria[criterion],
        }
    running = decode(r["running"]) if r["running"] else {}
    filename = running.pop("artifact", None)
    require(running == ticket, "wrong active examination")
    resources.read_content(root, filename, ticket["candidate"])
    retirement.release(db, task_id, "checking/" + criterion)
    update("running=NULL")
    if current and (
        action == "abandon-check" or args.get("actual") != criteria[criterion] or "failure" in args
    ):
        if action == "finish-check":
            retirement.own(db, root, task_id, "failed-code/" + criterion, filename)
        retirement.release(db, task_id, "ready/" + criterion)
        update("artifact=NULL")
    if action == "abandon-check":
        fields(args, {*ticket, "reason"})
        text(args["reason"])
        return {"abandoned": True, "current": current}
    fields(args, {*ticket, "actual", "reference", "challenge"}, {"failure", "reproducer", "distinct"})
    passed = text(args["actual"]) == criteria[criterion] and "failure" not in args
    text(args["reference"])
    text(args["challenge"])
    if not current:
        return {"current": False, "passed": False}
    if not passed:
        invalidate_dependents(db, task_id, criterion)
        failure = text(args.get("failure"))
        text(args.get("reproducer"))
        recurring = bool(r["failure"])
        if "distinct" in args:
            delta = args["distinct"]
            fields(delta, {"previous", "progress", "cause"})
            require(
                recurring
                and delta["previous"] == decode(r["failure"])["failure"]
                and text(delta["cause"]) != delta["previous"]
                and text(delta["progress"]),
                "show a different cause and progress against the prior failure",
            )
            recurring = False
        update(
            "failure=?,strategy=?,proof=NULL",
            encode({"failure": failure, "reproducer": args["reproducer"]}),
            "required" if recurring else None,
        )
        if r["used"] >= r["allowance"] + r["extra"]:
            retirement.verified(db, task_id, number)
            db.execute(
                "DELETE FROM effect WHERE task=? AND action IN ('finish-check','ready','start-check','abandon-check')",
                (task_id,),
            )
            db.execute("DELETE FROM refusal WHERE task=?", (task_id,))
    elif current:
        if r["failure"]:
            retirement.summarize(db, task_id, 1, decode(r["failure"])["failure"], r["source"], args["actual"])
        update("proof=?,failure=NULL,strategy=NULL,extra=0", encode(args))
    return {"current": current, "passed": passed and current}


def compare_check(db, root, task, actor, args, item, participant):
    """Move a live proof across a disjoint edit. Never turn a ticket into an examination."""
    fields(
        args,
        {"criterion", "previous", "serial", "candidate", "payload", "source", "impact"},
        {"confirmation"},
    )
    key, criterion = task["id"], item["criterion"]
    require(actor == task["owner"], "coordinator required")
    require(
        item["proof"]
        and not item["failure"]
        and not item["running"]
        and item["serial"] == integer(args["serial"])
        and item["candidate"] == args["previous"],
        "current completed proof required",
    )
    name_of_target = text(args["candidate"])
    previous = resources.read_content(root, item["artifact"], item["candidate"])
    resources.confirm_inputs(db, root, key, task["current"])
    for parent in decode(item["prerequisites"]):
        earlier = row(db, (key, parent))
        require(earlier["proof"] and earlier["candidate"] == name_of_target, "compare prerequisites first")
        resources.read_content(root, earlier["artifact"], name_of_target)
    changed = assurance.compare(db, root, task, previous, args["payload"], [criterion], "verifier")
    rule = decode(task["responsibilities"])[criterion]
    if rule.get("independent") or "confirmation" in args:
        confirmation = args.get("confirmation")
        fields(confirmation, {"verifier", "source", "candidate", "previous"})
        participant(confirmation["verifier"], "verifier")
        require(
            confirmation["candidate"] == name_of_target
            and confirmation["previous"] == item["candidate"]
            and text(confirmation["source"]),
            "wrong comparison confirmation",
        )
    impact = args["impact"]
    fields(impact, changed)
    for why in impact.values():
        text(why)
    require(not suspended(db, task["owner"]), "coordinator workload suspended")
    unopposed(db, key)
    participant(item["verifier"], "verifier")
    filename = resources.retain_content(db, root, name_of_target, args["payload"])
    retirement.own(db, root, key, "ready/" + criterion, filename)
    retirement.release(db, key, "ready/" + criterion, only=item["artifact"])
    proof = decode(item["proof"])
    proof.setdefault("origin", item["candidate"])
    proof["comparison"] = {
        "owner": actor,
        "source": text(args["source"]),
        "impact": impact,
        "confirmation": args.get("confirmation"),
    }
    serial = item["serial"] + 1
    db.execute(
        """UPDATE verification SET serial=?,candidate=?,artifact=?,proof=?,source=?
           WHERE task=? AND criterion=?""",
        (serial, name_of_target, filename, encode(proof), args["source"], key, criterion),
    )
    return {"criterion": criterion, "candidate": name_of_target, "serial": serial, "reused": True}
