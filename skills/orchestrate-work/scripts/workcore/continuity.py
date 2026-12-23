"""Decision provenance, dependency changes and owner-directed work."""

from . import assurance, knowledge, resources
from .settings import decode, digest, encode, fields, integer, name, preview, require, text

SCHEMA = (
    """
CREATE TABLE premise (
    id TEXT, version INTEGER, scope TEXT, kind TEXT, owner TEXT, wording TEXT,
    source TEXT, verifier TEXT REFERENCES participant, attestation TEXT, revision TEXT,
    PRIMARY KEY(id,version), UNIQUE(id,source)
);
CREATE TABLE reliance (
    task TEXT REFERENCES outcome, premise TEXT, version INTEGER, source TEXT,
    PRIMARY KEY(task,premise), FOREIGN KEY(premise,version) REFERENCES premise
);
CREATE TABLE edge (
    task TEXT REFERENCES outcome, upstream TEXT REFERENCES outcome, source TEXT,
    agreement TEXT, PRIMARY KEY(task,upstream)
);
CREATE TABLE subscription (
    task TEXT REFERENCES outcome, upstream TEXT REFERENCES outcome, source TEXT,
    PRIMARY KEY(task,upstream)
);
CREATE TABLE notice (
    task TEXT REFERENCES outcome, topic TEXT, serial INTEGER, pending INTEGER,
    PRIMARY KEY(task,topic)
);
CREATE TABLE delivery (
    task TEXT, topic TEXT, serial INTEGER, recipient TEXT REFERENCES participant, ack TEXT,
    PRIMARY KEY(task,topic,serial), FOREIGN KEY(task,topic) REFERENCES notice
);
CREATE TABLE notice_resolution (
    task TEXT, topic TEXT, serial INTEGER, owner TEXT REFERENCES participant, source TEXT,
    PRIMARY KEY(task,topic,serial), FOREIGN KEY(task,topic) REFERENCES notice
);
CREATE TABLE criteria_history (
    task TEXT REFERENCES outcome, generation INTEGER, criteria TEXT, source TEXT,
    verifier TEXT REFERENCES participant, attestation TEXT, PRIMARY KEY(task,generation)
);
CREATE TABLE correction (
    task TEXT REFERENCES outcome, generation INTEGER, cause TEXT, semantic INTEGER, resolution TEXT,
    PRIMARY KEY(task,generation)
);
CREATE TABLE transfer (
    task TEXT REFERENCES outcome, old TEXT, new TEXT, source TEXT, receipt TEXT,
    revalidation TEXT, PRIMARY KEY(task,source)
);
CREATE TABLE extension (
    task TEXT REFERENCES outcome, source TEXT PRIMARY KEY, extra INTEGER
);
CREATE TABLE label (
    name TEXT PRIMARY KEY COLLATE NOCASE, task TEXT REFERENCES outcome, source TEXT
);
CREATE TABLE challenge (
    task TEXT REFERENCES outcome, number INTEGER, reason TEXT,
    challenger TEXT, source TEXT, PRIMARY KEY(task,number)
);
CREATE TABLE configuration (
    revision TEXT PRIMARY KEY, config TEXT, approval TEXT
);
"""
    + knowledge.SCHEMA
)

CONTROLS = {"record", "impact", "configure", "allocate"} | knowledge.CONTROLS
ADMINISTRATION = {
    "rename",
    "depend",
    "subscribe",
    "ack",
    "resolve",
    "transfer",
    "revoke",
    "budget",
    "settle",
    "challenge",
    "strategy",
    "extend",
}
ACTIONS = ADMINISTRATION | {"sample", "wake", "reconcile"}


def expectations(criteria):
    require(
        isinstance(criteria, dict) and criteria and "overall" not in criteria,
        "expected named acceptance criteria",
    )
    for key, value in criteria.items():
        name(key)
        text(value)
    return encode(criteria)


def allowance(db, task):
    extra = db.execute("SELECT coalesce(sum(extra),0) FROM extension WHERE task=?", (task,)).fetchone()[0]
    return db.execute("SELECT round_cap FROM outcome WHERE id=?", (task,)).fetchone()[0] + extra


def stalled(db, task):
    return (
        db.execute("SELECT 1 FROM challenge WHERE task=? AND source IS NULL", (task,)).fetchone() is not None
    )


def check_failures(db, task, number):
    count = db.execute(
        """
        SELECT count(*) FROM terminal WHERE task=? AND disposition!='submitted'
        AND number>coalesce((SELECT max(number) FROM challenge WHERE task=? AND source IS NOT NULL),0)
    """,
        (task, task),
    ).fetchone()[0]
    if count >= 2:
        db.execute(
            "INSERT OR IGNORE INTO challenge(task,number,reason) VALUES(?,?,'repeated non-delivery')",
            (task, number),
        )


def require_role(db, actor, role):
    row = db.execute("SELECT * FROM participant WHERE id=?", (actor,)).fetchone()
    require(row and row["role"] == role, f"expected enrolled {role}")
    routes = decode(db.execute("SELECT config FROM run").fetchone()[0])["routes"]
    require(row["selected"] == encode(routes.get(row["route"])), "placement requires refresh")
    return row


def descendants(db, tasks):
    """One visit per outcome even when a correction arrives via both sides of a join."""
    return [
        r[0]
        for r in db.execute(
            """
        WITH RECURSIVE affected(id) AS (
            SELECT value FROM json_each(?)
            UNION SELECT edge.task FROM edge JOIN affected ON upstream=affected.id
        ) SELECT id FROM affected ORDER BY id
    """,
            (encode(sorted(tasks)),),
        )
    ]


def publish(db, subject):
    db.execute(
        """
        INSERT INTO notice(task,topic,serial,pending)
        SELECT task,?,1,1 FROM (
            SELECT task FROM edge WHERE upstream=?
            UNION SELECT task FROM subscription WHERE upstream=?
        ) JOIN outcome o ON task=o.id WHERE o.state!='retired'
        ON CONFLICT(task,topic) DO UPDATE SET serial=serial+1, pending=1
    """,
        (subject, subject, subject),
    )


def require_clear_inbox(db, key):
    pending = db.execute("SELECT 1 FROM notice WHERE task=? AND pending", (key,)).fetchone()
    outstanding = db.execute("SELECT 1 FROM delivery WHERE task=? AND ack IS NULL", (key,)).fetchone()
    require(not pending and not outstanding, "outstanding notice")


def invalidate(db, tasks, cause, *, semantic=False):
    from . import retirement

    affected = descendants(db, tasks)
    for task in affected:
        retirement.forget_pass(db, task)
        db.execute(
            """
            UPDATE outcome SET generation=generation+1, blocked=1,
            state=CASE WHEN state='active' THEN 'stopping' ELSE state END WHERE id=?
        """,
            (task,),
        )
        db.execute(
            "INSERT INTO correction SELECT id,generation,?,?,NULL FROM outcome WHERE id=?",
            (cause, semantic, task),
        )
        publish(db, task)
    return affected


def record(db, revision, args):
    fields(args, {"id", "scope", "kind", "owner", "wording", "source", "previous", "verifier", "attestation"})
    key = name(args["id"])
    owner = name(args["owner"])
    kind = args["kind"]
    require(kind in {"author", "estimate", "observation", "proposal"}, "invalid decision kind")
    require((kind == "author") == (owner == "author"), "misattributed authority")
    verifier = name(args["verifier"])
    require_role(db, verifier, "verifier")
    require(verifier != owner, "independent attestation required")
    prior = db.execute("SELECT * FROM premise WHERE id=? ORDER BY version DESC LIMIT 1", (key,)).fetchone()
    scope = text(args["scope"])
    require(not prior or prior["scope"] == scope, "decision scope changed")
    previous = integer(args["previous"])
    require(previous == (prior["version"] if prior else 0), "stale decision")
    version = previous + 1
    db.execute(
        "INSERT INTO premise VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            key,
            version,
            scope,
            kind,
            owner,
            text(args["wording"]),
            text(args["source"]),
            verifier,
            text(args["attestation"]),
            revision,
        ),
    )
    direct = [r[0] for r in db.execute("SELECT task FROM reliance WHERE premise=?", (key,))]
    affected = invalidate(db, direct, encode([key, version]), semantic=True)
    return {"version": version, "affected": affected}


def impact(db, cfg, revision, settings):
    new = preview(settings)["config"]
    for key in ("controller", "contract", "project", "roots", "host", "checkout", "coord", "head", "version"):
        require(cfg[key] == new[key], f"immutable setting {key}")
    changed = sorted(
        key
        for key in set(cfg["routes"]) | set(new["routes"])
        if cfg["routes"].get(key) != new["routes"].get(key)
    )
    limits = sorted(
        key
        for key in set(cfg["limits"]) | set(new["limits"])
        if cfg["limits"].get(key) != new["limits"].get(key)
    )
    if cfg.get("scoring") != new["scoring"]:
        limits.append("scoring")
    require(changed or limits or cfg["origins"] != new["origins"], "no configuration change")
    # A return to the same values must not revive a request from an older revision.
    new["parent"] = revision
    affected = []
    for row in db.execute("""
        SELECT o.id,p.route,w.route AS worker FROM outcome o
        JOIN participant p ON o.owner=p.id
        LEFT JOIN attempt a ON o.id=a.task AND o.current=a.number
        LEFT JOIN participant w ON a.worker=w.id WHERE o.state!='retired'
    """):
        if (
            set(limits) - {"rounds"}
            or row["route"] in changed
            or row["worker"] in changed
            or any(cfg["routes"].get(k, {}).get("role") in {"reviewer", "verifier"} for k in changed)
        ):
            affected.append(row["id"])
    tasks = descendants(db, affected)
    return {
        "config": new,
        "revision": digest(encode(new).encode()),
        "routes": changed,
        "limits": limits,
        "affected": tasks,
        "owners": sorted(
            {
                r[0]
                for r in db.execute(
                    "SELECT owner FROM outcome WHERE id IN (SELECT value FROM json_each(?))", (encode(tasks),)
                )
            }
        ),
        "risk": "suspend affected outcomes and recheck authority" if tasks else "future assignments only",
    }


def control(db, cfg, revision, action, actor, args):
    require(actor == cfg["controller"], "controller required")
    if action in knowledge.CONTROLS:
        return knowledge.control(db, args, action)
    if action == "allocate":
        return resources.allocate(db, args)
    if action == "record":
        return record(db, revision, args)
    fields(args, {"settings"} if action == "impact" else {"settings", "expected", "approval"})
    result = impact(db, cfg, revision, args["settings"])
    if action == "configure":
        require(args["expected"] == digest(encode(result).encode()), "configuration impact changed")
        approval = text(args["approval"])
        db.execute("INSERT INTO configuration SELECT revision, config, approval FROM run")
        db.execute(
            "UPDATE run SET revision=?,config=?,approval=?",
            (result["revision"], encode(result["config"]), approval),
        )
        invalidate(db, result["affected"], "configuration/" + result["revision"])
    else:
        result["expected"] = digest(encode(result).encode())
    return result


def unsettled(db, key):
    return (
        db.execute(
            """
        WITH RECURSIVE required(id) AS (
            SELECT upstream FROM edge WHERE task=?
            UNION SELECT e.upstream FROM edge e JOIN required r ON e.task=r.id
        ) SELECT 1 FROM required r JOIN outcome o ON r.id=o.id
        WHERE o.blocked OR o.hold IS NOT NULL OR o.state NOT IN ('integrated','retired')
        OR EXISTS(SELECT 1 FROM suspension s WHERE s.owner=o.owner)
        OR EXISTS(SELECT 1 FROM finding f WHERE f.task=o.id)
    """,
            (key,),
        ).fetchone()
        is not None
    )


def link(db, task, action, args):
    key = task["id"]
    if action == "depend":
        require(task["state"] == "ready" and not task["blocked"], "dependencies frozen")
        if "premise" in args:
            fields(args, {"premise", "source", "version"})
            latest = db.execute(
                "SELECT * FROM premise WHERE id=? ORDER BY version DESC LIMIT 1", (name(args["premise"]),)
            ).fetchone()
            require(
                latest and latest["version"] == integer(args["version"], 1) and latest["kind"] != "proposal",
                "unconfirmed decision",
            )
            db.execute(
                "INSERT INTO reliance VALUES(?,?,?,?)",
                (key, latest["id"], latest["version"], text(args["source"])),
            )
            return {"bound": latest["id"]}
    upstream = name(args.get("upstream"))
    require(upstream != key, "self dependency")
    if action == "depend":
        fields(args, {"upstream", "source", "agreement"})
        require(upstream not in descendants(db, [key]), "dependency cycle")
        db.execute(
            "INSERT INTO edge VALUES(?,?,?,?)", (key, upstream, text(args["source"]), text(args["agreement"]))
        )
    else:
        fields(args, {"upstream", "source"})
        db.execute("INSERT INTO subscription VALUES(?,?,?)", (key, upstream, text(args["source"])))
    return {"bound": upstream}


def consume_notice(db, item):
    count = db.execute(
        "UPDATE notice SET pending=0 WHERE task=? AND topic=? AND serial=? AND pending=1",
        item,
    ).rowcount
    require(count == 1, "stale or delivered notice")


def govern(db, cfg, task, action, actor, args):
    key = task["id"]
    if action == "challenge":
        require(actor == task["owner"] and not task["hold"], "active coordinator required")
        fields(args, {"reason"})
        db.execute(
            "INSERT INTO challenge(task,number,reason) VALUES(?,?,?)",
            (key, task["current"], text(args["reason"])),
        )
        return {"challenge": key}
    if action == "strategy":
        require_role(db, actor, "verifier")
        require(not task["hold"] and stalled(db, key), "no active challenge")
        fields(args, {"source", "cause", "approach", "control", "before", "after"})
        for value in args.values():
            text(value)
        require(
            args["before"] != args["after"] and args["cause"] != args["approach"],
            "strategy must distinguish the old and new approaches",
        )
        db.execute(
            "UPDATE challenge SET challenger=?,source=? WHERE task=? AND source IS NULL",
            (actor, encode(args), key),
        )
        return {"checked": key}
    if action in {"depend", "subscribe", "wake", "ack", "reconcile"}:
        require(actor == task["owner"], "coordinator required")
        require_role(db, actor, "coordinator")
        require(not task["hold"], "outcome held")
        if action == "ack":
            fields(args, {"topic", "serial", "source"})
            count = db.execute(
                """UPDATE delivery SET ack=?
                WHERE task=? AND topic=? AND serial=? AND ack IS NULL""",
                (text(args["source"]), key, name(args["topic"]), integer(args["serial"], 1)),
            ).rowcount
            require(count == 1, "stale delivery")
            return {"acknowledged": key, "topic": args["topic"], "serial": args["serial"]}
        if action == "reconcile":
            fields(args, {"topic", "serial", "source"})
            require(task["state"] == "integrated", "integration required")
            item = (key, name(args["topic"]), integer(args["serial"], 1))
            consume_notice(db, item)
            db.execute(
                "INSERT INTO notice_resolution VALUES(?,?,?,?,?)", (*item, actor, text(args["source"]))
            )
            return {"reconciled": key, "topic": args["topic"], "serial": args["serial"]}
        if action != "wake":
            return link(db, task, action, args)
        fields(args, {"topic", "serial"})
        require(
            not task["blocked"]
            and task["state"] in {"ready", "stopped", "rework"}
            and task["rounds"] < allowance(db, key)
            and not stalled(db, key)
            and resources.available(db, key),
            "not actionable",
        )
        consume_notice(db, (key, name(args["topic"]), integer(args["serial"], 1)))
        db.execute("INSERT INTO delivery VALUES(?,?,?,?,NULL)", (key, args["topic"], args["serial"], actor))
        return {"actionable": key, "topic": args["topic"], "serial": args["serial"]}
    require(actor == cfg["controller"], "controller required")
    if action == "rename":
        fields(args, {"label", "source"})
        require(not task["hold"], "outcome held")
        db.execute("INSERT INTO label VALUES(?,?,?)", (name(args["label"]), key, text(args["source"])))
        return {"task": key, "label": args["label"]}
    if action == "sample":
        return resources.measure(db, cfg, task, args)
    if action == "budget":
        require(not task["hold"], "outcome held")
        return resources.bind(db, task, args)
    if action == "settle":
        fields(args, {"charges", "source"})
        require(task["state"] in {"stopped", "rework"} and args["charges"], "no unsettled stop")
        resources.settle(db, key, task["current"], args["charges"])
        db.execute(
            "INSERT INTO decision VALUES (?,?,?,?,?)",
            (key, task["current"], action, actor, text(args["source"])),
        )
        return {"settled": key}
    if action == "revoke":
        fields(args, {"grant", "source"})
        row = db.execute(
            "SELECT grant_ref FROM attempt WHERE task=? AND number=? AND live", (key, task["current"])
        ).fetchone()
        require(row and row[0] == text(args["grant"]) and not task["blocked"], "inactive grant")
        return {"affected": invalidate(db, [key], "withdrawal/" + text(args["source"]))}
    require(not task["hold"], "outcome held")
    require(task["state"] not in {"stopping", "active"}, "confirm cessation first")
    if action == "extend":
        fields(args, {"outcome", "stage", "extra", "source"})
        require(
            task["state"] == "exhausted" and args["stage"] == "delivery" and args["outcome"] == key,
            "extension scope mismatch",
        )
        db.execute(
            "INSERT INTO extension VALUES(?,?,?)", (key, text(args["source"]), integer(args["extra"], 1))
        )
        db.execute("UPDATE outcome SET state='rework' WHERE id=?", (key,))
        return {"round_limit": allowance(db, key)}
    if action == "transfer":
        fields(args, {"owner", "receipt", "source"}, {"revalidation"})
        owner = name(args["owner"])
        require_role(db, owner, "coordinator")
        require(owner != task["owner"], "same owner")
        require(task["state"] not in {"accepted", "integrated"}, "accepted delivery has an owner")
        proof = args.get("revalidation")
        from . import retirement

        saved = retirement.retained(db, key)
        fallback = retirement.retained(db, key, fallback=True)
        current_review = task["state"] in {"verified", "submitted"}
        if saved or current_review:
            required = {"stage", "candidate", "verifier", "source"}
            if saved and current_review:
                required.add("retained")
            if fallback:
                required.add("fallback")
            fields(proof, required)
            if fallback:
                require(proof["fallback"] == fallback["candidate"], "revalidate the earlier fallback")
            if saved and current_review:
                require(proof["retained"] == saved["candidate"], "revalidate the retained pass")
            require_role(db, name(proof["verifier"]), "verifier")
            text(proof["source"])
            current = db.execute(
                "SELECT candidate FROM attempt WHERE task=? AND number=?",
                (key, task["current"] if current_review else saved["number"]),
            ).fetchone()[0]
            require(
                not task["blocked"] and proof["candidate"] == current and proof["stage"] == "delivery",
                "revalidation does not apply",
            )
        else:
            require(proof is None, "no current evidence to revalidate")
        db.execute(
            "INSERT INTO transfer VALUES(?,?,?,?,?,?)",
            (key, task["owner"], owner, text(args["source"]), text(args["receipt"]), encode(proof)),
        )
        db.execute("UPDATE outcome SET owner=? WHERE id=?", (owner, key))
        return {"owner": owner}
    fields(args, {"generation", "source"}, {"review"})
    require(task["blocked"] and task["generation"] == integer(args["generation"]), "stale correction")
    require(not unsettled(db, key), "dependency pending")
    semantic = db.execute(
        """SELECT 1 FROM correction WHERE task=?
        AND resolution IS NULL AND semantic""",
        (key,),
    ).fetchone()
    if semantic:
        require("review" in args, "criteria review required")
        review = args["review"]
        fields(review, {"criteria", "verifier", "attestation", "responsibilities"}, {"mapping"})
        verifier = name(review["verifier"])
        require_role(db, verifier, "verifier")
        revised = expectations(review["criteria"])
        from . import verification

        verification.revise(db, task, review)
        db.execute(
            "INSERT INTO criteria_history VALUES(?,?,?,?,?,?)",
            (key, task["generation"], revised, text(args["source"]), verifier, text(review["attestation"])),
        )
        brief = assurance.responsibilities(review["criteria"], review["responsibilities"])
        db.execute("UPDATE outcome SET criteria=?,responsibilities=? WHERE id=?", (revised, brief, key))
    else:
        require("review" not in args, "no premise change")
    for item in db.execute("SELECT premise FROM reliance WHERE task=?", (key,)).fetchall():
        current = db.execute(
            "SELECT * FROM premise WHERE id=? ORDER BY version DESC LIMIT 1", (item[0],)
        ).fetchone()
        require(current["kind"] != "proposal", "unconfirmed decision")
        db.execute(
            "UPDATE reliance SET version=? WHERE task=? AND premise=?", (current["version"], key, item[0])
        )
    db.execute(
        "UPDATE correction SET resolution=? WHERE task=? AND resolution IS NULL", (text(args["source"]), key)
    )
    state = "rework" if task["current"] else "ready"
    if task["rounds"] >= allowance(db, key):
        state = "exhausted"
    db.execute("UPDATE outcome SET blocked=0,state=? WHERE id=?", (state, key))
    return {"state": state, "generation": task["generation"]}
