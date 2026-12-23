"""A single independent review in the trusted review controller's private checkout."""

from contextlib import closing
from copy import deepcopy
from graphlib import CycleError, TopologicalSorter
import ntpath
import os
from pathlib import Path, PureWindowsPath
import sqlite3
import stat
import subprocess

from .custody import artifact, protected_root, read_result, result_file, retain
from .settings import (
    DEFAULT_SCORING,
    checkout,
    decode,
    digest,
    directory,
    encode,
    fields,
    integer,
    name,
    require,
    text,
    scoring,
)

ACTIONS = (
    "open",
    "packet",
    "freeze",
    "compare",
    "adjudicate",
    "checkpoint",
    "report",
    "deliver",
    "scratch",
    "status",
)


def citations(values):
    require(isinstance(values, list), "expected a list of references")
    return [text(v) for v in values]


def identity(data):
    return digest(encode(data).encode())


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(repo), *args],
        env=env,
        capture_output=True,
        timeout=20,
    )
    require(not result.returncode, "could not verify checkout")
    return result.stdout.decode("utf-8")


def selected(repo, paths):
    result: dict[str, dict | None] = {}
    for rel in paths:
        parts = text(rel).split("/")
        require(
            "\\" not in rel
            and ":" not in rel
            and not PureWindowsPath(rel).drive
            and all(
                p
                and p.casefold() not in {".", "..", ".git", ".orchestration"}
                and not p.endswith((" ", "."))
                and not ntpath.isreserved(p)
                for p in parts
            ),
            "unavailable candidate path",
        )
        path = repo.joinpath(*parts)
        if not os.path.lexists(path):
            result[rel] = None
            continue
        directory(str(path.parent))
        info = path.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "private regular inputs required",
        )
        raw = path.read_bytes()
        result[rel] = {
            "sha256": digest(raw),
            "size": len(raw),
            "executable": bool(info.st_mode & stat.S_IXUSR),
        }
    return result


def snapshot(root, config):
    reviewer = Path(checkout(str(root.parent.parent))[0])
    author, head = checkout(config["author_checkout"])
    require(
        Path(author) != reviewer
        and Path(author) not in reviewer.parents
        and reviewer not in Path(author).parents,
        "separate reviewer checkout required",
    )
    require(root.parent.name == ".orchestration" and name(config["id"]) == root.name, "wrong review contract")
    require(git(reviewer, "rev-parse", "HEAD").strip() == head, "different checkout base")
    # This adapter only supports independent, local clones. Other transports need equivalent proof.
    gitdir = reviewer / ".git"
    require(
        directory(str(gitdir)) == str(gitdir)
        and not any(
            os.path.lexists(gitdir / p) for p in ("objects/info/alternates", "commondir", "worktrees")
        ),
        "shared review repository",
    )
    baseline = text(config["baseline"])
    require(
        len(baseline) in (40, 64) and all(ch in "0123456789abcdef" for ch in baseline), "full base required"
    )
    entries = citations(config["paths"])
    require(entries and len(set(p.casefold() for p in entries)) == len(entries), "empty or ambiguous inputs")
    for repo in (Path(author), reviewer):
        changed = set()
        for prefix in (
            ("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--name-only", "-z", baseline),
            ("diff", "--cached", "--no-ext-diff", "--no-renames", "--name-only", "-z", baseline),
            ("ls-files", "-o", "--exclude-standard", "-z"),
        ):
            changed.update(git(repo, *prefix, "--", ".", ":(exclude).orchestration").rstrip("\0").split("\0"))
        require(changed - {""} <= set(entries), "unaccounted candidate paths")
    for repo in (Path(author), reviewer):
        require(not git(repo, "ls-files", "-u"), "resolve the unmerged candidate identity first")
    actual = selected(reviewer, entries)
    require(actual == selected(Path(author), entries), "candidate bytes differ")
    require(
        git(reviewer, "rev-parse", "--verify", baseline + "^{commit}").strip() == baseline,
        "missing review baseline",
    )
    return {"base": baseline, "head": head, "files": actual}


def authorize(root, cfg):
    fields(
        cfg,
        {
            "id",
            "author_checkout",
            "paths",
            "baseline",
            "authority",
            "origin",
            "assessor",
            "adjudicator",
            "standards",
            "criteria",
            "dimensions",
            "placement",
            "isolation",
            "request",
        },
        {"scope", "disclosure", "targets", "previous", "threshold", "package", "scoring"},
    )
    for key in ["request", "placement"]:
        text(cfg[key])
    actors = [name(cfg[k]) for k in ("origin", "assessor", "adjudicator")]
    require(len(set(actors)) == 3, "independent participants required")
    if "previous" in cfg:
        prior = cfg["previous"]
        fields(prior, {"origin", "request", "participants", "receipt"})
        text(prior["receipt"])
        require(
            prior["origin"] == actors[0]
            and text(prior["request"]) != cfg["request"]
            and len(set(citations(prior["participants"]))) >= 2
            and not set(actors[1:]).intersection(prior["participants"]),
            "fresh reassessment required",
        )
    disclosure = cfg.get("disclosure", "blind")
    scope = cfg.get("scope", "full")
    require(disclosure in ("blind", "staged") and scope in ("full", "targeted"), "unknown mode")
    fields(cfg["authority"], {"by", "request", "source", "disclosure", "scope"})
    order = cfg["authority"]
    require(
        order["by"] == "author"
        and order["request"] == cfg["request"]
        and order["disclosure"] == disclosure
        and order["scope"] == scope
        and text(order["source"]),
        "explicit author decision required",
    )
    fields(cfg["isolation"], {"source", "separated", "contained"})
    require(
        text(cfg["isolation"]["source"])
        and type(cfg["isolation"]["separated"]) is bool
        and cfg["isolation"]["contained"] is True,
        "unverified review custody",
    )
    require(citations(cfg["standards"]), "standards required")
    dims = cfg["dimensions"]
    require(citations(dims) and len(dims) == len(set(dims)), "critical dimensions required")
    criteria = cfg["criteria"]
    require(isinstance(criteria, dict) and criteria, "missing original obligations")
    for key, row in criteria.items():
        name(key)
        fields(row, {"description", "scope", "entry_point", "cases", "source"}, {"proof"})
        require(row.get("proof", "assertion") in ("assertion", "source_proof"), "unknown proof procedure")
        for k in ("description", "scope", "entry_point", "source"):
            text(row[k])
        require(isinstance(row["cases"], dict) and row["cases"], "missing cases")
        for case, value in row["cases"].items():
            text(case)
            text(value)
    targets = cfg.get("targets")
    if scope == "full":
        require(targets is None, "full scope cannot omit criteria")
        targets = list(criteria)
    else:
        require(
            citations(targets) and len(set(targets)) == len(targets) and set(targets) <= criteria.keys(),
            "explicit targets required",
        )
    image = snapshot(root, cfg)
    threshold = integer(cfg.get("threshold", 9), 0, 10)
    policy = scoring(cfg.get("scoring", DEFAULT_SCORING), threshold)
    subject = {"candidate": identity(image), "tree": identity(image["files"])}
    if "package" in cfg:
        subject["package"] = text(cfg["package"])
    return dict(
        identity=subject,
        inventory=image,
        standards=cfg["standards"],
        scope=scope,
        disclosure=disclosure,
        criteria={key: criteria[key] for key in targets},
        dimensions=dims,
        threshold=threshold,
        scoring=policy,
    )


def save(db, root, stage, record):
    payload = encode(record)
    require(len(payload.encode()) <= 1_048_576, "review evidence exceeds record limit")
    sha = digest(payload.encode())
    retain(root, stage, 1, sha, payload)
    db.execute("INSERT INTO stage VALUES(?,?)", (stage, sha))
    return sha


def load(db, root, stage):
    row = db.execute("SELECT sha FROM stage WHERE name=?", (stage,)).fetchone()
    require(row, "missing prerequisite " + stage)
    return decode(read_result(root, stage, 1, row[0]))


def assess_observations(packet, report, observations):
    criteria = packet["criteria"]
    require(
        report["candidate"] == packet["identity"]["candidate"]
        and report["baseline"] == packet["inventory"]["base"],
        "wrong review identity",
    )
    require(report.get("threshold", 9) == packet["threshold"], "changed threshold")
    require({r["id"] for r in report["requirements"]} == criteria.keys(), "changed obligations")
    critical = {r["name"] for r in report["dimensions"] if r["critical"]}
    require(critical == set(packet["dimensions"]), "changed critical dimensions")
    require(
        all(
            d.get("threshold", packet["threshold"]) >= packet["threshold"]
            for d in report["dimensions"]
            if d["critical"]
        ),
        "weaker threshold",
    )
    gaps = []
    unsupported = set()
    fields(observations, (), criteria)
    for item in report["requirements"]:
        key = item["id"]
        original = criteria[key]
        require(
            item["identity"] == packet["identity"]
            and all(item[k] == original[k] for k in ("scope", "entry_point", "description"))
            and set(item["required_cases"]) == original["cases"].keys(),
            "changed boundary or cases",
        )
        seen = observations.get(key, {})
        fields(seen, (), original["cases"])
        for case, expected in original["cases"].items():
            if case not in seen:
                gaps.append(f"{key} lacks the observation for {case}.")
                continue
            fact = seen[case]
            fields(fact, {"actual", "source", "check"}, {"corroboration"})
            sources = observation_refs(fact)
            check = next((c for c in report["checks"] if c["name"] == text(fact["check"])), None)
            observed = text(fact["actual"]) == expected
            if not observed:
                gaps.append(f"{key} did not establish {case}.")
            applicable = (
                check
                and check["status"] == "passed"
                and (check["kind"] == "assertion" or check["kind"] == original.get("proof", "assertion"))
                and set(sources) <= set(check["evidence"])
                and any(
                    row["requirement_id"] == key
                    and case in row["cases"]
                    and row["entry_point"] == original["entry_point"]
                    and row["scope"] == original["scope"]
                    and matches(row, packet["identity"])
                    for row in check["coverage"]
                )
            )
            if not applicable:
                gaps.append(f"{key} has no matching assertion for {case}.")
            if not observed or not applicable:
                unsupported.add(("observation", encode([key, case])))
    return gaps, unsupported


def matches(row, target):
    def contains(facts):
        return all(facts.get(key) == value for key, value in target.items())

    reuse = row.get("reuse", {})
    return contains(row["identity"]) or (
        reuse.get("verified") is True and contains(reuse["target_identity"]) and bool(reuse["evidence"])
    )


def obligations(check, target=None):
    claims: set[tuple[str, ...]] = set()
    for row in check["coverage"]:
        if target is None or matches(row, target):
            boundary = (row["requirement_id"], row["scope"], row["entry_point"])
            claims.add(boundary)
            claims.update((*boundary, case) for case in row["cases"])
    return claims


def preserve_checks(original, replacements, target):
    by_name = {c["name"]: c for c in replacements}
    for before in original:
        if not before["required"]:
            continue
        after = by_name.get(before["name"])
        require(
            after
            and after["required"]
            and after["kind"] == before["kind"]
            and obligations(before) <= obligations(after, target),
            "required proof changed",
        )


def resolve_objections(report, answers):
    check = report["verification"]
    original = check["unresolved_material_objections"]
    require(isinstance(answers, list), "expected objection resolutions")
    resolved = set()
    for answer in answers:
        fields(answer, {"objection", "reason", "evidence"})
        index = integer(answer["objection"])
        require(index < len(original) and index not in resolved, "unknown objection or duplicate resolution")
        record_change(report, f"Resolved objection {index} · {original[index]}", answer, "objection")
        resolved.add(index)
    check["unresolved_material_objections"] = [item for i, item in enumerate(original) if i not in resolved]


def record_change(report, subject, change, *keys):
    fields(change, {"reason", "evidence", *keys})
    evidence = citations(change["evidence"])
    require(evidence, "counterevidence required")
    report["decisions"].append(subject + " · " + text(change["reason"]) + " · " + ", ".join(evidence))
    report["verification"]["evidence"].extend(evidence)


def support(kind, key, evidence):
    return {"kind": kind, "id": key, "evidence": list(dict.fromkeys(citations(evidence)))}


def observation_refs(fact):
    return [text(fact["source"]), *citations(fact.get("corroboration", []))]


def correction_scope(frozen, correction):
    # Match facts independently of receipt order or which receipt is named first.
    original = {c["name"]: c for c in frozen["report"]["checks"]}
    revised = {c["name"]: c for c in correction["checks"]}
    previous = frozen["observations"]
    facts = correction["observations"]
    repeat = original == revised and previous == facts
    carried = []
    for label, check in revised.items():
        old = original.get(label)
        same = not repeat and old and all(old[k] == check[k] for k in ("status", "kind", "required"))
        if not same or old is None:
            continue
        carried.append(support("check", label, old["evidence"]))
        original_rows = {r["requirement_id"]: r for r in old["coverage"]}
        for row in check["coverage"]:
            key = row["requirement_id"]
            prior = original_rows.get(key)
            if not prior or any(prior[k] != row[k] for k in ("identity", "scope", "entry_point")):
                continue
            reuse = prior.get("reuse")
            if (
                reuse
                and "reuse" in row
                and all(reuse[k] == row["reuse"][k] for k in ("verified", "target_identity"))
            ):
                carried.append(support("reuse", encode([label, key]), reuse["evidence"]))
            for case in sorted(set(row["cases"]).intersection(prior["cases"])):
                fact = facts.get(key, {}).get(case)
                before = previous.get(key, {}).get(case)
                if not fact or fact["check"] != label:
                    # A correction may move the selected observation to another
                    # check without erasing the original case-specific proof.
                    refs = old["evidence"]
                    if before and before["check"] == label and set(observation_refs(before)) <= set(refs):
                        refs = observation_refs(before)
                    carried.append(support("coverage", encode([label, key, case]), refs))
                    continue
                if not before or before["check"] != label:
                    continue
                refs = observation_refs(before)
                if fact["actual"] == before["actual"] and set(refs) <= set(old["evidence"]):
                    carried.append(support("observation", encode([key, case]), refs))
    return carried


def withdraw_correction(basis, rows, lost, standing):
    require(isinstance(basis.get("correction"), list), "missing proof attribution")
    original = {(x["kind"], x["id"]): set(x["evidence"]) for x in basis["correction"]}
    for key, row in rows.items():
        if key[0] not in {"check", "observation", "reuse"} or not row["evidence"]:
            continue
        prior = original.get(key, set())
        current = set(row["evidence"])
        if prior == current or (current <= prior and key in standing):
            continue
        # A check can cover unaffected sibling cases. Remove added receipts only,
        # then recheck each observation against its own complete current support.
        if (
            key[0] == "check"
            and row["status"] == "passed"
            and row["coverage"]
            and prior & current
            and current - prior
        ):
            row["evidence"] = [ref for ref in row["evidence"] if ref in prior]
        else:
            lost.add(key)


def coverage_basis(report, observations, basis):
    # The selected observation can narrow its own receipts at a checkpoint.
    # An overlap needs its own prior proof or the complete current check run.
    original = {
        item["id"]: item["evidence"] for item in basis.get("correction", []) if item["kind"] == "coverage"
    }
    claims = {}
    for check in report["checks"]:
        label = check["name"]
        for row in check["coverage"]:
            key = row["requirement_id"]
            for case in row["cases"]:
                claim = encode([label, key, case])
                fact = observations.get(key, {}).get(case)
                if fact and fact["check"] == label:
                    claims[claim] = {"observation": encode([key, case])}
                else:
                    prior = original.get(claim, [])
                    carried = prior and set(prior) <= set(check["evidence"])
                    claims[claim] = {
                        "evidence": list(prior if carried else check["evidence"]),
                        "corrected": "correction" in basis and not carried,
                    }
    return claims


def assessment_basis(frozen, challenge, report, observations):
    # Only evaluation results, never free text or provenance, carry proof across a checkpoint.
    initial = frozen["report"]["verification"]
    original = frozen.get("overall_evidence", initial["evidence"])
    refs = challenge["overall"]["evidence"] if "overall" in challenge else original
    if not refs:
        report["overall_score"] = None
    extra = [support("overall", "overall", refs if report["overall_score"] is not None else [])]
    extra.append(support("verification", "challenge", challenge["evidence"]))
    extra.append(support("verification", "frozen", initial["evidence"]))
    if "proof" in challenge:
        extra.append(support("proof", "correction", challenge["proof"]["evidence"]))
    for answer in challenge.get("resolutions", []):
        i = answer["objection"]
        extra.append(
            dict(
                support("resolution", str(i), answer["evidence"]),
                reopen=initial["unresolved_material_objections"][i],
            )
        )
    for key, answer in challenge["findings"].items():
        if not answer["upheld"] and answer.get("evidence"):
            extra.append(
                dict(support("rejection", key, answer["evidence"]), reopen="Reopened allegation " + key + ".")
            )
    for key, facts in observations.items():
        for case, fact in facts.items():
            refs = observation_refs(fact)
            extra.append(support("observation", encode([key, case]), refs))
    for requirement, cases in challenge["challenged"].items():
        for case, source in cases.items():
            extra.append(support("challenge", encode([requirement, case]), [source]))
    basis = {"extra": extra, "dependencies": challenge.get("dependencies", [])}
    if "proof" in challenge:
        basis["correction"] = correction_scope(frozen, challenge["proof"])
    basis["coverage"] = coverage_basis(report, observations, basis)
    rows = subjects(report, basis)
    for key, needs in dependencies(rows, basis).items():
        require(all(rows[k]["evidence"] for k in {key, *needs}), "unsupported dependency")
    return basis


def subjects(report, basis):
    rows = {(item["kind"], item["id"]): item for item in basis["extra"]}
    rows["calibration", "calibration"] = report["calibration"]
    for kind, group, key in (
        ("finding", "findings", "id"),
        ("requirement", "requirements", "id"),
        ("dimension", "dimensions", "name"),
        ("check", "checks", "name"),
    ):
        for row in report[group]:
            rows[kind, row[key]] = row
    for check in report["checks"]:
        for row in check["coverage"]:
            if "reuse" in row:
                rows["reuse", encode([check["name"], row["requirement_id"]])] = row["reuse"]
    return rows


def dependencies(rows, basis):
    def identify(node):
        fields(node, {"kind", "id"})
        key = text(node["kind"]), text(node["id"])
        require(key in rows, "unknown judgment")
        return key

    edges = basis["dependencies"]
    require(isinstance(edges, list), "expected judgment dependencies")
    result: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for edge in edges:
        fields(edge, {"judgment", "requires"})
        key = identify(edge["judgment"])
        dependency = identify(edge["requires"])
        require(key != dependency and dependency not in result.setdefault(key, set()), "invalid dependency")
        result[key].add(dependency)
    try:
        list(TopologicalSorter(result).static_order())
    except CycleError as exc:
        raise ValueError("circular judgment dependencies") from exc
    return result


def case_established(rows, token):
    """The assigned case needs both current evidence and its own independent challenge."""
    return all(rows.get((kind, token), {}).get("evidence") for kind in ("observation", "challenge"))


def established(key, rows, report):
    """A recorded receipt can describe a partial result without proving the judgment."""
    row = rows[key]
    if not row["evidence"]:
        return False
    kind, label = key
    if kind in ("observation", "challenge"):
        return case_established(rows, label)
    if kind == "requirement":
        return row["status"] in ("met", "unmet")
    if kind == "dimension":
        return row["score"] is not None
    if kind == "overall":
        return report["overall_score"] is not None
    if kind == "check":
        if row["status"] not in ("passed", "failed", "recorded"):
            return False
        for claim in row["coverage"]:
            criterion = rows["requirement", claim["requirement_id"]]
            if (
                claim["scope"] != criterion["scope"]
                or claim["entry_point"] != criterion["entry_point"]
                or not matches(claim, criterion["identity"])
            ):
                return False
        return True
    if kind == "finding":
        return row["verified"]
    if kind == "reuse":
        _, criterion = decode(label)
        target = rows["requirement", criterion]["identity"]
        return row["verified"] and all(row["target_identity"].get(k) == v for k, v in target.items())
    if kind == "calibration":
        return row["status"] in ("passed", "failed")
    return kind in ("resolution", "rejection", "verification", "proof")


def current_support(report, basis):
    rows = subjects(report, basis)
    return [
        support(key[0], key[1], row["evidence"])
        for key, row in rows.items()
        if established(key, rows, report)
    ]


def withhold(report, key, row, source):
    kind, _ = key
    report["decisions"].append("Withheld · " + " · ".join(key) + " · " + source)
    row["evidence"] = []
    if kind == "finding":
        row.update(verified=False, confidence="unknown")
        row["counterevidence"].append(source)
    elif kind == "requirement":
        row["status"] = "unverified"
    elif kind == "dimension":
        row.update(score=None, rationale="Withheld · " + source)
    elif kind == "overall":
        report["overall_score"] = None
    elif kind == "check":
        row["status"] = "unverified"
    elif kind == "reuse":
        row["verified"] = False
    elif kind == "calibration":
        row["status"] = "uncalibrated"
    elif kind in ("resolution", "rejection"):
        report["verification"]["unresolved_material_objections"].append(row["reopen"])
    else:
        report["verification"]["unresolved_material_objections"].append(
            "Proof unavailable · " + " · ".join(key)
        )


def impact_for(args, adjudicator, rows):
    if "impact" not in args:
        return set(), {}
    impact = args["impact"]
    fields(impact, {"adjudicator", "withdrawn", "standing"})
    require(impact["adjudicator"] == adjudicator, "designated adjudicator required")
    withdrawn = set(citations(impact["withdrawn"]))
    require(withdrawn <= {ref for row in rows.values() for ref in row["evidence"]}, "unknown receipt")
    require(isinstance(impact["standing"], list), "expected a list of surviving grounds")
    standing = {}
    for item in impact["standing"]:
        fields(item, {"kind", "id", "evidence", "reason"})
        key = text(item["kind"]), text(item["id"])
        require(key in rows and rows[key]["evidence"] and key not in standing, "unknown or duplicate ground")
        text(item["reason"])
        refs = citations(item["evidence"])
        require(refs and set(refs) <= set(rows[key]["evidence"]) - withdrawn, "unsupported ground")
        require(not args["exposure"], "exposure withholds assurance")
        standing[key] = item
    return withdrawn, standing


def lost_coverage(report, basis, rows, lost):
    require(isinstance(basis.get("coverage"), dict), "missing coverage attribution")
    applicable = set()
    for item in report["checks"]:
        label = item["name"]
        check = ("check", label)
        current = set(item["evidence"])
        removed = False
        for row in item["coverage"]:
            key = row["requirement_id"]
            requirement = rows["requirement", key]
            reuse = ("reuse", encode([label, key]))
            inapplicable = reuse in lost and not matches(row, requirement["identity"])
            for case in list(row["cases"]):
                claim = basis["coverage"][encode([label, key, case])]
                if "observation" in claim:
                    observation = ("observation", claim["observation"])
                    refs = rows[observation]["evidence"]
                    valid = observation not in lost and refs and set(refs) <= current
                else:
                    refs = claim["evidence"]
                    valid = refs and set(refs) <= current
                    if claim["corrected"] and ("proof", "correction") in lost:
                        valid = False
                if check in lost or inapplicable or not valid:
                    row["cases"].remove(case)
                    removed |= not inapplicable
                elif "observation" in claim:
                    applicable.add((key, case))
        # Withdrawing a reuse mapping leaves the execution on its actual target intact.
        if removed and item["status"] == "passed" and not any(row["cases"] for row in item["coverage"]):
            yield check

    for requirement in report["requirements"]:
        key = requirement["id"]
        for case in requirement["required_cases"]:
            token = encode([key, case])
            observation = ("observation", token)
            if observation in rows and (key, case) not in applicable:
                yield observation
            if requirement["status"] == "met" and not case_established(rows, token):
                yield ("requirement", key)


def reconcile_checkpoint(report, prior, basis, args, adjudicator):
    rows = subjects(report, basis)
    adverse = {(item["kind"], item["id"]) for item in prior}
    withdrawn, standing = impact_for(args, adjudicator, rows)
    uncertain = "impact" not in args or bool(args["exposure"])
    verification = report["verification"]
    verification["complete"] = False
    if withdrawn:
        report["decisions"].append("Withdrawn evidence · " + ", ".join(sorted(withdrawn)))
    # Co-occurrence does not imply independent sufficiency. Require an explicit surviving subset.
    pending = set()
    for key, row in rows.items():
        if key in standing:
            row["evidence"] = list(dict.fromkeys(standing[key]["evidence"]))
        elif uncertain or key in adverse or withdrawn.intersection(row["evidence"]):
            if row["evidence"] or key == ("overall", "overall") and report["overall_score"] is not None:
                pending.add(key)
    confirmed = {tuple(key) for key in basis.get("confirmed", [])} | standing.keys()
    lost = reconcile_support(report, basis, rows, pending, confirmed, args["source"])
    for key, item in standing.items():
        if established(key, rows, report) and set(item["evidence"]) == set(rows[key]["evidence"]):
            record_change(report, "Still established · " + " · ".join(key), item, "kind", "id")
    retained = [
        support(key[0], key[1], rows[key]["evidence"])
        for key in standing
        if key in adverse and key not in lost
    ]
    report["verdict"] = "Changes required" if retained else "Incomplete"
    summarize_verdict(report)
    return retained


def summarize_verdict(report):
    score = report["overall_score"]
    report["verification"]["summary"] += (
        "\nCurrent verdict · "
        + report["verdict"]
        + " · Overall quality "
        + ("unassessed" if score is None else str(score) + "/10")
    )


def complete_proof(refs, labels):
    return all(
        any(ref.startswith(label + ":") and ref[len(label) + 1 :].strip() for ref in refs) for label in labels
    )


def unsupported_top_scores(report, rows, labels):
    for item in report["dimensions"]:
        if item["score"] == 10 and not complete_proof(item["evidence"], labels):
            yield "dimension", item["name"]
    if report["overall_score"] == 10 and (
        any(item["score"] != 10 for item in report["dimensions"] if item["critical"])
        or not complete_proof(rows["overall", "overall"]["evidence"], labels)
    ):
        yield "overall", "overall"


def reconcile_support(report, basis, rows, pending, confirmed, source):
    """Apply the same case and dependency rules to first and subsequent decisions."""
    edges = dependencies(rows, basis)
    lost: set[tuple[str, str]] = set()
    # A narrower standing check can lose a case without losing any whole judgment first.
    while True:
        if ("proof", "correction") in pending:
            withdraw_correction(basis, rows, pending, confirmed)
        for key in sorted(pending - lost):
            withhold(report, key, rows[key], source)
        lost.update(pending)
        invalid = set(lost_coverage(report, basis, rows, lost))
        invalid.update(unsupported_top_scores(report, rows, basis["top_proof"]))
        # Evaluate prerequisites as they stand, even if no withdrawal triggered this pass.
        invalid.update(
            k for k, needs in edges.items() if any(not established(dep, rows, report) for dep in needs)
        )
        pending = invalid - lost
        if not pending:
            break
    basis["confirmed"] = sorted(confirmed - lost)
    verification = report["verification"]
    active = {ref for row in rows.values() for ref in row["evidence"]}
    verification["evidence"] = [ref for ref in verification["evidence"] if ref in active]
    return lost


def reconcile_findings(report, challenge, gaps, failures):
    answers = challenge["findings"]
    frozen = {f["id"]: f for f in report["findings"]}
    fields(answers, (), frozen)
    retained = []
    for key, finding in frozen.items():
        answer = answers.get(key)
        receipts = list(finding["evidence"])
        if answer is not None:
            fields(answer, {"upheld", "source"}, {"reason", "evidence"})
            require(type(answer["upheld"]) is bool, "independent disposition required")
            source = text(answer["source"])
            if "reason" in answer or "evidence" in answer:
                label = "Confirmed " if answer["upheld"] else "Rejected "
                record_change(
                    report,
                    label + key + " · " + finding["title"] + " · " + source,
                    answer,
                    "upheld",
                    "source",
                )
                if not answer["upheld"]:
                    continue
                finding.update(verified=True, confidence="confirmed")
                finding["evidence"].extend(answer["evidence"])
                receipts.extend(answer["evidence"])
            if answer["upheld"]:
                report["decisions"].append("Reviewed " + key + " · " + source)
        if (answer is not None and not answer["upheld"]) or (finding["blocking"] and answer is None):
            finding.update(verified=False, confidence="unknown")
        retained.append(finding)
        if not finding["blocking"]:
            continue
        if (
            answer
            and answer["upheld"]
            and finding["verified"]
            and finding["kind"] != "missing_verification"
            and finding["requirement_ids"]
        ):
            failures.append(support("finding", key, receipts))
        else:
            gaps.append("Unresolved blocker " + key + ".")
    additions = challenge.get("additions", [])
    require(isinstance(additions, list), "expected independent findings")
    for item in additions:
        require(isinstance(item, dict) and item.get("id") not in frozen, "duplicate finding")
        require(item.get("in_scope") and item.get("requirement_ids"), "independent defect must be in scope")
        require(
            item.get("verified")
            and item.get("evidence")
            and item.get("blocking")
            and item.get("kind") in ("defect", "plan_gap", "quality")
            and item.get("confidence") == "confirmed",
            "confirmed blocking finding with evidence required",
        )
        failures.append(support("finding", item["id"], item["evidence"]))
    report["findings"] = retained + additions


def reconcile_quality(report, challenge, failures):
    limit = report.get("threshold", 9)
    dimensions = challenge.get("dimensions", {})
    requirements = challenge.get("requirements", {})
    fields(dimensions, (), {d["name"] for d in report["dimensions"]})
    fields(requirements, (), {r["id"] for r in report["requirements"]})
    for row in report["requirements"]:
        key = row["id"]
        if key in requirements:
            change = requirements[key]
            record_change(report, key + " was " + row["status"], change, "status")
            row.update(status=change["status"], evidence=change["evidence"])
        if row["status"] == "unmet":
            if row["evidence"] and key in requirements:
                failures.append(support("requirement", key, row["evidence"]))
            else:
                row["status"] = "unverified"
    for dim in report["dimensions"]:
        label = dim["name"]
        if label in dimensions:
            change = dimensions[label]
            record_change(report, f"{label} was {dim['score']}", change, "score")
            dim.update(score=change["score"], rationale=change["reason"], evidence=change["evidence"])
        if dim["critical"] and dim["score"] is not None and dim["score"] < dim.get("threshold", limit):
            if label in dimensions:
                failures.append(support("dimension", label, dim["evidence"]))
            else:
                dim["score"] = None
    if "overall" in challenge:
        change = challenge["overall"]
        record_change(report, f"Overall was {report['overall_score']}", change, "score")
        report["overall_score"] = change["score"]
    if report["overall_score"] is not None and report["overall_score"] < limit:
        if "overall" in challenge:
            failures.append(support("overall", "overall", change["evidence"]))
        else:
            report["overall_score"] = None


def decide(packet, frozen, challenge, validate, separated):
    report = deepcopy(frozen["report"])
    validate(report)
    fields(
        challenge,
        {"evidence", "objections", "exposure", "challenged", "findings", "summary", "complete"},
        {"proof", "additions", "dimensions", "requirements", "overall", "resolutions", "dependencies"},
    )
    require(
        type(challenge["complete"]) is bool and citations(challenge["evidence"]),
        "challenge evidence required",
    )
    gaps = citations(challenge["objections"])
    exposure = citations(frozen["exposure"]) + citations(challenge["exposure"])
    gaps.extend("Exposure recorded: " + x for x in exposure)
    if not separated:
        gaps.append("Independent isolation could not be established.")
    criteria = packet["criteria"]
    fields(challenge["challenged"], (), criteria)
    for key, criterion in criteria.items():
        checks = challenge["challenged"].get(key, {})
        fields(checks, (), criterion["cases"])
        for case in criterion["cases"]:
            if case not in checks:
                gaps.append(f"Independent challenge missing for {key}, {case}.")
            else:
                text(checks[case])
    observations = frozen["observations"]
    if "proof" in challenge:
        correction = challenge["proof"]
        record_change(report, "Revised checks and observations", correction, "checks", "observations")
        original = report["checks"]
        observations = correction["observations"]
        report["checks"] = correction["checks"]
        validate(report)
        preserve_checks(original, report["checks"], packet["identity"])
    failures: list[dict] = []
    check = report["verification"]
    resolve_objections(report, challenge.get("resolutions", []))
    check["complete"] = challenge["complete"]
    check["evidence"].extend(challenge["evidence"])
    check["summary"] += "\n" + text(challenge["summary"])
    reconcile_findings(report, challenge, gaps, failures)
    reconcile_quality(report, challenge, failures)
    validate(report)
    observation_gaps, unsupported = assess_observations(packet, report, observations)
    gaps.extend(observation_gaps)
    check["unresolved_material_objections"].extend(gaps)
    if check["unresolved_material_objections"]:
        check["complete"] = False
    basis = assessment_basis(frozen, challenge, report, observations)
    basis["top_proof"] = packet["scoring"]["top_proof"]
    require(
        not list(unsupported_top_scores(report, subjects(report, basis), basis["top_proof"])),
        "top score needs the agreed proof",
    )
    lost = reconcile_support(
        report, basis, subjects(report, basis), unsupported, set(), "Required evidence not established"
    )
    if lost:
        check["complete"] = False
        failures = [item for item in failures if (item["kind"], item["id"]) not in lost]
    problems = validate(report)
    if exposure or not separated:
        report["decisions"].append("Historical summary · " + check["summary"])
        check["summary"] = "Review isolation unavailable."
        reconcile_checkpoint(
            report, failures, basis, {"source": "Review isolation unavailable", "exposure": exposure}, None
        )
        verdict = "Incomplete"
    elif failures:
        verdict = "Changes required"
    else:
        verdict = "Incomplete" if problems else "Ready"
    report["verdict"] = verdict
    if lost and not exposure and separated:
        report["decisions"].append("Provisional summary · " + check["summary"])
        check["summary"] = "Required evidence not established. See the individual judgments."
        summarize_verdict(report)
    return report, failures if verdict == "Changes required" else [], basis


def latest(rows):
    count = sum(name.startswith("checkpoint-") for name in rows)
    return f"checkpoint-{count}" if count else "decision"


def summary(report, binding, boundary, validate, grounds, basis):
    return {
        "decision": binding,
        "boundary": boundary,
        "grounds": grounds,
        "judgments": current_support(report, basis),
        "dependencies": basis["dependencies"],
        "verification": report["verification"],
        "requirements": report["requirements"],
        "checks": report["checks"],
        "calibration": report["calibration"],
        "verdict": report["verdict"],
        "overall": report["overall_score"],
        "dimensions": report["dimensions"],
        "gaps": validate(report),
        "findings": report["findings"],
        "summary": report["verification"]["summary"],
    }


def step(db, root, action, command, validate, render):
    rows = dict(db.execute("SELECT name,sha FROM stage"))
    fields(command, {"binding", "actor", "args"})
    require(rows.get("contract") == command["binding"], "wrong review binding")
    session = load(db, root, "contract")
    for stage in rows.keys() - {"contract"}:
        load(db, root, stage)
    cfg, packet = session["settings"], session["packet"]
    actor, args = command["actor"], command["args"]
    require(actor == cfg["origin"], "original review controller required")
    if action == "scratch":
        fields(args, ())
        from .retirement import identity as token

        folder = root / "private"
        db.execute("CREATE TABLE IF NOT EXISTS private (identity TEXT)")
        owner = db.execute("SELECT identity FROM private").fetchone()
        if not owner:
            folder.mkdir(mode=0o700)
            db.execute("INSERT INTO private VALUES(?)", (token(folder),))
        else:
            require(token(folder) == owner[0], "private workspace replaced")
        return {"path": str(folder)}
    if action == "status":
        fields(args, ())
        return {"stages": rows, "review": cfg["id"]}
    require(snapshot(root, cfg) == packet["inventory"], "candidate changed")
    if action == "packet":
        fields(args, {"recipient"})
        require(args["recipient"] in (cfg["assessor"], cfg["adjudicator"]), "unassigned recipient")
        require("decision" not in rows, "assessment already closed")
        return packet
    if action == "freeze":
        fields(args, {"assessor", "source", "exposure", "report", "observations"}, {"overall_evidence"})
        if "overall_evidence" in args:
            require(citations(args["overall_evidence"]), "overall evidence required")
        require(
            args["assessor"] == cfg["assessor"] and "independent" not in rows,
            "independent freeze unavailable",
        )
        text(args["source"])
        citations(args["exposure"])
        require(
            isinstance(args["report"], dict) and args["report"].get("verdict") == "Incomplete",
            "only provisional reports before adjudication",
        )
        validate(args["report"])
        report = args["report"]
        overall = args.get("overall_evidence", report["verification"]["evidence"])
        require(
            not list(
                unsupported_top_scores(
                    report, {("overall", "overall"): {"evidence": overall}}, packet["scoring"]["top_proof"]
                )
            ),
            "top score needs the agreed proof",
        )
        assess_observations(packet, args["report"], args["observations"])
        return {"frozen": save(db, root, "independent", args)}
    require("independent" in rows, "freeze before disclosure or adjudication")
    if action == "compare":
        fields(args, {"frozen", "authorized_input", "comparison"})
        require(
            packet["disclosure"] == "staged" and "comparison" not in rows and "decision" not in rows,
            "comparison unavailable",
        )
        require(args["frozen"] == rows["independent"], "wrong independent result")
        text(args["authorized_input"])
        text(args["comparison"])
        return {"comparison": save(db, root, "comparison", args)}
    if action == "adjudicate":
        fields(args, {"adjudicator", "source", "frozen", "comparison", "challenge"})
        require("decision" not in rows, "assessment already closed")
        require(
            args["adjudicator"] == cfg["adjudicator"] and args["frozen"] == rows["independent"],
            "independent adjudication required",
        )
        text(args["source"])
        require(
            args["comparison"] == rows.get("comparison")
            and (packet["disclosure"] == "blind" or "comparison" in rows),
            "wrong comparison phase",
        )
        frozen = load(db, root, "independent")
        report, grounds, basis = decide(
            packet, frozen, args["challenge"], validate, cfg["isolation"]["separated"]
        )
        scope = packet["scope"] + " " + packet["disclosure"]
        boundary = scope + " · " + ", ".join(packet["criteria"])
        report["title"] = boundary + " · " + report["title"]
        report["limitations"].insert(
            0, "Only the named criteria are assessed. This report grants no change authority."
        )
        report["decisions"].insert(
            0, "Independent findings " + rows["independent"] + " · challenge " + args["source"]
        )
        if "comparison" in rows:
            report["decisions"].append(load(db, root, "comparison")["comparison"])
        decision = save(
            db, root, "decision", {"report": report, "challenge": args, "grounds": grounds, "basis": basis}
        )
        return summary(report, decision, boundary, validate, grounds, basis)
    require(isinstance(args, dict), "decision arguments required")
    current = latest(rows)
    require("decision" in rows and args.get("decision") == rows[current], "wrong review decision")
    record = load(db, root, current)
    report = record["report"]
    if action == "checkpoint":
        fields(args, {"decision", "summary_source", "source", "exposure", "objections"}, {"impact"})
        require(
            "handoff" not in rows and not os.path.lexists(root / "review.html"),
            "already published or unresolved publication",
        )
        source = text(args["source"])
        text(args["summary_source"])
        issues = citations(args["objections"])
        exposure = citations(args["exposure"])
        require(issues or exposure, "material input required")
        issues.extend("Exposure recorded: " + x for x in exposure)
        check = report["verification"]
        check["unresolved_material_objections"].extend(issues)
        check["complete"] = False
        prior_score = report["overall_score"]
        label = "unassessed" if prior_score is None else f"{prior_score}/10"
        report["decisions"].append("Historical overall quality · " + label)
        report["decisions"].append("Historical summary · " + check["summary"])
        check["summary"] = "Checkpoint held · " + source + " · " + " / ".join(issues)
        report["decisions"].append("Superseded " + rows[current] + " · " + source)
        require("basis" in record, "checkpoint requires original evidence protocol")
        basis = record["basis"]
        grounds = reconcile_checkpoint(report, record["grounds"], basis, args, cfg["adjudicator"])
        boundary = packet["scope"] + " " + packet["disclosure"] + " · " + ", ".join(packet["criteria"])
        stage = "checkpoint-" + str(1 + sum(k.startswith("checkpoint-") for k in rows))
        decision = save(
            db, root, stage, {"report": report, "input": args, "grounds": grounds, "basis": basis}
        )
        return summary(report, decision, boundary, validate, grounds, basis)
    require(action == "report", "unknown review action")
    fields(args, {"decision", "summary_source"})
    text(args["summary_source"])
    if "handoff" in rows:
        require(load(db, root, "handoff")["input"] == args, "different handoff")
    target = "review.html"
    try:
        payload = render(report, validate(report))
        publish(root, target, payload)
    except (ValueError, OSError, TypeError) as exc:
        # The report can fail after a terminal judgment. Preserve both on this binding.
        serial = 1 + sum(k.startswith("report-failure-") for k in rows)
        save(db, root, f"report-failure-{serial}", {"input": args, "error": str(exc)})
        db.commit()
        raise
    from .retirement import identity as token

    handoff = {
        "workspace": token(root),
        "path": str(root / target),
        "sha256": digest(payload),
        "verdict": report["verdict"],
        "overall": report["overall_score"],
        "decision": rows[current],
        "scope": packet["scope"],
        "criteria": list(packet["criteria"]),
        "authority": False,
    }
    if "handoff" not in rows:
        save(db, root, "handoff", {"input": args, "result": handoff})
    return handoff


def publish(root, target, payload):
    try:
        with result_file(root, target, create=True) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        require(stat.S_ISREG((root / target).lstat().st_mode), "unsafe report")
        with result_file(root, target, create=False) as stream:
            require(stream.read(len(payload) + 1) == payload, "different report already exists")


def initialize(root, dbfile, command):
    packet = authorize(root, command)
    binding = identity({"settings": command, "packet": packet})
    receipt = "initialization.json"
    payload = encode({"binding": binding, "coord": str(root)}).encode()
    if not any(root.iterdir()):
        with result_file(root, receipt, create=True) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    require((root / receipt).is_file(), "fresh review directory required")
    with result_file(root, receipt, create=False) as stream:
        require(stream.read(len(payload) + 1) == payload, "different initialization")
    allowed = {receipt, dbfile.name, dbfile.name + "-journal", artifact("contract", 1, binding)}
    require({p.name for p in root.iterdir()} <= allowed, "review has advanced or foreign state exists")
    if not dbfile.exists():
        with dbfile.open("xb"):
            pass
    return packet, binding


def deliver(db, root, command):
    """Publish once. Until the private files are gone this binding can only retry delivery."""
    fields(command, {"binding", "actor", "args"})
    args = command["args"]
    fields(args, {"decision", "destination", "sha256", "workspace"})
    from .retirement import identity as token

    require(token(root) == args["workspace"], "review workspace replaced")
    destination = Path(text(args["destination"]))
    require(
        destination.is_absolute()
        and destination.suffix.lower() == ".html"
        and root.parent.parent not in destination.parents
        and ":" not in destination.name,
        "external report destination required",
    )
    db.execute("CREATE TABLE IF NOT EXISTS releasing (request TEXT, expected TEXT, inventory TEXT)")
    prior = db.execute("SELECT * FROM releasing").fetchone()
    with protected_root(str(destination.parent)) as target:
        if not prior:
            session = load(db, root, "contract")
            cfg = session["settings"]
            require(
                command["actor"] == cfg["origin"] and identity(session) == command["binding"],
                "wrong review controller or binding",
            )
            require(Path(cfg["author_checkout"]) not in destination.parents, "report inside author checkout")
            handoff = load(db, root, "handoff")["result"]
            require(handoff["decision"] == args["decision"], "wrong decision")
            expected = handoff["sha256"]
            require(expected == args["sha256"], "wrong delivery digest")
            inventory = {artifact(key, 1, sha): sha for key, sha in db.execute("SELECT name,sha FROM stage")}
            inventory["review.html"] = expected
            inventory["initialization.json"] = digest(
                encode({"binding": command["binding"], "coord": str(root)}).encode()
            )
            with result_file(root, "review.html", create=False) as stream:
                report = stream.read()
            require(digest(report) == expected, "private report changed")
            publish(target, destination.name, report)
            allowed = set(inventory) | {"review.sqlite3", "review.sqlite3-journal"}
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='private'").fetchone():
                allowed.add("private")
            require({p.name for p in root.iterdir()} <= allowed, "unowned files in review workspace")
            db.execute(
                "INSERT INTO releasing VALUES (?,?,?)", (identity(command), expected, encode(inventory))
            )
        else:
            request, expected, data = prior
            require(request == identity(command), "different pending delivery")
            inventory = decode(data)
        with result_file(target, destination.name, create=False) as stream:
            require(digest(stream.read()) == expected, "delivered report changed")
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='private'").fetchone():
            from .retirement import remove_tree

            token = db.execute("SELECT identity FROM private").fetchone()[0]
            if os.path.lexists(root / "private"):
                remove_tree(root / "private", token)
        for filename, expected_file in inventory.items():
            require(Path(filename).name == filename and filename not in (".", ".."), "unsafe review file")
            if not os.path.lexists(root / filename):
                continue
            with result_file(root, filename, create=False) as stream:
                require(digest(stream.read()) == expected_file, "private review file changed")
                info = os.fstat(stream.fileno())
            require(os.path.samestat(info, (root / filename).lstat()), "review file replaced")
            (root / filename).unlink()
    return {"path": str(destination), "sha256": expected, "authority": False}


def run(coord, action, command, validate, render):
    if action == "deliver":
        path = Path(coord)
        require(path.is_absolute() and path.parent.name == ".orchestration", "review contract required")
        require(not Path.cwd().is_relative_to(path), "run delivery from outside the private review directory")
        if not os.path.lexists(path / "review.sqlite3"):
            # A lost final reply is verifiable from the delivered bytes alone.
            args = command["args"]
            fields(args, {"destination", "sha256", "decision", "workspace"})
            target = Path(text(args["destination"]))
            require(
                target.is_absolute()
                and target.suffix.lower() == ".html"
                and path.parent.parent not in target.parents,
                "external report destination required",
            )
            with (
                protected_root(str(target.parent)) as parent,
                result_file(parent, target.name, create=False) as stream,
            ):
                require(digest(stream.read()) == args["sha256"], "delivered report changed")
            if os.path.lexists(path):
                from .retirement import identity as token

                with protected_root(str(path.parent)):
                    require(token(path) == args["workspace"], "review workspace replaced")
                    path.rmdir()
            return {"path": str(target), "sha256": args["sha256"], "authority": False, "confirmed": True}
    with protected_root(coord) as root:
        require(root.parent.name == ".orchestration", "review contract required")
        dbfile = root / "review.sqlite3"
        for suffix in ("", "-shm", "-wal", "-journal"):
            path = root / (dbfile.name + suffix)
            if os.path.lexists(path):
                info = path.lstat()
                require(
                    stat.S_ISREG(info.st_mode)
                    and info.st_nlink == 1
                    and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                    "unsafe state",
                )
        if action == "open":
            packet, binding = initialize(root, dbfile, command)
        else:
            require(dbfile.is_file(), "unbound review")
        reading = action == "status"
        mode = "ro" if reading else "rw"
        with closing(sqlite3.connect(dbfile.as_uri() + "?mode=" + mode, uri=True)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN" if reading else "BEGIN IMMEDIATE")
            if action == "open":
                db.execute("CREATE TABLE IF NOT EXISTS stage(name TEXT PRIMARY KEY,sha TEXT NOT NULL)")
                require(snapshot(root, command) == packet["inventory"], "candidate changed")
                if db.execute("SELECT 1 FROM stage").fetchone():
                    require(
                        dict(db.execute("SELECT name,sha FROM stage")) == {"contract": binding}
                        and load(db, root, "contract") == {"settings": command, "packet": packet},
                        "different initialization",
                    )
                else:
                    save(db, root, "contract", {"settings": command, "packet": packet})
                return {
                    "binding": binding,
                    "identity": packet["identity"],
                    "mode": [packet["scope"], packet["disclosure"]],
                }
            require(
                not db.execute("SELECT 1 FROM sqlite_master WHERE name='consumed'").fetchone(),
                "review already consumed",
            )
            if action != "deliver":
                require(
                    not db.execute("SELECT 1 FROM sqlite_master WHERE name='releasing'").fetchone(),
                    "delivery cleanup pending",
                )
                return step(db, root, action, command, validate, render)
            info = dbfile.lstat()
            result = deliver(db, root, command)
        require(os.path.samestat(info, dbfile.lstat()), "review state replaced")
        require({p.name for p in root.iterdir()} == {dbfile.name}, "unowned files in review workspace")
        folder = root.lstat()
        dbfile.unlink()
    require(os.path.samestat(folder, root.lstat()), "private workspace replaced")
    root.rmdir()
    return result
