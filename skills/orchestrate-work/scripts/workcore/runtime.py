"""Record native-only assignments through a trusted local controller.

An actor identifies the source observed by the controller. This is not a user
authentication service, a remote launcher or a sandbox for child processes.
"""

from contextlib import ExitStack
import re
import sqlite3
from pathlib import Path

from . import assurance, continuity, landing, resources, retirement, verification
from .continuity import require_role as participant
from .settings import (
    Refused,
    decode,
    digest,
    encode,
    fields,
    integer,
    name,
    placement,
    require,
    text,
)
from .store import recover, status, transaction


def capacity(db, cfg, task, rounds):
    return (
        rounds < continuity.allowance(db, task["id"])
        and verification.has_capacity(db, cfg, task)
        and resources.available(db, task["id"])
    )


def judgments(db, task, number):
    return db.execute("SELECT * FROM assessment WHERE task=? AND number=?", (task, number)).fetchall()


def applicable(db, task, candidate, prior):
    """Keep the actual author and revision of every applicable judgment."""
    if prior and task["current"] == prior["number"]:
        require(candidate == prior["candidate"], "wrong retained delivery")
        for role, basis in prior["basis"].items():
            participant(db, basis["actor"], role)
        return list(prior["basis"].values())
    rows = judgments(db, task["id"], task["current"])
    if prior:
        for earlier in prior["basis"].values():
            link = assurance.evidence(db, task, "applicable", earlier["role"], candidate)
            if link:
                require(
                    link["actor"] == earlier["actor"]
                    and earlier["passed"]
                    and decode(link["body"])["original"] == earlier["candidate"] == prior["candidate"],
                    "assessment support changed",
                )
                participant(db, link["actor"], earlier["role"])
                rows.append(earlier)
    return rows


def compare_assessment(db, root, task, attempt, actor, args):
    fields(args, {"role", "original", "candidate", "impact", "support"}, {"overall"})
    role = args["role"]
    require(role in ("reviewer", "verifier"), "independent assessor required")
    participant(db, actor, role)
    require(task["state"] == "submitted" and not task["examiner"], "no open comparison")
    prior = retirement.retained(db, task["id"])
    require(prior and args["original"] == prior["candidate"], "wrong original")
    candidate = args["candidate"]
    require(
        candidate == attempt["candidate"] and not task["independent_review"],
        "current delivery without a separate review seal required",
    )
    verification.unopposed(db, task["id"])
    verification.confirm(db, root, task["id"], candidate)
    require(
        prior["basis"][role]["actor"] == actor,
        "original independent assessor required",
    )
    require(not any(r["role"] == role for r in applicable(db, task, candidate, prior)), "already assessed")
    support = args["support"]
    criteria = decode(task["criteria"])
    require(
        isinstance(support, dict) and support and support.keys() <= criteria.keys(), "invalid claim scope"
    )
    require(not assurance.evidence(db, task, "partial", role, candidate), "comparison already recorded")
    changes = assurance.compare_delivery(db, root, task, prior, candidate, role, support)
    fields(args["impact"], changes)
    for detail in [*args["impact"].values(), *support.values()]:
        text(detail)
    if support.keys() != criteria.keys():
        require(
            not prior.get("correction") and "overall" not in args, "partial support requires fresh judgment"
        )
        assurance.remember(db, task, "partial", role, actor, candidate, args)
        return {"retained": sorted(support), "round": task["rounds"]}
    text(args.get("overall"))
    assurance.remember(db, task, "applicable", role, actor, candidate, args)
    if len(applicable(db, task, candidate, prior)) == 2:
        db.execute("UPDATE outcome SET state='verified' WHERE id=?", (task["id"],))
    return {"applicable": role, "candidate": candidate, "round": task["rounds"]}


def refinements(rows):
    return [note for r in rows for note in decode(r["evidence"]).get("refinements", [])]


def complete_partial(db, cfg, task, saved, actor, args):
    partial = assurance.evidence(db, task, "partial", args["role"], args["candidate"])
    if not partial:
        return args, {}
    link = decode(partial["body"])
    require(
        saved and saved["candidate"] == link["original"] and partial["actor"] == actor,
        "wrong partial assessment",
    )
    retained = set(link["support"])
    original = saved["basis"][args["role"]]
    require(original["actor"] == actor and original["candidate"] == link["original"], "missing prior support")
    assurance.compare_delivery(db, Path(cfg["coord"]), task, saved, args["candidate"], args["role"], retained)
    fresh = set(decode(task["criteria"])) - retained
    fields(args["cases"], fresh)
    fields(args["scores"], fresh | {"overall"})
    fields(args.get("assurance", {}), (), fresh | {"overall"})
    old = decode(original["evidence"])
    scores = decode(original["scores"])
    combined = dict(args)
    for key, source in (("cases", old["cases"]), ("scores", scores), ("assurance", old["assurance"])):
        combined[key] = args.get(key, {}) | {k: source[k] for k in retained if k in source}
    return combined, {key: original["origins"][key] for key in retained}


def assess(db, cfg, task, attempt, actor, args):
    fields(
        args,
        {"role", "scores", "cases", "objections", "candidate"},
        {"assurance", "refinements"} | ({"examination"} if args.get("role") == "verifier" else set()),
    )
    role = args["role"]
    require(role in ("reviewer", "verifier"), "independent assessment required")
    participant(db, actor, role)
    require(actor not in {task["owner"], attempt["worker"], cfg["controller"]}, "not independent")
    require(task["state"] == "submitted", "not awaiting assessment")
    require(attempt["candidate"] == args["candidate"], "wrong assessment candidate")
    key = (task["id"], attempt["number"])
    saved = retirement.retained(db, task["id"])
    previous = applicable(db, task, attempt["candidate"], saved)
    require(not (saved and saved.get("correction")), "comparison cannot issue a judgment")
    spent = bool(judgments(db, *key))
    require(spent or task["rounds"] < continuity.allowance(db, task["id"]), "assessment limit exhausted")
    require(all(r["role"] != role and r["actor"] != actor for r in previous), "duplicate assessment")
    landing.check(db, cfg, task, "assess", args)
    criteria = decode(task["criteria"])
    # Resolve the complete vector for this decision only. Persist just the
    # new observations and a link back to the earlier author's evidence.
    fresh = args
    args, retained = complete_partial(db, cfg, task, saved, actor, args)
    scores = args["scores"]
    fields(scores, {"overall", *criteria})
    values = [integer(value, 0, 10) for value in scores.values()]
    fields(args["cases"], criteria)
    verification.confirm(db, Path(cfg["coord"]), task["id"], attempt["candidate"])
    if role == "verifier":
        verification.rollup(db, task, actor, args)
    proof = True
    for case, expected in criteria.items():
        observation = args["cases"][case]
        fields(observation, {"actual", "reference"})
        text(observation["reference"])
        if text(observation["actual"]) != expected:
            require(scores[case] != 10, "perfect score contradicts case evidence")
            proof = False
    require(isinstance(args["objections"], list), "objections must be a list")
    objections = [text(reason) for reason in args["objections"]]
    proof = proof and not objections
    passed = proof and min(values) >= cfg["limits"]["threshold"]
    notes = args.get("refinements", [])
    require(isinstance(notes, list), "refinements must be a list")
    notes = [text(note) for note in notes]
    require(
        scores["overall"] != 10 or (passed and min(values) == 10 and not notes),
        "perfect score contradicts evidence",
    )
    perfect = {k for k, score in scores.items() if score == 10}
    assurance = args.get("assurance", {})
    fields(assurance, perfect)
    for claim in assurance.values():
        fields(claim, cfg["scoring"]["top_proof"])
        for citation in claim.values():
            text(citation)
    lower = []
    if saved:
        earlier = saved["scores"][role]
        lower = [k for k in earlier if scores[k] < earlier[k]]
        passed = passed and not lower
    evidence = encode(
        {
            "cases": fresh["cases"],
            "objections": objections,
            "refinements": notes,
            "assurance": fresh.get("assurance", {}),
            "lower": lower,
            "retained": retained,
        }
    )
    db.execute(
        "INSERT INTO assessment VALUES (?,?,?,?,?,?,?,?)",
        (*key, role, actor, attempt["candidate"], encode(fresh["scores"]), evidence, passed),
    )
    rounds = task["rounds"] + int(not spent)
    if passed and role == "verifier":
        retirement.verified(db, task["id"], attempt["number"])
    if not passed:
        state = "exhausted" if rounds >= continuity.allowance(db, task["id"]) else "rework"
        if rounds - (saved["rounds"] if saved else 0) >= 2:
            db.execute(
                "INSERT OR IGNORE INTO challenge(task,number,reason) VALUES(?,?,'repeated adverse assessment')",
                key,
            )
    else:
        state = "verified" if previous else "submitted"
    db.execute("UPDATE outcome SET state=?,rounds=? WHERE id=?", (state, rounds, task["id"]))
    result = {"state": state, "round": rounds, "passed": passed}
    if lower:
        result["lower"] = lower
    if state == "verified":
        gaps = refinements(previous) + notes
        if gaps:
            result.update(refinements=gaps, improvement_available=capacity(db, cfg, task, rounds))
    return result


def assign(db, cfg, task, args):
    fields(
        args,
        {"worker", "observation", "grant", "resource", "mode", "memory"},
        {"available", "reserve", "inputs"},
    )
    require(task["state"] in {"ready", "stopped", "rework"}, "assignment unavailable")
    saved = retirement.retained(db, task["id"])
    correction = saved and saved.get("correction")
    if correction:
        require(
            task["current"] == saved["number"]
            and args["worker"] == correction["worker"]
            and args["grant"] == correction["grant"],
            "wrong or consumed correction grant",
        )
    else:
        require(task["rounds"] < continuity.allowance(db, task["id"]), "assessment limit exhausted")
    require(not continuity.stalled(db, task["id"]), "strategy check required")
    require(args["mode"] == "native", "writer containment unavailable")
    worker = participant(db, name(args["worker"]), "worker")
    placement(cfg, worker["route"], worker["id"], args["observation"])
    memory = integer(args["memory"])
    if "memory_floor" in cfg["limits"]:
        reserved = db.execute("SELECT coalesce(sum(memory),0) FROM attempt WHERE live").fetchone()[0]
        require(
            "available" in args
            and integer(args["available"])
            >= memory + (reserved if memory else 0) + cfg["limits"]["memory_floor"],
            "insufficient observed memory",
        )
    prior = db.execute(
        "SELECT source FROM decision WHERE task=? AND number=? AND action='keep-pass'",
        (task["id"], task["current"]),
    ).fetchone()
    number = (int(prior[0]) if prior else task["current"]) + 1
    if saved and not correction:
        require(verification.has_capacity(db, cfg, task), "verification exhausted")
    require(
        not db.execute(
            "SELECT 1 FROM reservation WHERE task=? AND consumed IS NULL", (task["id"],)
        ).fetchone(),
        "unreconciled reservation",
    )
    db.execute("UPDATE OR IGNORE owned SET lifetime='old' WHERE task=? AND lifetime='result'", (task["id"],))
    db.execute("DELETE FROM owned WHERE task=? AND lifetime='result'", (task["id"],))
    db.execute("DELETE FROM clearance WHERE task=?", (task["id"],))
    db.execute(
        """INSERT INTO attempt(task,number,worker,grant_ref,resource,memory)
                  VALUES (?,?,?,?,?,?)""",
        (task["id"], number, worker["id"], text(args["grant"]), name(args["resource"]).casefold(), memory),
    )
    resources.reserve(db, cfg, task["id"], number, args)
    db.execute("UPDATE outcome SET state='active', current=? WHERE id=?", (number, task["id"]))
    return {"state": "active", "attempt": number, "worker": worker["id"], "mode": "native"}


def compare_review(previous, current):
    require(current["overall"] >= previous["overall"], "lower independent overall score")
    for key, score in previous["dimensions"].items():
        if score is not None:
            value = current["dimensions"].get(key)
            require(value is not None and value >= score, "lower or missing independent dimension")


def live_basis(db, cfg, task, prior, candidate, rows):
    """Resolve original observations for the current decision without adding assessment rows.

    One origin per role and claim suffices. Every step compares the full
    dependency boundary, so an intervening change ends that lineage.
    """
    result = {}
    for row in rows:
        if not row["passed"]:
            continue
        role = row["role"]
        participant(db, row["actor"], role)
        if row["number"] != task["current"]:
            assurance.compare_delivery(db, Path(cfg["coord"]), task, prior, candidate, role)
            result[role] = dict(row, number=task["current"], candidate=candidate)
            continue
        if "origins" in row.keys():
            result[role] = row
            continue
        recorded = decode(row["evidence"])
        vector = decode(row["scores"])
        origins = {k: candidate for k in vector}
        if recorded.get("retained"):
            resolved, retained = complete_partial(
                db,
                cfg,
                task,
                prior,
                row["actor"],
                dict(recorded, role=role, scores=vector, candidate=candidate),
            )
            require(retained == recorded["retained"], "missing claim basis")
            origins.update(retained)
            vector = resolved["scores"]
            recorded.update(cases=resolved["cases"], assurance=resolved["assurance"])
        recorded.pop("retained", None)
        result[role] = dict(row, origins=origins, scores=encode(vector), evidence=encode(recorded))
    return result


def validated_pass(db, task, saved):
    basis = dict(task, current=saved["number"])
    return not assurance.pending(db, basis, saved["candidate"])


def recover_delivery(db, cfg, task, saved):
    """End the grant independently of the correction's outcome."""
    key = task["id"]
    if not saved or not validated_pass(db, task, saved):
        retirement.forget_pass(db, key, restore_fallback=True)
        return
    root = Path(cfg["coord"])
    number, candidate = saved["number"], saved["candidate"]
    retirement.confirm_pass(cfg, saved)
    resources.confirm_inputs(db, root, key, number)
    resources.payload(db, root, key, number, candidate)
    applicable(db, dict(task, current=number), candidate, saved)
    for filename in saved["proofs"]:
        resources.read_content(root, filename, candidate)
    retirement.end_correction(db, key, saved)


def select_delivery(db, cfg, task, attempt, action, args, pins):
    key, current = task["id"], task["current"]
    root = Path(cfg["coord"])
    prior = retirement.retained(db, key)
    fallback = retirement.retained(db, key, fallback=True)
    keep = action == "keep-pass"
    bounded = action == "correct"
    improve = action in ("improve", "correct")
    if keep:
        require(
            prior and task["state"] in {"stopped", "rework", "submitted", "verified", "exhausted"},
            "no releasable pass",
        )
        if fallback and args.get("candidate") == fallback["candidate"]:
            require(not validated_pass(db, task, prior), "stronger validated delivery available")
            prior = fallback
        number, candidate = prior["number"], prior["candidate"]
    else:
        require(task["state"] == "verified", "verified required")
        number, candidate = current, attempt["candidate"]
    required = {"source", "candidate"}
    if task["independent_review"]:
        required.add("review")
    if improve:
        required.add("finding")
    if bounded:
        required.update({"paths", "worker", "grant"})
    fields(args, required, {"stop_reason"} if action == "accept" else ())
    source = text(args["source"])
    require(args["candidate"] == candidate, "wrong decision candidate")
    selected = dict(task, current=number)
    if not bounded:
        assurance.validate(db, selected, candidate)
    if keep:
        retirement.confirm_pass(cfg, prior)
    landing.check(db, cfg, selected, "keep-pass" if keep else "accept", args)
    resources.confirm_inputs(db, root, key, number)
    payload = resources.payload(db, root, key, number, candidate)
    rows = applicable(db, selected, candidate, prior)
    basis = live_basis(db, cfg, selected, prior, candidate, rows)
    scores = {role: decode(entry["scores"]) for role, entry in basis.items()}
    for vector in scores.values():
        fields(vector, {"overall", *decode(task["criteria"])})
    floor = cfg["limits"]["threshold"]
    require(
        set(scores) == {"reviewer", "verifier"}
        and all(min(vector.values()) >= floor for vector in scores.values()),
        "missing independent assessment",
    )
    if not keep:
        verification.confirm(db, root, key, candidate)
    if bounded:
        require(
            not task["independent_review"] and not (prior and prior.get("correction")),
            "exact review or repeated correction requires ordinary assessment",
        )
        if prior:
            retirement.confirm_pass(cfg, prior)
            resources.confirm_inputs(db, root, key, prior["number"])
            resources.payload(db, root, key, prior["number"], prior["candidate"])
        participant(db, name(args["worker"]), "worker")
        text(args["grant"])
        text(args["finding"])
        require(resources.available(db, key), "resource allocation exhausted")
        proposal = landing.lookup(db, "proposal", key)
        if proposal:
            require(args["worker"] == decode(proposal["spec"])["maintainer"], "wrong maintainer")
        assurance.correction_scope(db, root, task, payload, args["paths"])
    elif improve:
        require(capacity(db, cfg, task, task["rounds"]), "no improvement allowance")
        text(args["finding"])
    if action == "accept" and refinements(rows) and capacity(db, cfg, task, task["rounds"]):
        require("stop_reason" in args, "address refinements or explain the stop")
        source = encode({"source": source, "stop_reason": text(args["stop_reason"])})
    independent = None
    if task["independent_review"]:
        if keep:
            require(args["review"] == prior["review"], "wrong retained review")
        independent = retirement.require_review(
            db, root, selected, candidate, args["review"], floor, cfg["scoring"], consume=not improve
        )
        if prior:
            compare_review(prior["independent"], independent)
    if keep:
        # The first rollup was checked before parking. Never restore the rival's
        # counters, examination tickets or observations onto that delivery.
        for filename in prior["proofs"]:
            resources.read_content(root, filename, candidate)
        verification.expire(db, key)
        for criterion in verification.checks(db, key):
            retirement.release(db, key, "failed-code/" + criterion)
        db.execute("UPDATE verification SET failure=NULL,strategy=NULL WHERE task=?", (key,))
        db.execute("UPDATE outcome SET reserved_check=0 WHERE id=?", (key,))
        retirement.release(db, key, "result")
        selected_lifetime = "fallback" if prior is fallback else "passing"
        db.execute("UPDATE owned SET lifetime='result' WHERE task=? AND lifetime=?", (key, selected_lifetime))
        db.execute(
            "INSERT INTO decision VALUES(?,?,'keep-pass',?,?)", (key, number, task["owner"], str(current))
        )
    if bounded and prior:
        retirement.move_fallback(db, key)
    elif prior:
        retirement.forget_pass(db, key)
        retirement.verified(db, key, number, discard_through=current)
    if improve:
        retirement.protect_pass(db, cfg, key, number, pins)
        proofs = sorted({r["artifact"] for r in verification.checks(db, key).values()})
        for filename in proofs:
            retirement.own(db, root, key, "passing-proof", filename)
        db.execute("UPDATE owned SET lifetime='passing' WHERE task=? AND lifetime='result'", (key,))
        saved = encode(
            dict(
                candidate=candidate,
                scores=scores,
                basis=basis,
                rounds=task["rounds"],
                finding=args["finding"],
                source=source,
                proofs=proofs,
                pins=pins,
                independent=independent,
                review=args.get("review"),
                correction={k: args[k] for k in ("paths", "grant", "worker")} if bounded else None,
            )
        )
        db.execute("INSERT INTO decision VALUES(?,?,'improve',?,?)", (key, number, task["owner"], saved))
        state = "rework"
    else:
        if not keep:
            verification.accepted(db, key, root, candidate)
        retirement.approve(db, key, number, candidate, rows)
        db.execute("INSERT INTO decision VALUES(?,?,'accept',?,?)", (key, number, task["owner"], source))
        state = "accepted"
    db.execute("UPDATE outcome SET current=?,state=? WHERE id=?", (number, state, key))
    return {"state": state, "attempt": number, "candidate": candidate}


def transition(db, cfg, action, actor, task_id, number, args, pins):
    controller = actor == cfg["controller"]
    if action in {"enroll", "refresh"}:
        require(controller, "only the controller enrolls participants")
        fields(args, {"subject", "route", "observation"})
        subject = name(args["subject"])
        require(subject != actor, "controller cannot join another role")
        role = placement(cfg, args["route"], subject, args["observation"])
        stamp = encode(cfg["routes"][args["route"]])
        source = args["observation"]["source"]
        if action == "refresh":
            updated = db.execute(
                "UPDATE participant SET selected=?, source=? WHERE id=? AND route=? AND role=? AND source!=?",
                (stamp, source, subject, args["route"], role, source),
            )
            require(updated.rowcount == 1, "fresh placement for same role required")
        else:
            db.execute(
                "INSERT INTO participant VALUES (?,?,?,?,?)", (subject, args["route"], role, source, stamp)
            )
        return {"enrolled": subject, "role": role}
    if action == "cleanup":
        fields(args, set())
        require(controller and number == 0, "controller required")
        return {}
    if action == "open":
        require(controller and number == 0, "only the controller opens new outcomes")
        fields(args, {"owner", "criteria", "authority", "responsibilities"}, {"cycle", "independent_review"})
        independent_review = args.get("independent_review", False)
        require(type(independent_review) is bool, "review requirement must be boolean")
        cycle = db.execute("SELECT closed FROM sequence").fetchone()[0]
        require(integer(args.get("cycle", 0)) == cycle, "expired open, check next_generation")
        participant(db, name(args["owner"]), "coordinator")
        criteria = continuity.expectations(args["criteria"])
        brief = assurance.responsibilities(args["criteria"], args["responsibilities"])
        source = text(args["authority"])
        db.execute(
            "INSERT INTO outcome(id,owner,criteria,responsibilities,authority,round_cap) VALUES (?,?,?,?,?,?)",
            (task_id, args["owner"], criteria, brief, source, cfg["limits"]["rounds"]),
        )
        db.execute("INSERT INTO criteria_history VALUES(?,0,?,?,NULL,NULL)", (task_id, criteria, source))
        db.execute("INSERT INTO label VALUES(?,?,?)", (task_id, task_id, args["authority"]))
        db.execute(
            "UPDATE outcome SET independent_review=?, cycle=?, verification_cap=? WHERE id=?",
            (independent_review, cycle, cfg["limits"].get("verification_rounds", 3), task_id),
        )
        return {"state": "ready", "attempt": 0}

    task = db.execute("SELECT * FROM outcome WHERE id=?", (task_id,)).fetchone()
    require(task, "unknown outcome or retired")
    require(task["current"] == number, "superseded attempt")
    owner = actor == task["owner"]
    state = task["state"]
    require(state != "retired" or (task["blocked"] and action == "resolve"), "outcome retired")
    # Administrative and cessation receipts can be needed while execution is paused.
    # All work, including ordinary monitoring and wake-up, uses one prerequisite gate.
    if action == "abandon-assessment":
        fields(args, {"reason", "candidate", "examination"})
        verification.require_examination(task, actor, args)
        require(
            text(args["reason"])
            and db.execute(
                "SELECT 1 FROM attempt WHERE task=? AND number=? AND candidate=?",
                (task_id, number, args["candidate"]),
            ).fetchone(),
            "wrong active examination",
        )
        db.execute("UPDATE outcome SET examiner=NULL WHERE id=?", (task_id,))
        return {"abandoned": True}
    if action in {"release-group", "abandon-check"}:
        return verification.act(
            db, cfg, task, actor, action, args, lambda who, role: participant(db, who, role)
        )
    if action not in {"hold", "interrupt", "stopped", "failed", "settle", "withdraw-land", "observe-landing"}:
        require(not verification.suspended(db, task["owner"]), "coordinator workload suspended")
    if action in landing.ADMIN and action not in {"sync-target", "refresh-preview"}:
        return landing.execute(db, cfg, task, action, actor, args)
    if action in continuity.ADMINISTRATION:
        return continuity.govern(db, cfg, task, action, actor, args)
    if action in {"hold", "resume"}:
        require(controller, "controller decision required")
        fields(args, {"hold", "source"})
        hold = name(args["hold"])
        require(
            (action == "hold" and not task["hold"]) or (action == "resume" and task["hold"] == hold),
            "hold mismatch",
        )
        db.execute("INSERT INTO hold_event VALUES (?,?,?,?)", (task_id, hold, action, text(args["source"])))
        db.execute("UPDATE outcome SET hold=? WHERE id=?", (hold if action == "hold" else None, task_id))
        return {"state": state, "hold": hold if action == "hold" else None}
    require(not task["hold"] or action in {"interrupt", "stopped"}, "outcome held")
    if action not in {"interrupt", "stopped"}:
        require(not task["blocked"] or action in {"sync-target", "refresh-preview"}, "outcome invalidated")
        require(not continuity.unsettled(db, task_id), "dependency pending")
        participant(db, task["owner"], "coordinator")
    if action in verification.ACTIONS:
        protected = retirement.retained(db, task_id)
        if protected and protected.get("correction"):
            require(
                action in {"investigate", "resolve-finding", "suspend", "compare-check"},
                "bounded correction only",
            )
        return verification.act(
            db, cfg, task, actor, action, args, lambda who, role: participant(db, who, role)
        )
    if action in {
        "accept",
        "correct",
        "improve",
        "keep-pass",
        "authorize-land",
        "land",
        "integrate",
        "retire",
        "refresh-preview",
    }:
        verification.unopposed(db, task_id)
    if action in continuity.ACTIONS:
        return continuity.govern(db, cfg, task, action, actor, args)
    if action in landing.ACTIONS or action in landing.ADMIN:
        if action in {"authorize-land", "land", "check-landed"}:
            resources.confirm_inputs(db, Path(cfg["coord"]), task_id, number)
        return landing.execute(db, cfg, task, action, actor, args)
    if action == "retire":
        continuity.require_clear_inbox(db, task_id)
        require(not continuity.stalled(db, task_id), "strategy check required")
    if action == "scratch":
        require((controller or owner) and state in ("active", "submitted"), "active work required")
        require(state == "active" or args.get("lifetime") != "failure", "failure history is closed")
        return retirement.scratch(db, Path(cfg["coord"]), task_id, args)
    if action == "assign":
        require(owner, "coordinator required")
        landing.check(db, cfg, task, action, args)
        saved = retirement.retained(db, task_id)
        if saved:
            retirement.confirm_pass(cfg, saved)
            fallback = retirement.retained(db, task_id, fallback=True)
            if fallback:
                retirement.confirm_pass(cfg, fallback)
        if not (saved and saved.get("correction")):
            verification.expire(db, task_id)
        return assign(db, cfg, task, args)

    attempt = db.execute("SELECT * FROM attempt WHERE task=? AND number=?", (task_id, number)).fetchone()
    require(attempt, "no active attempt")
    root = Path(cfg["coord"])
    output = {}
    if action == "correct":
        require(controller, "controller decision required")
        return select_delivery(db, cfg, task, attempt, action, args, pins)
    if action == "compare-assessment":
        return compare_assessment(db, root, task, attempt, actor, args)
    if action == "reassess":
        fields(args, {"candidate", "source", "reason"})
        require(
            controller and state in {"submitted", "verified", "accepted", "rework", "stopped"},
            "controller and inactive writer required",
        )
        prior = retirement.retained(db, task_id)
        active = attempt["candidate"] or (prior and prior["candidate"])
        require(args["candidate"] and args["candidate"] == active, "wrong candidate")
        failed = any(
            gap.endswith(" failed")
            for gap in assurance.pending(db, task, active, integration=state == "accepted")
        )
        require(
            (not prior and failed) or (prior and prior.get("correction")),
            "failed validation or invalid correction required",
        )
        if landing.lookup(db, "proposal", task_id):
            snapshot = landing.lookup(db, "snapshot", task_id, number)
            require(not snapshot or not snapshot["permit"], "reconcile the Git delivery first")
            landing.require_reconciled(db, cfg, task)
        verification.unopposed(db, task_id)
        verification.expire(db, task_id)
        recover_delivery(db, cfg, task, prior)
        db.execute("DELETE FROM clearance WHERE task=?", (task_id,))
        reason = encode({k: text(args[k]) for k in ("source", "reason")})
        db.execute("INSERT INTO decision VALUES(?,?,'reassess',?,?)", (task_id, number, actor, reason))
        after = "exhausted" if task["rounds"] >= continuity.allowance(db, task_id) else "rework"
        db.execute("UPDATE outcome SET state=? WHERE id=?", (after, task_id))
        return {"state": after, "round": task["rounds"]}
    if action == "confirm-readiness":
        return assurance.coverage(db, task, actor, args)
    if action == "validation":
        resources.confirm_inputs(db, root, task_id, number)
        return assurance.record(db, task, attempt, actor, args, lambda who, role: participant(db, who, role))
    if action in {"improve", "keep-pass", "accept"}:
        require(owner, "wrong decision owner")
        return select_delivery(db, cfg, task, attempt, action, args, pins)
    if action in {"submit", "failed"}:
        require(isinstance(args, dict) and "grant" in args, "grant required")
        require(actor == attempt["worker"] and args["grant"] == attempt["grant_ref"], "wrong grant or worker")
        require(state == "active", "attempt not active")
        if action == "failed":
            fields(
                args,
                {"grant", "source", "disposition"},
                {"primary", "reporter", "observed", "charges", "total"},
            )
            require(args["disposition"] in {"failed", "cancelled", "truncated"}, "unknown termination")
            resources.finish(db, task_id, number, args["disposition"], args)
            continuity.check_failures(db, task_id, number)
            db.execute("UPDATE attempt SET live=0 WHERE task=? AND number=?", (task_id, number))
            db.execute("UPDATE outcome SET state='rework' WHERE id=?", (task_id,))
            return {"state": "rework", "attempt": number}
        fields(
            args, {"candidate", "source", "grant", "payload", "readiness"}, {"charges", "observed", "total"}
        )
        assurance.ready(db, task, actor, args)
        verification.confirm(db, root, task_id, args["candidate"])
        landing.check(db, cfg, task, action, args)
        resources.confirm_inputs(db, root, task_id, number)
        resources.finish(db, task_id, number, "submitted", args)
        candidate = text(args["candidate"])
        saved = retirement.retained(db, task_id)
        require(not saved or candidate != saved["candidate"], "improvement requires a separate revision")
        if saved and saved.get("correction"):
            original = resources.payload(db, root, task_id, saved["number"], saved["candidate"])
            changed = assurance.compare(db, root, task, original, args["payload"], decode(task["criteria"]))
            require(changed == set(saved["correction"]["paths"]), "correction exceeds grant")
        require(re.fullmatch("[0-9a-f]{64}", candidate), "candidate digest required")
        source = text(args["source"])
        if landing.lookup(db, "snapshot", task_id, number):
            output["artifact"] = retirement.prepare_result(
                db, root, task_id, number, candidate, args["payload"]
            )
        else:
            output["artifact"] = resources.retain_content(db, root, candidate, args["payload"])
        retirement.own(db, root, task_id, "result", output["artifact"])
        db.execute(
            "UPDATE attempt SET candidate=?,result_ref=?,artifact=?,live=0 WHERE task=? AND number=?",
            (candidate, source, output["artifact"], task_id, number),
        )
        if verification.checks(db, task_id):
            retirement.verified(db, task_id, number)
        state = "submitted"
    elif action == "begin-assessment":
        participant(db, actor, "verifier")
        saved = retirement.retained(db, task_id)
        require(not (saved and saved.get("correction")), "comparison cannot start an examination")
        require(
            not assurance.evidence(db, task, "applicable", "verifier", attempt["candidate"]),
            "already assessed",
        )
        landing.check(db, cfg, task, "assess", args)
        return verification.begin(db, cfg, task, actor, attempt, args)
    elif action == "assess":
        require(state == "submitted", "not awaiting assessment")
        resources.confirm_inputs(db, root, task_id, number)
        resources.payload(db, root, task_id, number, attempt["candidate"])
        return assess(db, cfg, task, attempt, actor, args)
    else:
        decisions = {
            "interrupt": (owner or controller, "active", "stopping"),
            "stopped": (owner or controller, "stopping", "stopped"),
            "integrate": (controller, "accepted", "integrated"),
            "retire": (controller, "integrated", "retired"),
        }
        require(action in decisions, "unknown transition")
        allowed, before, after = decisions[action]
        require(allowed, "wrong decision owner")
        require(state == before, f"{before} required")
        if action in {"interrupt", "stopped"}:
            fields(
                args,
                {"source"},
                {"charges", "observed", "primary", "reporter"} if action == "stopped" else (),
            )
            if action == "stopped":
                resources.finish(db, task_id, number, "stopped", args)
                db.execute(
                    "UPDATE attempt SET live=0,stop_ref=? WHERE task=? AND number=?",
                    (text(args["source"]), task_id, number),
                )
        else:
            fields(args, {"source", "candidate"})
            require(args["candidate"] == attempt["candidate"], "wrong decision candidate")
            assurance.validate(db, task, attempt["candidate"], integration=True)
            landing.check(db, cfg, task, action, args)
            resources.confirm_inputs(db, root, task_id, number)
            payload = resources.payload(db, root, task_id, number, args["candidate"])
            if action == "integrate":
                output["payload"] = payload
        db.execute(
            "INSERT INTO decision VALUES (?,?,?,?,?)", (task_id, number, action, actor, text(args["source"]))
        )
        state = after
    db.execute("UPDATE outcome SET state=? WHERE id=?", (state, task_id))
    if action == "integrate":
        continuity.publish(db, task_id)
    return {"state": state, "attempt": number, **output}


def execute(coord, action, request):
    try:
        return execute_once(coord, action, request, None)
    except retirement.PinRequired as intent:
        # Persist the rollback record first. Re-run all authority, budget and
        # candidate checks under the new SQLite lock before touching Git.
        with transaction(coord, epoch=request.get("epoch", 0)) as (db, run, cfg):
            retirement.queue_pins(db, intent.pins)
        return execute_once(coord, action, request, intent.pins)


def execute_once(coord, action, request, pins):
    if action == "recover":
        with transaction(coord, readonly=True) as (db, run, cfg):
            return recover(db, run, cfg, request)
    if action == "status":
        fields(request, ())
        with transaction(coord, readonly=True) as (db, run, cfg):
            return status(db, run, cfg)
    required = {"actor", "run", "revision", "args"}
    if action not in {"enroll", "refresh"} and action not in continuity.CONTROLS:
        required.update({"task", "attempt"})
    fields(request, required, {"operation", "epoch", "cycle"})
    require(isinstance(request["args"], dict), "expected arguments")
    operation = name(request["operation"]) if "operation" in request else None
    fingerprint = digest(encode([action, request]).encode())
    actor = name(request["actor"])
    task = name(request.get("task", "placement"))
    number = integer(request.get("attempt", 0))
    with ExitStack() as guards, transaction(coord, epoch=request.get("epoch", 0)) as (db, run, cfg):
        if db.execute("SELECT 1 FROM pending_write").fetchone():
            retirement.finish_writes(db, Path(coord))
            from . import migration

            migration.guard(db, request.get("epoch", 0), True)
            require(
                db.execute("SELECT revision FROM run").fetchone()[0] == run["revision"],
                "configuration changed",
            )
        if operation:
            earlier = db.execute("SELECT * FROM effect WHERE id=?", (operation,)).fetchone()
            if earlier:
                require(earlier["request_hash"] == fingerprint, "operation identity conflict")
                # Return a receipt only. A replay never emits a new payload, permit or wake-up.
                return {"replayed": operation, "receipt": decode(earlier["receipt"])}
        require(
            request["run"] == run["id"] and request["revision"] == run["revision"], "wrong run or revision"
        )
        if action not in {"open", "enroll", "refresh", "cleanup"}:
            subject = request["args"].get("task") if action in continuity.CONTROLS else task
            if subject:
                current = db.execute("SELECT cycle FROM outcome WHERE id=?", (subject,)).fetchone()
                if current:
                    require(integer(request.get("cycle", 0)) == current[0], "expired task cycle")
        db.execute("SAVEPOINT operation")
        try:
            if action in continuity.CONTROLS:
                result = continuity.control(db, cfg, run["revision"], action, actor, request["args"])
            else:
                result = transition(db, cfg, action, actor, task, number, request["args"], pins)
            guard = (
                landing.protect_publication(db, cfg, task, number, guards)
                if action in landing.PUBLICATIONS
                else None
            )
            if action == "configure":
                verification.limits(db, result["config"])
            if action == "retire":
                verification.expire(db, task, final=True)
                retirement.release_refs(db, Path(coord), task, number, closing=True)
                retirement.close(db, task, number)
            if action in {"retire", "accept", "submit", "finish-check", "resolve-finding"} or (
                action == "assess" and request["args"]["role"] == "verifier" and result["passed"]
            ):
                retirement.expire_view(db, Path(coord), run["id"])
            if operation and action not in {"retire", "cleanup"}:
                receipt = {
                    k: result[k]
                    for k in (
                        "version",
                        "revision",
                        "attempt",
                        "examination",
                        "state",
                        "round",
                        "actionable",
                        "hold",
                        "stop_required",
                        "candidate",
                        "landed",
                        "verified",
                        "withdrawn",
                        "authorized",
                        "acknowledged",
                        "reconciled",
                        "settled",
                        "owner",
                        "generation",
                        "passed",
                        "round_limit",
                        "topic",
                        "serial",
                    )
                    if k in result
                }
                db.execute(
                    "INSERT INTO effect VALUES(?,?,?,?,?,?,?)",
                    (
                        operation,
                        fingerprint,
                        action,
                        request["args"].get("task", task) if action in continuity.CONTROLS else task,
                        actor,
                        number,
                        encode(receipt),
                    ),
                )
            require(guard is None or guard.poll() is None, "lost Git publication guard")
        except (Refused, sqlite3.IntegrityError) as error:
            db.execute("ROLLBACK TO operation")
            reason = str(error)
            if isinstance(error, landing.Drift):
                landing.record_drift(db, task, number, error, fingerprint)
            db.execute(
                """INSERT INTO refusal(task, number, action, actor, request_hash, reason)
                          SELECT ?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM outcome WHERE id=? AND state!='retired') OR ?='placement'""",
                (task, number, action, actor, fingerprint, reason, task, task),
            )
        else:
            if retirement.pending(db) or db.execute("SELECT 1 FROM pending_write").fetchone():
                problems = retirement.drain(db, Path(coord), guards)
                if problems:
                    result["cleanup_pending"] = problems
            return result
    raise Refused(reason)
