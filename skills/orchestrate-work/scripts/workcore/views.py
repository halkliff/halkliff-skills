"""Read-only status projections from current controller records, with no delivery side effects."""

from pathlib import Path
import os
import secrets

from . import assurance, continuity, git_port, knowledge, landing, resources, retirement, verification
from .custody import result_file
from .settings import checkout, decode, digest, encode, fields, name, require
from .store import transaction

ACTIONS = {"catch-up", "recall", "dashboard", "dashboard-check"}


def verified(db, cfg, row):
    task, number, candidate = row["id"], row["current"], row["candidate"]
    if not candidate:
        return None, "missing integration identity"
    try:
        root = Path(cfg["coord"])
        resources.confirm_inputs(db, root, task, number)
        resources.payload(db, root, task, number, candidate)
        decision = db.execute(
            "SELECT source FROM decision WHERE task=? AND number=? AND action='integrate'", (task, number)
        ).fetchone()
        require(decision, "missing integration decision")
        landing.approvals(db, dict(task=task, number=number, candidate=candidate))
        proof = landing.lookup(db, "snapshot", task, number)
        if proof:
            payload = decode(proof["proof"])
            spec = payload["spec"]
            require(
                proof["candidate"] == candidate and proof["observed"] and proof["results"],
                "unverified landing",
            )
            landing.require_tip(git_port.Repository(cfg, spec["repo"]), spec, payload, candidate)
        return dict(candidate=candidate, receipt=decision[0], artifact=row["artifact"]), None
    except (ValueError, OSError) as exc:
        return None, str(exc)


def blockers(db, row, flags):
    gaps = []
    key = row["id"]
    if row["state"] in ("submitted", "verified", "accepted"):
        gaps.extend(assurance.pending(db, row, row["candidate"], integration=row["state"] == "accepted"))
    if verification.suspended(db, row["owner"]):
        gaps.append("coordinator workload suspended")
    if any(r["failure"] for r in verification.checks(db, key).values()):
        gaps.append("verification failure")
    if db.execute("SELECT 1 FROM finding WHERE task=?", (key,)).fetchone():
        gaps.append("unresolved material finding")
    if row["hold"]:
        gaps.append("held")
    if row["blocked"]:
        gaps.append("invalidated")
    if continuity.stalled(db, key):
        gaps.append("independent strategy review due")
    if row["rounds"] >= continuity.allowance(db, key) and row["state"] in (
        "rework",
        "ready",
        "stopped",
        "exhausted",
    ):
        gaps.append("assessment limit exhausted")
    if row["state"] in ("rework", "stopped", "ready", "exhausted") and not resources.available(db, key):
        if db.execute("SELECT 1 FROM reservation WHERE task=? AND consumed IS NULL", (key,)).fetchone():
            gaps.append("resource accounting pending")
        else:
            gaps.append("resource allocation exhausted")
    if any(flag["kind"] == "author" for flag in flags):
        gaps.append("author decision pending")
    if db.execute("SELECT 1 FROM notice WHERE task=? AND pending", (key,)).fetchone():
        gaps.append("pending notice")
    if db.execute("SELECT 1 FROM delivery WHERE task=? AND ack IS NULL", (key,)).fetchone():
        gaps.append("unacknowledged notice")
    return gaps


def longest(rows):
    pending = {key: set(row["requires"]) for key, row in rows.items()}
    dependents: dict[str, list[str]] = {key: [] for key in rows}
    for key, parents in pending.items():
        for parent in parents:
            dependents[parent].append(key)
    chain: dict[str, list[str]] = {}
    ready = sorted(k for k, v in pending.items() if not v)
    while ready:
        k = ready.pop()
        row = rows[k]
        upstream: list[str] = max((chain[p] for p in row["requires"]), key=lambda p: (len(p), p), default=[])
        if upstream:
            row["gaps"].append("upstream proof missing")
            row["evidence"] = None
        resolved = row["evidence"] or (row["state"] == "retired" and not row["gaps"])
        chain[k] = [] if resolved else [*upstream, k]
        for child in dependents[k]:
            pending[child].remove(k)
            if not pending[child]:
                ready.append(child)
    require(len(chain) == len(rows), "cyclic dependency")
    return max(chain.values(), key=lambda p: (len(p), p), default=[])


def custody(db):
    facts = resources.accounting(db)
    pending = [
        dict(x)
        for x in db.execute("SELECT task,number,resource,worker FROM attempt WHERE live ORDER BY task,number")
    ]
    return {
        "reservations": pending,
        "pools": [
            {"id": a["id"], "remaining": a["remaining"], "unit": a["unit"]} for a in facts["allocations"]
        ],
        "unsettled": [[r["task"], r["number"]] for r in facts["charges"] if r["consumed"] is None],
    }


def project(db, run, cfg, actor):
    main = actor == cfg["controller"]
    if not main:
        continuity.require_role(db, actor, "coordinator")
    actual = None
    try:
        _, actual = checkout(cfg["checkout"])
    except (ValueError, OSError):
        pass
    rows = {}
    owners: dict[str, dict] = {}
    messages: list[dict] = []
    for row in db.execute("""SELECT o.*,a.candidate,a.artifact,a.worker,a.live,a.resource FROM outcome o
                            LEFT JOIN attempt a ON o.id=a.task AND o.current=a.number ORDER BY o.id"""):
        task, owner, state = row["id"], row["owner"], row["state"]
        own = main or actor == owner
        flags = [
            dict(r)
            for r in db.execute(
                """SELECT kind,detail,source,attempt,generation FROM checkpoint
            WHERE task=? AND resolved IS NULL ORDER BY rowid""",
                (task,),
            )
        ]
        gaps = blockers(db, row, flags)
        if actual != cfg["head"]:
            gaps.append("checkout revision unconfirmed")
        evidence = None
        for check in verification.checks(db, task).values():
            try:
                if check["artifact"]:
                    resources.read_content(Path(cfg["coord"]), check["artifact"], check["candidate"])
                if check["running"]:
                    running = decode(check["running"])
                    resources.read_content(Path(cfg["coord"]), running["artifact"], running["candidate"])
            except (OSError, ValueError):
                gaps.append("missing live verification evidence")
        if row["live"] and state == "stopping":
            gaps.append("stopping process still owns its reservation")
        if state == "integrated":
            if not gaps:
                evidence, missing = verified(db, cfg, row)
                if missing:
                    gaps.append(missing)
        elif state in ("stopped", "rework"):
            gaps.append("unresolved attempt")
        parents = [
            p[0] for p in db.execute("SELECT upstream FROM edge WHERE task=? ORDER BY upstream", (task,))
        ]
        responsible = owner
        if own:
            if "author decision pending" in gaps or "assessment limit exhausted" in gaps:
                responsible = "author"
            elif (
                row["hold"]
                or row["blocked"]
                or state == "accepted"
                or any(gap.startswith("resource ") for gap in gaps)
            ):
                responsible = cfg["controller"]
            elif continuity.stalled(db, task):
                responsible = "independent verifier"
            elif state == "active" and row["live"]:
                responsible = row["worker"]
            elif state == "submitted":
                pending = {"reviewer", "verifier"} - {
                    r[0]
                    for r in db.execute(
                        """SELECT role FROM assessment WHERE task=? AND number=? AND passed
                           UNION SELECT subject FROM evidence
                           WHERE task=? AND number=? AND candidate=? AND kind='applicable'""",
                        (task, row["current"], task, row["current"], row["candidate"]),
                    )
                }
                responsible = " and ".join(sorted(pending)) or owner
        item = dict(
            id=task,
            owner=owner,
            state=state,
            requires=parents,
            gaps=gaps,
            evidence=evidence,
            next=responsible,
        )
        if own:
            saved = retirement.retained(db, task)
            if saved:
                item["passing"] = {
                    "attempt": saved["number"],
                    "candidate": saved["candidate"],
                    "finding": saved["finding"],
                }
                fallback = retirement.retained(db, task, fallback=True)
                if fallback:
                    item["fallback"] = {"attempt": fallback["number"], "candidate": fallback["candidate"]}
                if state == "exhausted" and not (row["blocked"] or row["hold"]):
                    responsible = item["next"] = owner
            end = db.execute(
                "SELECT disposition FROM terminal WHERE task=? AND number=?", (task, row["current"])
            ).fetchone()
            item.update(
                last_disposition=end[0] if end else None,
                attempt=row["current"],
                generation=row["generation"],
                rounds=row["rounds"],
                active=bool(row["live"]),
                limit=continuity.allowance(db, task),
                reservation=row["resource"] if row["live"] else None,
            )
            messages.extend(dict(f, task=task, owner=owner) for f in flags)
        rows[task] = item
    route = longest(rows)
    count = 0
    for item in rows.values():
        if item["evidence"]:
            count += 1
            if item["state"] == "retired":
                item["next"] = None
        if item["state"] == "retired" and not item["gaps"]:
            item["next"] = None
        if "active" not in item:
            item["evidence"] = bool(item["evidence"])
            item["gaps"] = ["evidence pending"] if item["gaps"] else []
        else:
            owner = owners.setdefault(item["owner"], {"live": 0, "outstanding": []})
            owner["live"] += int(item["active"])
            if item["next"] is not None:
                owner["outstanding"].append(item["id"])
    return dict(
        run=run["id"],
        revision=run["revision"],
        pinned_head=cfg["head"],
        observed_head=actual,
        audience=actor,
        progress={"demonstrated": count, "total": len(rows)},
        longest_unproved_path=route,
        outcomes=list(rows.values()),
        owners=owners,
        custody=custody(db) if main else None,
        flags=messages,
        forecast=None,
        forecast_reason="No verified duration model.",
        visibility="Controller" if main else "Team status. Other teams' private evidence is withheld.",
    )


def existing(root, filename, prefix):
    if not os.path.lexists(root / filename):
        return None
    with result_file(root, filename, create=False) as stream:
        payload = stream.read(8_388_609)
        require(len(payload) <= 8_388_608, "dashboard too large")
        require(payload.startswith(prefix), "unrecognized dashboard file")
        return digest(payload)


def publish(root, payload, prior, prefix):
    filename = "progress.html"
    require(len(payload) <= 8_388_608, "dashboard too large")
    actual = existing(root, filename, prefix)
    require(actual == prior, "view changed before refresh")
    if actual == digest(payload):
        return
    temp = "progress-" + secrets.token_hex(16) + ".tmp"
    owned = False
    try:
        with result_file(root, temp, create=True) as stream:
            owned = True
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        require(existing(root, filename, prefix) == prior, "view changed during refresh")
        if prior is None:
            os.link(root / temp, root / filename, follow_symlinks=False)
        else:
            os.replace(root / temp, root / filename)
            owned = False
    finally:
        if owned:
            (root / temp).unlink()


def read(coord, action, request):
    fields(request, {"actor", "run", "revision", "args"}, {"epoch"})
    actor = name(request["actor"])
    args = request["args"]
    with transaction(
        coord, readonly=True, epoch=request.get("epoch", 0), publishing=action == "dashboard"
    ) as (db, run, cfg):
        require(
            run["id"] == request["run"] and run["revision"] == request["revision"], "wrong run or revision"
        )
        if action == "recall":
            return knowledge.recall(db, cfg, actor, args)
        fields(args, {"previous"} if action == "dashboard" else ())
        if action != "catch-up":
            require(actor == cfg["controller"], "private dashboard")
        view = project(db, run, cfg, actor)
        if action == "catch-up":
            return view
        from .dashboard import render

        root = Path(cfg["coord"])
        prefix = (
            "<!-- Private progress " + digest(encode([run["id"], cfg["coord"]]).encode()) + " -->\n"
        ).encode()
        epoch = db.execute("SELECT epoch FROM runtime_selection").fetchone()[0]
        marker = f"<!-- Runtime epoch {epoch} -->\n".encode() if epoch else b""
        payload = prefix + marker + render(view)
        filename = "progress.html"
        if action == "dashboard":
            require(
                not db.execute("SELECT 1 FROM pending_removal WHERE filename='progress.html'").fetchone(),
                "dashboard cleanup pending",
            )
            publish(root, payload, args["previous"], prefix)
        current = existing(root, filename, prefix)
        return dict(
            path=str(root / filename),
            snapshot=current,
            current=current == digest(payload),
            expected=digest(payload),
            progress=view["progress"],
        )
