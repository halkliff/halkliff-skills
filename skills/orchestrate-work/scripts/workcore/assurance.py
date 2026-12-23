"""Evidence obligations for the current decision. Private material expires at approval."""

from .settings import decode, digest, encode, fields, name, require, text


def labels(values):
    require(isinstance(values, list) and values, "expected nonempty list")
    require(len({text(v) for v in values}) == len(values), "duplicate requirement")
    return values


def responsibilities(criteria, brief):
    fields(brief, criteria)
    for key, rule in brief.items():
        fields(
            rule,
            {"failure", "observe"},
            {"inputs", "role_inputs", "assumptions", "checks", "integration", "reconcile", "independent"},
        )
        if "role_inputs" in rule:
            fields(rule["role_inputs"], (), {"reviewer", "verifier"})
            require(rule.get("inputs") and rule["role_inputs"], "declare shared inputs before role evidence")
            for extra in rule["role_inputs"].values():
                labels(extra)
        require(type(rule.get("independent", False)) is bool, "boolean comparison policy required")
        require(type(rule.get("reconcile", False)) is bool, "boolean reconciliation required")
        require(
            len({text(rule["failure"]), text(rule["observe"]), criteria[key]}) == 3,
            "describe the failure and distinguishing observation separately",
        )
        for field in ("inputs", "assumptions", "checks", "integration"):
            if field in rule:
                for value in labels(rule[field]):
                    if field != "inputs":
                        name(value)
    return encode(brief)


SCHEMA = """
CREATE TABLE evidence (
    task TEXT, number INTEGER, kind TEXT, subject TEXT, candidate TEXT,
    actor TEXT, body TEXT, PRIMARY KEY(task, number, kind, subject),
    FOREIGN KEY(task, number) REFERENCES attempt
);
"""


def remember(db, task, kind, subject, actor, candidate, body):
    db.execute(
        "INSERT OR REPLACE INTO evidence VALUES(?,?,?,?,?,?,?)",
        (task["id"], task["current"], kind, subject, candidate, actor, encode(body)),
    )


def evidence(db, task, kind, subject, candidate):
    return db.execute(
        "SELECT * FROM evidence WHERE task=? AND number=? AND kind=? AND subject=? AND candidate=?",
        (task["id"], task["current"], kind, subject, candidate),
    ).fetchone()


def ready(db, task, worker, args):
    report = args["readiness"]
    fields(report, {"behavior", "changed_tests", "exercised", "affected"})
    text(report["behavior"])
    require(isinstance(report["changed_tests"], list), "list changed tests")
    fields(report["exercised"], report["changed_tests"])
    for test in report["changed_tests"]:
        text(test)
        text(report["exercised"][test])
    labels(report["affected"])
    subject = args.get("criterion", "")
    remember(db, task, "ready", subject, worker, args["candidate"], report)
    db.execute(
        "DELETE FROM evidence WHERE task=? AND number=? AND subject=? AND kind='coverage'",
        (task["id"], task["current"], subject),
    )


def coverage(db, task, actor, args):
    fields(args, {"candidate", "criterion", "reference"})
    require(actor == task["owner"], "coordinator required")
    subject = args["criterion"]
    receipt = evidence(db, task, "ready", subject, args["candidate"])
    require(receipt and actor != receipt["actor"], "current readiness required")
    remember(db, task, "coverage", subject, actor, args["candidate"], text(args["reference"]))
    return {"confirmed": subject}


def prepare(db, task, actor, args):
    subject, candidate = args.get("criterion", ""), args["candidate"]
    rules = decode(task["responsibilities"])
    relevant = [rules[subject]] if subject else rules.values()
    require(evidence(db, task, "ready", subject, candidate), "missing worker readiness")
    if any(rule.get("reconcile") for rule in relevant):
        receipt = evidence(db, task, "coverage", subject, candidate)
        require(receipt and receipt["actor"] == task["owner"], "coordinator reconciliation required")
    probe = args["probe"]
    fields(probe, {"main", "alternate", "expected"})
    require(text(probe["main"]) != text(probe["alternate"]), "select a distinct alternate")
    text(probe["expected"])
    remember(db, task, "probe", subject, actor, candidate, probe)


def requirements(task, stage):
    return {key for rule in decode(task["responsibilities"]).values() for key in rule.get(stage, [])}


def record(db, task, attempt, actor, args, participant):
    fields(args, {"stage", "check", "candidate", "passed", "reference"}, {"challenge"})
    stage, key = args["stage"], name(args["check"])
    require(stage in ("checks", "assumptions", "integration"), "unknown validation stage")
    require(key in requirements(task, stage), "undeclared check")
    candidate = args["candidate"]
    require(attempt and candidate == attempt["candidate"], "wrong validation candidate")
    allowed = ("accepted",) if stage == "integration" else ("submitted", "verified")
    require(task["state"] in allowed, "wrong validation stage")
    text(args["reference"])
    require(type(args["passed"]) is bool or args["passed"] is None, "boolean or unavailable result required")
    if stage == "assumptions":
        participant(actor, "verifier")
        proof = args.get("challenge")
        fields(proof, {"model_author", "assumption", "counterexample", "consumer", "observed", "limits"})
        for value in proof.values():
            text(value)
        require(proof["assumption"] == key, "wrong assumption for declared check")
        name(proof["model_author"])
        require(
            actor not in {attempt["worker"], proof["model_author"], task["owner"]},
            "independent challenger required",
        )
    else:
        require(actor == task["owner"] and "challenge" not in args, "coordinator result required")
    prior = evidence(db, task, stage, key, candidate)
    require(
        not prior or (decode(prior["body"])["passed"] is None and args["passed"] is not None),
        "result already recorded",
    )
    remember(db, task, stage, key, actor, candidate, args)
    return {"check": key, "passed": args["passed"]}


def pending(db, task, candidate, *, integration=False):
    stages = ("integration",) if integration else ("checks", "assumptions")
    gaps = []
    for stage in stages:
        for check in sorted(requirements(task, stage)):
            result = evidence(db, task, stage, check, candidate)
            prefix = f"{stage}/{check} "
            if not result:
                gaps.append(prefix + "pending")
            else:
                passed = decode(result["body"])["passed"]
                if passed is not True:
                    gaps.append(prefix + ("unavailable" if passed is None else "failed"))
    return gaps


def validate(db, task, candidate, *, integration=False):
    gaps = pending(db, task, candidate, integration=integration)
    require(not gaps, "required validation: " + ", ".join(gaps))


def inventory(payload):
    """A canonical native delivery is a flat map of named inputs to their content."""
    result = decode(payload)
    require(isinstance(result, dict) and result and encode(result) == payload, "canonical inventory required")
    for key, value in result.items():
        require(isinstance(value, str) and text(key) == key.strip(), "invalid input")
    return result


def delivery_inputs(db, root, task, number, payload):
    from . import git_port, landing

    if not landing.lookup(db, "proposal", task["id"]):
        return {}, inventory(payload)
    snapshot = landing.lookup(db, "snapshot", task["id"], number)
    require(snapshot and snapshot["proof"] == payload, "exact Git preview required")
    proof = decode(payload)
    repo = git_port.Repository({"coord": str(root)}, proof["spec"]["repo"])
    # Squash previews have no ancestry link to the submitted contribution.
    # A change on either side of the merge must appear in the comparison.
    inputs = {}
    for side in ("head", "tree"):
        for entry in repo.git("ls-tree", "-r", "-z", proof[side]).split("\0"):
            if entry:
                info, path = entry.split("\t", 1)
                mode, kind, oid = info.split()
                require(kind == "blob" and mode in {"100644", "100755"}, "unsupported Git input")
                inputs.setdefault(path, {})[side] = (mode, oid)
    boundary = {
        key: value
        for key, value in proof.items()
        if key not in {"head", "tree", "parents", "preview", "attempt"}
    }
    return boundary, inputs


def support_inputs(rule, role):
    shared = set(rule.get("inputs", []))
    for owner, extra in rule.get("role_inputs", {}).items():
        if role is None or role == owner:
            shared.update(extra)
    return shared


def dependencies(db, task, criteria):
    edges = {
        key: decode(parents)
        for key, parents in db.execute(
            "SELECT criterion, prerequisites FROM verification WHERE task=?", (task["id"],)
        )
    }
    pending = list(criteria)
    seen = set()
    while pending:
        key = pending.pop()
        if key not in seen:
            seen.add(key)
            pending.extend(edges.get(key, []))
    return seen


def compare(db, root, task, before, after, criteria, role=None):
    from . import landing, retirement

    saved = retirement.retained(db, task["id"])
    number = saved["number"] if saved else task["current"]
    if saved and saved.get("pins"):
        cfg = {"coord": str(root)}
        retirement.confirm_pass(cfg, saved)
        landing.check(db, cfg, task, "assess", {"candidate": digest(after.encode())})
    original, previous = delivery_inputs(db, root, task, number, before)
    boundary, current = delivery_inputs(db, root, task, task["current"], after)
    require(original == boundary, "Git delivery boundary changed")
    changed = {k for k in previous.keys() | current.keys() if previous.get(k) != current.get(k)}
    require(changed, "comparison needs a change")
    brief = decode(task["responsibilities"])
    for key in sorted(dependencies(db, task, criteria)):
        inputs = support_inputs(brief[key], role)
        require(inputs and inputs <= previous.keys(), "unknown input boundary")
        require(changed.isdisjoint(inputs), f"changed support for {key}")
    return changed


def correction_scope(db, root, task, payload, paths):
    _, inputs = delivery_inputs(db, root, task, task["current"], payload)
    selected = set(labels(paths))
    require(selected < inputs.keys(), "select existing correction inputs")
    for rule in decode(task["responsibilities"]).values():
        basis = support_inputs(rule, None)
        require(basis and basis <= inputs.keys() - selected, "correction affects assessed inputs")
    require(requirements(task, "checks"), "correction needs mandatory validation")


def compare_delivery(db, root, task, prior, candidate, role, claims=None):
    from . import resources

    key = task["id"]
    resources.confirm_inputs(db, root, key, prior["number"])
    resources.confirm_inputs(db, root, key, task["current"])
    bindings = [
        db.execute("SELECT bindings FROM inputs WHERE task=? AND number=?", (key, number)).fetchone()
        for number in (prior["number"], task["current"])
    ]
    require(bindings[0] == bindings[1], "external input boundary changed")
    previous = resources.payload(db, root, key, prior["number"], prior["candidate"])
    current = resources.payload(db, root, key, task["current"], candidate)
    changed = compare(db, root, task, previous, current, claims or decode(task["criteria"]), role)
    if claims:
        require(
            dependencies(db, task, claims) <= set(claims), "retain prerequisites with dependent judgments"
        )
    if prior.get("correction"):
        require(changed == set(prior["correction"]["paths"]), "correction exceeds grant")
    return changed
