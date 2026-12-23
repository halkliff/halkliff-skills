"""Independent controller tests at the public JSON boundary, in disconnected checkouts."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_review_report import finding, review

ENTRY = Path(__file__).resolve().parents[1] / "skills/review-work/scripts/review.py"
MODES = (("full", "blind"), ("full", "staged"), ("targeted", "blind"), ("targeted", "staged"))
SOURCE = """class Panel:
    def __init__(self): self.live, self.value = True, 0
    def add(self):
        if not self.live: raise ValueError('closed')
        self.value+=1
    def close(self): self.live=False

def scale(n): return n * 2
"""
CASES = {"A": {"two": "1 0", "refusal": "closed 1"}, "B": {"quantity": "6"}}


def git(repo, *args, data=None):
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    return (
        subprocess.run(
            ["git", "--no-optional-locks", "-C", str(repo), *args],
            env=env,
            input=data,
            capture_output=True,
            check=True,
            timeout=20,
        )
        .stdout.decode()
        .strip()
    )


def isolated(base, source=SOURCE):
    author = base / "author"
    reviewer = base / "isolated"
    author.mkdir()
    git(author, "init", "-q")
    tree = git(author, "mktree", data=b"")
    head = git(
        author,
        "-c",
        "user.email=example@invalid.test",
        "-c",
        "user.name=Fixture",
        "commit-tree",
        tree,
        "-m",
        "Base",
    )
    git(author, "update-ref", "--no-deref", "HEAD", head)
    git(base, "clone", "--no-hardlinks", "--revision=" + head, "--quiet", str(author), str(reviewer))
    git(reviewer, "remote", "remove", "origin")
    for repo in (author, reviewer):
        (repo / "panel.py").write_bytes(source.encode())
    return author, reviewer, head


def settings(author, head, scope="full", disclosure="blind"):
    cfg = dict(
        id="audit",
        author_checkout=str(author),
        paths=["panel.py"],
        baseline=head,
        request="request-one",
        authority=dict(
            by="author", request="request-one", source="fixture order 1", scope=scope, disclosure=disclosure
        ),
        placement="two separate fixture roots",
        isolation=dict(source="fixture channels and custody", separated=True, contained=True),
        origin="controller",
        assessor="reader",
        adjudicator="challenger",
        standards=["Read panel.py and prove each case at the named function. No prior work."],
        criteria=dict(
            A=dict(
                description="One panel increments independently. After close, reject changes and retain value.",
                scope="Lifecycle",
                entry_point="Panel",
                cases=CASES["A"],
                source="order A",
            ),
            B=dict(
                description="Scale three by two",
                scope="Conversion",
                entry_point="scale",
                cases=CASES["B"],
                source="order B",
            ),
        ),
        dimensions=["Correctness"],
    )
    if scope == "targeted":
        cfg.update(scope=scope, targets=["A"])
    if disclosure == "staged":
        cfg.update(disclosure=disclosure)
    return cfg


def submission(packet, observed):
    data = review()
    data.update(
        candidate=packet["identity"]["candidate"],
        baseline=packet["inventory"]["base"],
        verdict="Incomplete",
        change_summary=["Panel lifecycle and numerical conversion."],
        requirements=[],
        checks=[],
    )
    data["verification"].update(
        summary="Compared the public transitions. Independent challenge pending.",
        complete=False,
        evidence=["native inspection"],
        environment="Isolated local exercise",
    )
    data["dimensions"][0].update(
        rationale="The named cases were examined individually.", evidence=["panel.py"]
    )
    observations = {}
    for key, rule in packet["criteria"].items():
        boundary = dict(scope=rule["scope"], entry_point=rule["entry_point"], identity=packet["identity"])
        source = "panel.py " + key
        cases = list(rule["cases"])
        data["requirements"].append(
            dict(
                id=key,
                description=rule["description"],
                status="met",
                evidence=[source],
                required_cases=cases,
                **boundary,
            )
        )
        data["checks"].append(
            dict(
                name=key,
                status="passed",
                required=True,
                evidence=[source],
                kind="assertion",
                coverage=[dict(requirement_id=key, cases=cases, **boundary)],
            )
        )
        observations[key] = {
            case: dict(actual=actual, source=source, check=key) for case, actual in observed[key].items()
        }
    return dict(
        assessor="reader",
        source="native assessor answer",
        exposure=[],
        report=data,
        observations=observations,
    )


def challenge(packet):
    return dict(
        evidence=["independent case analysis"],
        objections=[],
        exposure=[],
        challenged={
            key: {case: "challenged by separate reader" for case in rule["cases"]}
            for key, rule in packet["criteria"].items()
        },
        findings={},
        summary="Challenged all declared cases and reported blockers.",
        complete=True,
    )


class Controller(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="independent-")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.author, self.reviewer, self.head = isolated(self.base)
        self.index = 0

    def new(self, mode=MODES[0]):
        self.index += 1
        self.cfg = settings(self.author, self.head, *mode)
        self.cfg["id"] = "review" + str(self.index)
        self.coord = self.reviewer / ".orchestration" / self.cfg["id"]
        self.coord.mkdir(parents=True)
        self.binding = None

    def call(self, action, args=None, refusal=None, actor="controller"):
        payload = self.cfg if action == "open" else dict(binding=self.binding, actor=actor, args=args or {})
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(ENTRY), action, "--coord", str(self.coord)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            cwd=self.coord.parent if action == "deliver" else self.coord,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0 if refusal is None else 2, proc.stdout + proc.stderr)
        result = json.loads(proc.stdout)
        if refusal is not None:
            self.assertIn(refusal, result["refused"])
        return result

    def start(self, observed=CASES):
        receipt = self.call("open")
        self.binding = receipt["binding"]
        self.packet = self.call("packet", dict(recipient="reader"))
        self.assertEqual(receipt["mode"], [self.packet["scope"], self.packet["disclosure"]])
        self.assertEqual(
            self.packet["inventory"]["files"]["panel.py"]["sha256"],
            hashlib.sha256((self.author / "panel.py").read_bytes()).hexdigest(),
        )
        self.assertEqual(
            set(self.packet),
            {
                "identity",
                "inventory",
                "standards",
                "scope",
                "disclosure",
                "criteria",
                "dimensions",
                "threshold",
                "scoring",
            },
        )
        return submission(self.packet, observed), challenge(self.packet)

    def finish(self, assessment, objection):
        frozen = self.call("freeze", assessment)["frozen"]
        args = dict(
            adjudicator="challenger",
            source="separate review",
            frozen=frozen,
            comparison=None,
            challenge=objection,
        )
        comparison = dict(
            frozen=frozen, authorized_input="author memo", comparison="Earlier scores have no credit."
        )
        if self.packet["disclosure"] == "staged":
            self.call("adjudicate", args, "wrong comparison")
            args["comparison"] = self.call("compare", comparison)["comparison"]
        else:
            self.call("compare", comparison, "unavailable")
        return self.call("adjudicate", args)

    def publish(self, result):
        receipt = self.call("report", dict(decision=result["decision"], summary_source="summary"))
        self.assertEqual(receipt["verdict"], result["verdict"])
        return Path(receipt["path"]).read_text(encoding="utf-8")

    def blocker(self, key="F1"):
        return dict(
            finding(),
            id=key,
            kind="defect",
            title="Accepted after close",
            verified=True,
            confidence="confirmed",
            source="panel.py",
            evidence=["reproduction/1"],
            requirement_ids=["A"],
            blocking=True,
            expected="closed",
            observed="accepted",
            validation="add after close",
            fix="check liveness",
        )

    def test_challenged_blocker_and_scores_can_be_disproved_without_rewriting_the_freeze(self):
        self.new()
        assessment, record = self.start()
        assessment["report"]["findings"] = [self.blocker()]
        assessment["report"]["dimensions"][0]["score"] = 7
        assessment["report"]["overall_score"] = 8
        assessment["report"]["requirements"][0]["status"] = "unmet"
        correction = dict(reason="Wrong fixture", evidence=["closed 1 on exact panel"])
        record.update(
            findings={"F1": dict(upheld=False, source="recheck", **correction)},
            requirements={"A": dict(status="met", **correction)},
            dimensions={"Correctness": dict(score=9, **correction)},
            overall=dict(score=9, **correction),
        )
        result = self.finish(assessment, record)
        self.assertEqual(
            (result["verdict"], result["overall"], result["dimensions"][0]["score"]), ("Ready", 9, 9)
        )
        self.assertFalse(result["findings"])
        html = self.publish(result)
        for marker in ("F1", "Wrong fixture", "closed 1 on exact panel", "Accepted after close"):
            self.assertIn(marker, html)
        sha = self.call("status")["stages"]["independent"]
        (path,) = self.coord.glob("*-" + sha + ".txt")
        self.assertEqual(json.loads(path.read_bytes()), assessment)

    def test_new_blocker_requires_fresh_id_scope_and_causal_evidence(self):
        self.new(MODES[3])
        assessment, record = self.start()
        assessment["report"]["findings"] = [dict(finding(), requirement_ids=["A"])]
        frozen = self.call("freeze", assessment)["frozen"]
        comparison = self.call(
            "compare", dict(frozen=frozen, authorized_input="author", comparison="no change")
        )
        args = dict(
            adjudicator="challenger",
            source="independent replay",
            frozen=frozen,
            comparison=comparison["comparison"],
            challenge=record,
        )
        new = self.blocker("F2")
        for bad, refusal in (
            (dict(new, id="F1"), "duplicate"),
            (dict(new, requirement_ids=["B"]), "unknown requirement"),
            (dict(new, evidence=[]), "evidence"),
            (dict(new, requirement_ids=[]), "in scope"),
        ):
            record["additions"] = [bad]
            self.call("adjudicate", args, refusal)
        record["additions"] = [new]
        record["complete"] = False
        record["objections"] = ["Unrelated check outstanding"]
        result = self.call("adjudicate", args)
        self.assertEqual(result["verdict"], "Changes required")
        self.assertEqual(result["findings"][-1], new)
        html = self.publish(result)
        for marker in ("F2", "reproduction/1", "Unrelated check outstanding"):
            self.assertIn(marker, html)

    def test_missing_challenge_does_not_establish_a_shortfall(self):
        self.new()
        assessment, record = self.start()
        record.update(complete=False, challenged={}, objections=["Contradicted by replay"])
        assessment["report"]["overall_score"] = 7
        assessment["report"]["dimensions"][0]["score"] = 6
        assessment["report"]["requirements"][0]["status"] = "unmet"
        result = self.finish(assessment, record)
        self.assertEqual(result["verdict"], "Incomplete")
        self.assertIsNone(result["overall"])
        self.assertIsNone(result["dimensions"][0]["score"])
        self.assertIn("unverified", self.publish(result))
        self.new()
        assessment, record = self.start()
        assessment["report"]["findings"] = [self.blocker()]
        record["findings"]["F1"] = dict(upheld=False, source="unconfirmed")
        result = self.finish(assessment, record)
        self.assertEqual(result["verdict"], "Incomplete")
        self.assertIn("Unresolved blocker", " ".join(result["gaps"]))

    def test_explicit_failure_and_corrected_observations(self):
        self.new()
        assessment, record = self.start()
        assessment["report"]["requirements"][0]["status"] = "unmet"
        record.update(
            complete=False,
            requirements={"A": dict(status="unmet", reason="Missing refusal", evidence=["replay failed"])},
        )
        result = self.finish(assessment, record)
        self.assertEqual(result["verdict"], "Changes required")
        self.assertIn("replay failed", self.publish(result))
        self.new()
        assessment, record = self.start()
        record["proof"] = dict(
            reason="Completed replay",
            evidence=["isolated rerun"],
            observations=deepcopy(assessment["observations"]),
            checks=deepcopy(assessment["report"]["checks"]),
        )
        assessment["observations"]["A"].pop("refusal")
        assessment["report"]["checks"][0]["status"] = "not_run"
        result = self.finish(assessment, record)
        self.assertEqual(result["verdict"], "Ready")
        self.assertIn("Completed replay", self.publish(result))

    def test_reuse_requires_exact_revalidation_and_keeps_actual_identity(self):
        for match in (True, False):
            self.new()
            assessment, record = self.start()
            target = dict(self.packet["identity"])
            if not match:
                target["tree"] = "other"
            assessment["report"]["checks"][0]["coverage"][0].update(
                identity={"candidate": "earlier-revision"},
                reuse=dict(verified=True, target_identity=target, evidence=["replayed on current subject"]),
            )
            result = self.finish(assessment, record)
            self.assertEqual(result["verdict"], "Ready" if match else "Incomplete")
            self.assertIn("earlier-revision", self.publish(result))

    def test_late_material_input_supersedes_summary_and_withholds_exposed_assurance(self):
        self.new()
        result = self.finish(*self.start())
        self.assertEqual(result["verdict"], "Ready")
        change = dict(
            decision=result["decision"],
            summary_source="summary",
            source="late receipt",
            exposure=[],
            objections=["A newly disputed result"],
        )
        self.call("checkpoint", change, "original review controller", actor="reader")
        revised = self.call("checkpoint", change)
        self.assertEqual(revised["verdict"], "Incomplete")
        self.call(
            "report", dict(decision=result["decision"], summary_source="summary"), "wrong review decision"
        )
        self.call("checkpoint", change, "wrong review decision")
        change.update(
            decision=revised["decision"],
            source="second receipt",
            objections=[],
            exposure=["Previous judgment leaked"],
        )
        final = self.call("checkpoint", change)
        self.assertNotEqual(revised["decision"], final["decision"])
        self.assertEqual(final["verdict"], "Incomplete")
        html = self.publish(final)
        for marker in (
            "Previous judgment leaked",
            "A newly disputed result",
            result["decision"],
            "late receipt",
        ):
            self.assertIn(marker, html)
        self.call("checkpoint", dict(change, decision=final["decision"]), "already published")

    def test_retry_interrupted_open_is_bound_to_the_same_contract(self):
        script = """
import os, sys, runpy, linecache
pattern, entry = sys.argv[1:3]
def trace(frame,event,arg):
    if event == "line" and frame.f_code.co_filename.endswith("independent.py"):
        if pattern in linecache.getline(frame.f_code.co_filename,frame.f_lineno):
            os._exit(77)
    if event == "return" and frame.f_code.co_name == "run" and pattern == "after-commit":
        if frame.f_code.co_filename.endswith("independent.py") and isinstance(arg,dict): os._exit(77)
    return trace
sys.argv=sys.argv[2:]
sys.settrace(trace)
runpy.run_path(entry, run_name="__main__")
"""
        for pattern in ("reading = action", "INSERT INTO stage", "after-commit"):
            self.new()
            proc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    script,
                    pattern,
                    str(ENTRY),
                    "open",
                    "--coord",
                    str(self.coord),
                ],
                input=json.dumps(self.cfg).encode(),
                capture_output=True,
                cwd=self.coord,
                timeout=45,
            )
            self.assertEqual(proc.returncode, 77, proc.stdout + proc.stderr)
            self.assertTrue((self.coord / "review.sqlite3").exists())
            self.cfg["standards"] = ["changed"]
            self.call("open", refusal="different initialization")
            self.cfg["standards"] = settings(self.author, self.head)["standards"]
            self.start()
            self.assertEqual(self.binding, self.call("open")["binding"])
            self.assertEqual(self.call("status")["stages"], {"contract": self.binding})
        self.new()
        (self.coord / "review.sqlite3").touch()
        self.call("open", refusal="fresh review")

    def test_independent_completion_resolves_only_named_objections(self):
        for unresolved in (False, True):
            self.new()
            frozen, record = self.start()
            report = frozen["report"]
            report["findings"] = [self.blocker()]
            objections = ["F1 calls after close"]
            if unresolved:
                objections.append("Another material objection")
            report["verification"].update(complete=False, unresolved_material_objections=objections)
            record["findings"]["F1"] = dict(
                upheld=False,
                source="separate reproduction",
                reason="Different file",
                evidence=["closed 1 with both nodes"],
            )
            record["proof"] = dict(
                reason="Missing refusal supplied",
                evidence=["installed panel"],
                checks=deepcopy(report["checks"]),
                observations=deepcopy(frozen["observations"]),
            )
            del frozen["observations"]["A"]["refusal"]
            record["resolutions"] = [
                dict(
                    objection=0,
                    reason="Exact revision refused the call",
                    evidence=["both live instances rechecked"],
                )
            ]
            result = self.finish(frozen, record)
            self.assertEqual(result["verdict"], "Incomplete" if unresolved else "Ready")
            self.assertEqual(any("Another material" in gap for gap in result["gaps"]), unresolved)
            self.assertNotIn("F1 calls after close", " ".join(result["gaps"]))
            html = self.publish(result)
            for marker in ("F1 calls after close", "both live instances rechecked", "Exact revision refused"):
                self.assertIn(marker, html)

    def test_required_proof_cannot_be_renamed_retyped_or_thinned(self):
        self.new()
        frozen, record = self.start()
        report = frozen["report"]
        report["checks"][0]["status"] = "failed"
        report["checks"].append(
            dict(
                name="duration", required=True, kind="measurement", status="not_run", coverage=[], evidence=[]
            )
        )
        report["verification"]["complete"] = False
        sha = self.call("freeze", frozen)["frozen"]
        args = dict(
            adjudicator="challenger",
            source="independent replay",
            frozen=sha,
            comparison=None,
            challenge=record,
        )
        for label in ("measurement", "narrower", "boundary", "dropped", "rename", "retype"):
            checks = deepcopy(report["checks"])
            original = checks[0]
            other = deepcopy(original)
            other.update(name="extra", status="passed")
            checks.append(other)
            original.update(status="passed")
            if label == "retype":
                checks[2].update(kind="assertion", status="passed", evidence=["different obligation"])
            elif label == "rename":
                original.update(name="another name")
            elif label == "measurement":
                original.update(kind="measurement", status="recorded", evidence=["process duration"])
            elif label == "narrower":
                original["coverage"][0]["cases"] = ["two"]
            elif label == "boundary":
                original["coverage"][0]["entry_point"] = "another panel"
            else:
                original["required"] = False
            observations = deepcopy(frozen["observations"])
            for fact in observations["A"].values():
                fact["check"] = "extra"
            record["proof"] = dict(
                reason="Alternate receipt", evidence=["replacement"], checks=checks, observations=observations
            )
            self.call("adjudicate", args, "required proof changed")
        record["resolutions"] = [dict(objection=0, reason="misdirected", evidence=["reply"])]
        record.pop("proof")
        self.call("adjudicate", args, "unknown objection")
        record.pop("resolutions")
        decision = self.call("adjudicate", args)
        self.assertEqual(decision["verdict"], "Incomplete")
        self.assertIn("failed", self.publish(decision))

    def test_coverage_preserves_additional_facts_but_checks_each_required_fact(self):
        for mode in ("extra", "missing", "wrong"):
            self.new()
            if mode != "extra":
                self.cfg["package"] = "expected"
            frozen, record = self.start()
            target = dict(self.packet["identity"], package="observed")
            if mode == "missing":
                target.pop("package")
            first, second = frozen["report"]["checks"]
            first["coverage"][0]["identity"] = target
            second["coverage"][0].update(
                identity={"candidate": "previous"},
                reuse=dict(verified=True, target_identity=target, evidence=["isolated rerun"]),
            )
            result = self.finish(frozen, record)
            self.assertEqual(result["verdict"], "Ready" if mode == "extra" else "Incomplete")
            html = self.publish(result)
            if mode == "extra":
                self.assertIn("package=observed", html)
                self.assertIn("previous", html)
            else:
                for key in ("A", "B"):
                    self.assertIn(key + " has no matching assertion", " ".join(result["gaps"]))

    def checkpoint(self, result, objection, *, withdrawn=(), standing=()):
        return dict(
            decision=result["decision"],
            summary_source="announced",
            source="independent receipt audit",
            objections=[objection],
            exposure=[],
            impact=dict(adjudicator="challenger", withdrawn=list(withdrawn), standing=list(standing)),
        )

    def assert_current(self, result, verdict, score):
        self.assertEqual(result["verdict"], verdict)
        self.assertEqual(result["overall"], score)
        label = "unassessed" if score is None else f"{score}/10"
        self.assertIn(f"Current verdict · {verdict} · Overall quality {label}", result["summary"])
        receipt = self.call("report", dict(decision=result["decision"], summary_source="current summary"))
        self.assertEqual(
            (receipt["decision"], receipt["verdict"], receipt["overall"]),
            (result["decision"], verdict, score),
        )
        doc = Path(receipt["path"])
        self.assertEqual(hashlib.sha256(doc.read_bytes()).hexdigest(), receipt["sha256"])
        html = doc.read_text(encoding="utf-8")
        self.assertIn(f"Recorded verdict</p><strong>{verdict}</strong>", html)
        rendered = "Not assessed" if score is None else f"{score}<span> / 10</span>"
        self.assertIn(f'Overall quality</p><p class="score">{rendered}</p>', html)
        (file,) = self.coord.glob("*-" + result["decision"] + ".txt")
        record = json.loads(file.read_bytes())
        self.assertEqual(record["report"]["overall_score"], score)
        self.assertEqual(record["report"]["verification"]["summary"], result["summary"])
        self.assertFalse(result["verification"]["complete"])
        for group in ("findings", "dimensions", "requirements", "checks", "calibration", "verification"):
            self.assertEqual(record["report"][group], result[group])
        return html

    def test_favorable_score_uses_its_own_receipt_with_or_without_a_surviving_failure(self):
        for extra in (False, True):
            for shared in (True, False):
                self.new()
                frozen, challenge = self.start()
                challenge["additions"] = [dict(self.blocker(), evidence=["bad"])]
                if extra:
                    challenge["additions"].append(dict(self.blocker("F2"), evidence=["good"]))
                challenge["overall"] = dict(
                    score=9, reason="Receipt audit", evidence=["bad" if shared else "independent"]
                )
                before = self.finish(frozen, challenge)
                self.assertEqual(before["verdict"], "Changes required")
                standing = (
                    [dict(kind="finding", id="F2", reason="Different reproduction", evidence=["good"])]
                    if extra
                    else []
                )
                args = self.checkpoint(before, "Wrong revision", withdrawn=["bad"], standing=standing)
                updated = self.call("checkpoint", args)
                self.call(
                    "report",
                    dict(decision=before["decision"], summary_source="stale"),
                    "wrong review decision",
                )
                self.assert_current(
                    updated, "Changes required" if extra else "Incomplete", None if shared else 9
                )

    def test_custom_review_scale_and_withdrawn_top_proof(self):
        self.new()
        self.cfg["threshold"] = 5
        self.call("open", refusal="conflicts")
        plan = dict(
            plan="author/acceptance",
            good_from=5,
            bands={"0-4": "rework", "5-9": "good", "10": "exceptional"},
            top_proof={"journey": "interaction paths", "model": "invariants"},
        )
        self.cfg["scoring"] = plan
        frozen, challenge = self.start()
        self.assertEqual(self.packet["scoring"], plan)
        report = frozen["report"]
        report.update(threshold=5, overall_score=5)
        report["dimensions"][0].update(score=10, evidence=["journey: click and close"])
        self.call("freeze", frozen, "agreed proof")
        report["dimensions"][0]["evidence"].append("model: closed is immutable")
        result = self.finish(frozen, challenge)
        self.assertEqual((result["verdict"], result["overall"]), ("Ready", 5))
        standing = [
            dict(
                kind="dimension",
                id=report["dimensions"][0]["name"],
                evidence=["journey: click and close"],
                reason="journey still passes",
            )
        ]
        after = self.call(
            "checkpoint",
            self.checkpoint(
                result, "model withdrawn", withdrawn=["model: closed is immutable"], standing=standing
            ),
        )
        self.assertIsNone(after["dimensions"][0]["score"])

    def test_all_judgments_require_independently_sufficient_support_after_withdrawal(self):
        for survives in (False, True):
            self.new()
            frozen, challenge = self.start()
            report = frozen["report"]
            refs = ["shared", "remaining"]
            report["verification"]["unresolved_material_objections"] = ["Uncertain lifecycle"]
            challenge["resolutions"] = [dict(objection=0, reason="Audit", evidence=refs)]
            report["findings"] = [
                self.blocker("F0"),
                dict(self.blocker("F1"), blocking=False, in_scope=False, evidence=refs),
            ]
            challenge["findings"]["F0"] = dict(
                upheld=False, source="rebuttal", reason="Wrong fixture", evidence=refs
            )
            challenge["additions"] = [
                dict(self.blocker("F2"), evidence=refs),
                dict(self.blocker("F3"), evidence=["other"]),
            ]
            report["calibration"] = dict(status="passed", evidence=refs)
            report["requirements"][0]["evidence"] = refs
            report["checks"][0]["evidence"] = refs
            for fact in frozen["observations"]["A"].values():
                fact["source"] = "remaining"
            report["checks"].append(
                dict(
                    name="Timing",
                    status="recorded",
                    required=False,
                    kind="measurement",
                    coverage=[],
                    evidence=refs,
                )
            )
            report["dimensions"][0].update(score=9, evidence=refs)
            report["dimensions"].append(
                dict(name="Clarity", score=6, critical=False, evidence=refs, rationale="Advice only")
            )
            frozen["overall_evidence"] = refs
            challenge["requirements"] = {
                "B": dict(status="unmet", reason="Missing conversion", evidence=refs)
            }
            before = self.finish(frozen, challenge)
            self.assertEqual(before["verdict"], "Changes required")
            keys = {
                ("resolution", "0"),
                ("rejection", "F0"),
                ("finding", "F1"),
                ("finding", "F2"),
                ("calibration", "calibration"),
                ("requirement", "A"),
                ("requirement", "B"),
                ("check", "A"),
                ("check", "Timing"),
                ("dimension", "Correctness"),
                ("dimension", "Clarity"),
                ("overall", "overall"),
            }
            self.assertEqual(
                {(x["kind"], x["id"]) for x in before["judgments"] if "shared" in x["evidence"]}, keys
            )
            standing = [dict(kind="finding", id="F3", evidence=["other"], reason="Unrelated failure")]
            if survives:
                standing.extend(
                    dict(kind=k, id=i, evidence=["remaining"], reason="Independent repeat suffices")
                    for k, i in sorted(keys)
                )
            after = self.call(
                "checkpoint",
                self.checkpoint(before, "One receipt withdrawn", withdrawn=["shared"], standing=standing),
            )
            self.assertEqual(
                [x["status"] for x in after["requirements"]],
                ["met", "unmet"] if survives else ["unverified", "unverified"],
            )
            self.assertEqual([x["score"] for x in after["dimensions"]], [9, 6] if survives else [None, None])
            self.assertEqual([x["verified"] for x in after["findings"]], [survives, survives, True])
            self.assertEqual(
                [x["status"] for x in after["checks"]],
                ["passed", "passed", "recorded"] if survives else ["unverified", "passed", "unverified"],
            )
            self.assertEqual(after["calibration"]["status"], "passed" if survives else "uncalibrated")
            self.assertEqual({x["id"] for x in after["grounds"]}, {"B", "F2", "F3"} if survives else {"F3"})
            self.assertFalse(any("shared" in x["evidence"] for x in after["judgments"]))
            for marker in ("Reopened allegation F0", "Uncertain lifecycle"):
                self.assertEqual(marker in " ".join(after["gaps"]), not survives)
            self.assert_current(after, "Changes required", 9 if survives else None)

    def test_positive_corroboration_never_becomes_a_blocker_and_cannot_be_restored(self):
        self.new()
        frozen, challenge = self.start()
        challenge.update(
            overall=dict(score=9, evidence=["one", "two"], reason="Two independent audits"),
            dimensions={"Correctness": dict(score=8, evidence=["one", "two"], reason="Failed on each run")},
        )
        before = self.finish(frozen, challenge)
        keep = [
            dict(kind=kind, id=key, evidence=["two"], reason="Independent replay")
            for kind, key in (("overall", "overall"), ("dimension", "Correctness"))
        ]
        first = self.call(
            "checkpoint", self.checkpoint(before, "Bad first run", withdrawn=["one"], standing=keep)
        )
        self.assertEqual(
            (first["verdict"], first["overall"], first["dimensions"][0]["score"]), ("Changes required", 9, 8)
        )
        self.assertEqual([x["kind"] for x in first["grounds"]], ["dimension"])
        second = self.call("checkpoint", self.checkpoint(first, "Critical score disputed", standing=keep[:1]))
        self.assertEqual(
            (second["verdict"], second["overall"], second["dimensions"][0]["score"]), ("Incomplete", 9, None)
        )
        self.call(
            "checkpoint", self.checkpoint(second, "Restore", standing=keep), "unknown or duplicate ground"
        )
        last = self.call("checkpoint", self.checkpoint(second, "Second run withdrawn", withdrawn=["two"]))
        self.assert_current(last, "Incomplete", None)

    def test_withdrawal_follows_observation_reuse_and_declared_dependencies(self):
        for direct in (False, True):
            self.new()
            frozen, challenge = self.start()
            report = frozen["report"]
            coverage = report["checks"][0]["coverage"][0]
            target = deepcopy(coverage["identity"])
            if not direct:
                coverage["identity"] = dict(target, candidate="older")
            coverage["reuse"] = dict(verified=True, target_identity=target, evidence=["mapping"])
            challenge["dependencies"] = [
                dict(
                    judgment=dict(kind="overall", id="overall"),
                    requires=dict(kind="dimension", id="Correctness"),
                ),
                dict(
                    judgment=dict(kind="dimension", id="Correctness"),
                    requires=dict(kind="requirement", id="A"),
                ),
            ]
            before = self.finish(frozen, challenge)
            self.assertEqual(before["verdict"], "Ready")
            after = self.call("checkpoint", self.checkpoint(before, "Not equivalent", withdrawn=["mapping"]))
            self.assertFalse(after["checks"][0]["coverage"][0]["reuse"]["verified"])
            self.assertEqual(after["requirements"][0]["status"], "met" if direct else "unverified")
            self.assertEqual(after["requirements"][1]["status"], "met")
            self.assertEqual(after["dimensions"][0]["score"], 9 if direct else None)
            self.assert_current(after, "Incomplete", 9 if direct else None)

    @staticmethod
    def depends(kind, label, needed_kind, needed_label):
        return dict(judgment=dict(kind=kind, id=label), requires=dict(kind=needed_kind, id=needed_label))

    def test_scores_require_current_proof_regardless_of_the_initial_label(self):
        for initial in ("met", "unverified", "unmet"):
            with self.subTest(initial=initial):
                self.new()
                frozen, record = self.start()
                del frozen["observations"]["A"]["refusal"]
                report = frozen["report"]
                report["requirements"][0]["status"] = initial
                report["dimensions"].append(
                    dict(
                        name="Two panels",
                        score=9,
                        critical=False,
                        rationale="Isolated add",
                        evidence=["two panel replay"],
                    )
                )
                record["dependencies"] = [
                    self.depends("overall", "overall", "dimension", "Correctness"),
                    self.depends("dimension", "Correctness", "requirement", "A"),
                    self.depends("dimension", "Two panels", "observation", '["A","two"]'),
                ]
                result = self.finish(frozen, record)
                self.assertEqual([r["status"] for r in result["requirements"]], ["unverified", "met"])
                self.assertEqual([d["score"] for d in result["dimensions"]], [None, 9])
                support = {(j["kind"], j["id"]) for j in result["judgments"]}
                self.assertNotIn(("requirement", "A"), support)
                self.assertIn(("dimension", "Two panels"), support)
                self.assertIn(("requirement", "B"), support)
                html = self.assert_current(result, "Incomplete", None)
                self.assertIn('<h3>Correctness</h3><p class="score">Not assessed', html)

    def case_scores(self, record, report, prerequisite="observation"):
        for label in ("Two panels", "Derived", "Conversion"):
            report["dimensions"].append(
                dict(name=label, score=9, critical=False, rationale=label, evidence=[label + " analysis"])
            )
        record["dependencies"] = [
            self.depends("dimension", "Correctness", "requirement", "A"),
            self.depends("dimension", "Two panels", prerequisite, '["A","two"]'),
            self.depends("dimension", "Derived", "dimension", "Two panels"),
            self.depends("overall", "overall", "dimension", "Derived"),
            self.depends("dimension", "Conversion", "observation", '["B","quantity"]'),
        ]

    def assert_case_scores(self, result, score):
        self.assertEqual([d["score"] for d in result["dimensions"]], [None, score, score, 9])
        self.assertEqual([r["status"] for r in result["requirements"]], ["unverified", "met"])
        supported = {(j["kind"], j["id"]) for j in result["judgments"]}
        for kind in ("observation", "challenge"):
            self.assertEqual((kind, '["A","two"]') in supported, score is not None)
            self.assertIn((kind, '["B","quantity"]'), supported)
        html = self.assert_current(result, "Incomplete", score)
        label = "Not assessed" if score is None else "9<span> / 10</span>"
        for name in ("Two panels", "Derived"):
            self.assertIn(f'<h3>{name}</h3><p class="score">{label}</p>', html)

    def test_assigned_case_needs_its_own_observation_and_independent_challenge(self):
        for missing in ("neither", "challenge", "observation"):
            with self.subTest(missing=missing):
                self.new()
                frozen, record = self.start()
                frozen["report"]["requirements"][0]["status"] = "unverified"
                del frozen["observations"]["A"]["refusal"]
                if missing == "challenge":
                    del record["challenged"]["A"]["two"]
                if missing == "observation":
                    del frozen["observations"]["A"]["two"]
                prerequisite = "challenge" if missing == "observation" else "observation"
                self.case_scores(record, frozen["report"], prerequisite)
                result = self.finish(frozen, record)
                self.assert_case_scores(result, 9 if missing == "neither" else None)
                if missing == "challenge":
                    self.assertEqual(result["checks"][0]["status"], "passed")
                    self.assertIn("two", result["checks"][0]["coverage"][0]["cases"])

    def test_lost_case_challenge_withholds_even_explicitly_retained_scores(self):
        self.new()
        frozen, record = self.start()
        self.case_scores(record, frozen["report"])
        record["challenged"]["A"]["two"] = "independent isolation check"
        first = self.finish(frozen, record)
        self.assertEqual((first["verdict"], first["overall"]), ("Ready", 9))
        standing = [
            dict(j, reason="Receipt still present")
            for j in first["judgments"]
            if j["kind"] in ("dimension", "overall", "observation")
        ]
        later = self.call(
            "checkpoint",
            self.checkpoint(
                first,
                "Panel isolation challenge withdrawn",
                withdrawn=["independent isolation check"],
                standing=standing,
            ),
        )
        self.assert_case_scores(later, None)
        self.assertEqual(later["checks"], first["checks"])
        (file,) = self.coord.glob("*-" + first["decision"] + ".txt")
        self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), first["decision"])
        self.assertEqual(json.loads(file.read_bytes())["report"]["overall_score"], 9)

    def test_corrected_case_requires_independent_challenge_until_publication(self):
        for missing in ("challenge", "correction", "neither"):
            with self.subTest(missing=missing):
                self.new()
                frozen, record = self.start()
                self.case_scores(record, frozen["report"])
                frozen["report"]["requirements"][0]["status"] = "unverified"
                corrected = deepcopy(frozen["observations"])
                del frozen["observations"]["A"]["two"]
                record["proof"] = dict(
                    reason="Reproduce on separate panels",
                    evidence=["new run"],
                    checks=deepcopy(frozen["report"]["checks"]),
                    observations=corrected,
                )
                if missing == "challenge":
                    del record["challenged"]["A"]["two"]
                result = self.finish(frozen, record)
                if missing == "correction":
                    self.assertEqual(result["overall"], 9)
                    result = self.call(
                        "checkpoint",
                        self.checkpoint(result, "Cannot reproduce the new run", withdrawn=["new run"]),
                    )
                self.assert_case_scores(result, 9 if missing == "neither" else None)

    def test_dependencies_need_an_applicable_execution_and_a_resolved_finding(self):
        self.new()
        frozen, record = self.start()
        report = frozen["report"]
        report["findings"] = [self.blocker(), self.blocker("pending")]
        record["findings"]["F1"] = dict(upheld=False, source="Conflicting replay")
        historical = deepcopy(report["checks"][0])
        historical.update(name="previous", required=False)
        mapping = dict(verified=True, target_identity={"candidate": "other"}, evidence=["different target"])
        historical["coverage"][0].update(identity={"candidate": "older"}, reuse=mapping)
        report["checks"].append(historical)
        for kind, label in (
            ("finding", "F1"),
            ("finding", "pending"),
            ("check", "previous"),
            ("reuse", '["previous","A"]'),
        ):
            report["dimensions"].append(
                dict(
                    name=label,
                    score=9,
                    critical=False,
                    evidence=["partial receipts"],
                    rationale="Secondary assessment",
                )
            )
            record.setdefault("dependencies", []).append(self.depends("dimension", label, kind, label))
        result = self.finish(frozen, record)
        self.assertEqual([d["score"] for d in result["dimensions"]], [9, None, None, None, None])
        self.assertEqual([f["verified"] for f in result["findings"]], [False, False])
        self.assertEqual(result["checks"][-1], historical)
        self.assertEqual([r["status"] for r in result["requirements"]], ["met", "met"])
        self.assert_current(result, "Incomplete", 9)

    def test_partial_receipts_cannot_support_other_judgments(self):
        self.new()
        frozen, record = self.start()
        report = frozen["report"]
        report["dimensions"][0]["score"] = None
        report["calibration"] = dict(status="uncalibrated", evidence=["partial campaign"])
        report["findings"] = [
            dict(self.blocker(), blocking=False, verified=False, confidence="provisional"),
            self.blocker("dependent"),
            self.blocker("separate"),
        ]
        record["findings"] = {k: dict(upheld=True, source="repeat") for k in ("dependent", "separate")}
        report["checks"][0]["coverage"][0]["reuse"] = dict(
            verified=False, target_identity=self.packet["identity"], evidence=["unconfirmed map"]
        )
        record["dependencies"] = [
            self.depends("overall", "overall", "dimension", "Correctness"),
            self.depends("finding", "dependent", "calibration", "calibration"),
            self.depends("requirement", "A", "finding", "F1"),
        ]
        for name, status in (
            ("skipped", "not_run"),
            ("unknown", "unverified"),
            ("failure", "failed"),
            ("timing", "recorded"),
        ):
            report["checks"].append(
                dict(
                    name=name,
                    status=status,
                    kind="measurement" if name == "timing" else "assertion",
                    required=False,
                    coverage=[],
                    evidence=["execution notes"],
                )
            )
            record["dependencies"].append(self.depends("dimension", name, "check", name))
        record["dependencies"].append(self.depends("dimension", "reuse", "reuse", '["A","A"]'))
        for label in ("skipped", "unknown", "failure", "timing", "reuse"):
            report["dimensions"].append(
                dict(
                    name=label,
                    score=7,
                    critical=False,
                    evidence=["notes"],
                    rationale="Supplementary observation",
                )
            )
        result = self.finish(frozen, record)
        self.assertEqual([d["score"] for d in result["dimensions"]], [None, None, None, 7, 7, None])
        self.assertEqual([r["status"] for r in result["requirements"]], ["unverified", "met"])
        self.assertEqual([j["id"] for j in result["grounds"]], ["separate"])
        self.assertEqual([f["verified"] for f in result["findings"]], [False, False, True])
        self.assert_current(result, "Changes required", None)

    def test_corrected_prerequisite_supports_scores_only_until_its_proof_is_lost(self):
        self.new()
        frozen, record = self.start()
        frozen["report"]["requirements"][0]["status"] = "unverified"
        original = deepcopy(frozen["observations"])
        del frozen["observations"]["A"]["refusal"]
        record["proof"] = dict(
            reason="Replay after close",
            evidence=["replacement"],
            checks=deepcopy(frozen["report"]["checks"]),
            observations=original,
        )
        record["requirements"] = {
            "A": dict(status="met", reason="Confirmed both cases", evidence=["independent replay"])
        }
        record["dependencies"] = [
            self.depends("dimension", "Correctness", "requirement", "A"),
            self.depends("overall", "overall", "dimension", "Correctness"),
        ]
        first = self.finish(frozen, record)
        self.assertEqual((first["verdict"], first["overall"]), ("Ready", 9))
        keep = [
            dict(j, reason="Unchanged score receipt")
            for j in first["judgments"]
            if j["kind"] in ("dimension", "overall")
        ]
        after = self.call(
            "checkpoint", self.checkpoint(first, "Replay invalid", withdrawn=["replacement"], standing=keep)
        )
        self.assertEqual([r["status"] for r in after["requirements"]], ["unverified", "met"])
        self.assertIsNone(after["dimensions"][0]["score"])
        self.assert_current(after, "Incomplete", None)

    def test_confirmed_failure_can_support_zero_until_its_last_receipt_is_lost(self):
        self.new()
        frozen, record = self.start()
        frozen["report"]["requirements"][0]["status"] = "unverified"
        del frozen["observations"]["A"]["refusal"]
        record["requirements"] = {
            "A": dict(status="unmet", reason="Closed action ran", evidence=["trace", "replay"])
        }
        record["dimensions"] = {
            "Correctness": dict(score=0, reason="Closed action ran", evidence=["analysis"])
        }
        record["overall"] = dict(score=0, reason="Essential guarantee violated", evidence=["impact"])
        record["dependencies"] = [
            self.depends("dimension", "Correctness", "requirement", "A"),
            self.depends("overall", "overall", "dimension", "Correctness"),
        ]
        first = self.finish(frozen, record)
        keep = [dict(j, reason="Still demonstrated") for j in first["grounds"] if j["kind"] != "requirement"]
        self.assertEqual(len(keep), 2)
        survivor = dict(
            kind="requirement", id="A", evidence=["replay"], reason="Independent replay shows violation"
        )
        second = self.call(
            "checkpoint",
            self.checkpoint(first, "Trace disputed", withdrawn=["trace"], standing=keep + [survivor]),
        )
        for result in (first, second):
            self.assertEqual((result["verdict"], result["overall"]), ("Changes required", 0))
            self.assertEqual(result["dimensions"][0]["score"], 0)
            self.assertEqual(result["requirements"][0]["status"], "unmet")
        last = self.call(
            "checkpoint", self.checkpoint(second, "Replay disputed", withdrawn=["replay"], standing=keep)
        )
        self.assertEqual(last["grounds"], [])
        self.assertIsNone(last["dimensions"][0]["score"])
        self.assert_current(last, "Incomplete", None)

    def test_first_decision_requires_each_observation_and_challenge_before_credit(self):
        for case in ("missing", "unchallenged", "conflicting", "elsewhere", "complete", "failure"):
            with self.subTest(case=case):
                self.new()
                frozen, challenge = self.start()
                fact = frozen["observations"]["A"]
                if case == "missing":
                    del fact["refusal"]
                elif case == "unchallenged":
                    del challenge["challenged"]["A"]["refusal"]
                elif case in {"conflicting", "failure"}:
                    fact["refusal"]["actual"] = "allowed after close"
                elif case == "elsewhere":
                    fact["refusal"]["source"] = "another panel"
                if case == "failure":
                    challenge["requirements"] = {
                        "A": dict(
                            status="unmet",
                            reason="Accepted a change after close",
                            evidence=["independent replay"],
                        )
                    }
                challenge["dependencies"] = [
                    dict(
                        judgment=dict(kind="dimension", id="Correctness"),
                        requires=dict(kind="requirement", id="A"),
                    ),
                    dict(
                        judgment=dict(kind="overall", id="overall"),
                        requires=dict(kind="dimension", id="Correctness"),
                    ),
                ]
                result = self.finish(frozen, challenge)
                expected, verdict = {
                    "complete": ("met", "Ready"),
                    "failure": ("unmet", "Changes required"),
                }.get(case, ("unverified", "Incomplete"))
                self.assertEqual([r["status"] for r in result["requirements"]], [expected, "met"])
                self.assertEqual(result["verdict"], verdict)
                supported = {(j["kind"], j["id"]) for j in result["judgments"]}
                self.assertIn(("requirement", "B"), supported)
                if expected == "unverified":
                    self.assertNotIn(("requirement", "A"), supported)
                    self.assertIsNone(result["dimensions"][0]["score"])
                    self.assertIsNone(result["overall"])
                    self.assertIn(
                        "Current verdict · Incomplete · Overall quality unassessed", result["summary"]
                    )
                    self.assertFalse(result["verification"]["complete"])
                    after = self.call("checkpoint", self.checkpoint(result, "Requested further inspection"))
                    self.assertEqual(after["requirements"], result["requirements"])
                    self.assertIsNone(after["overall"])
                else:
                    self.assertIn(("requirement", "A"), supported)
                (saved,) = self.coord.glob("*-" + result["decision"] + ".txt")
                self.assertEqual(
                    json.loads(saved.read_bytes())["report"]["requirements"], result["requirements"]
                )
                html = self.publish(after if expected == "unverified" else result)
                row = html.split('<th scope="row">A</th>')[1].split("</tr>")[0]
                self.assertIn(">" + expected + "</span>", row)

    def test_confirmed_violation_and_unverified_neighbor_survive_only_on_current_evidence(self):
        broken = SOURCE.replace("        if not self.live: raise ValueError('closed')\n", "")
        for checkout in (self.author, self.reviewer):
            (checkout / "panel.py").write_text(broken, encoding="utf-8")
        program = (
            broken
            + """
p = Panel()
p.add()
assert p.value == 1
p.close()
p.add()
print(p.value, scale(3))
"""
        )
        self.new()
        observed = subprocess.check_output(
            [sys.executable, "-I", "-B", "-"], input=program, text=True, cwd=self.coord, timeout=15
        ).strip()
        self.assertEqual(observed, "2 6")
        self.cfg["criteria"]["C"] = dict(
            description="Closing a panel twice preserves the value.",
            scope="Lifecycle",
            entry_point="Panel",
            cases={"repeat": "closed 1"},
            source="order C",
        )
        frozen, challenge = self.start({"A": {"refusal": observed}, "B": CASES["B"], "C": {}})
        frozen["report"]["checks"][0]["status"] = "failed"
        challenge["requirements"] = {
            "A": dict(status="unmet", reason="After close the value increased", evidence=["replay", "trace"])
        }
        challenge["dependencies"] = [
            dict(judgment=dict(kind="requirement", id="C"), requires=dict(kind="requirement", id="A"))
        ]
        first = self.finish(frozen, challenge)
        still_failed = self.call(
            "checkpoint",
            self.checkpoint(
                first,
                "Trace withdrawn",
                withdrawn=["trace"],
                standing=[
                    dict(
                        kind="requirement",
                        id="A",
                        evidence=["replay"],
                        reason="Replay alone shows the change",
                    )
                ],
            ),
        )
        for decision in (first, still_failed):
            self.assertEqual(decision["verdict"], "Changes required")
            self.assertEqual([r["status"] for r in decision["requirements"]], ["unmet", "met", "unverified"])
            self.assertIn("lacks the observation for two", " ".join(decision["gaps"]))
        last = self.call(
            "checkpoint", self.checkpoint(still_failed, "Replay disqualified", withdrawn=["replay"])
        )
        self.assertEqual([r["status"] for r in last["requirements"]], ["unverified", "met", "unverified"])
        self.assertEqual(last["verdict"], "Incomplete")
        self.assertFalse(last["grounds"])
        self.assertIn("Replay disqualified", self.publish(last))

    def test_missing_observation_withdraws_current_credit_without_rewriting_history(self):
        self.new()
        frozen, challenge = self.start()
        report = frozen["report"]
        report["requirements"][0]["evidence"] = ["summary pointer"]
        report["checks"][0]["evidence"] += ["other case"]
        challenge["dependencies"] = [
            dict(judgment=dict(kind="overall", id="overall"), requires=dict(kind="requirement", id="A"))
        ]
        before = self.finish(frozen, challenge)
        keep = [dict(kind="check", id="A", evidence=["other case"], reason="Still passed for the other case")]
        after = self.call(
            "checkpoint",
            self.checkpoint(before, "Actual observation lost", withdrawn=["panel.py A"], standing=keep),
        )
        self.assertEqual(after["requirements"][0]["status"], "unverified")
        self.assertEqual(after["requirements"][1]["status"], "met")
        self.assert_current(after, "Incomplete", None)
        self.assertEqual(after["checks"][0]["status"], "unverified")
        self.assertEqual(after["checks"][0]["coverage"][0]["cases"], [])
        (file,) = self.coord.glob("*-" + before["decision"] + ".txt")
        previous = json.loads(file.read_bytes())["report"]
        self.assertEqual((previous["overall_score"], previous["verdict"]), (9, "Ready"))

    def overlap(self, *, original=False):
        self.new()
        frozen, record = self.start()
        report = frozen["report"]
        a = report["checks"][0]
        a["evidence"] = ["old"]
        if not original:
            a["coverage"][0]["cases"] = ["two"]
        other = deepcopy(a)
        other.update(name="refusal-check", evidence=["independent"])
        other["coverage"][0]["cases"] = ["refusal"]
        report["checks"].insert(1, other)
        report["requirements"][0]["evidence"] = ["assessment"]
        facts = frozen["observations"]["A"]
        facts["two"]["source"] = "old"
        facts["refusal"].update(check="refusal-check", source="independent")
        return frozen, record

    def assert_overlap(self, before, after, cases, *, met=True):
        self.call("report", dict(decision=before["decision"], summary_source="old"), "wrong review decision")
        self.assertEqual(
            [r["status"] for r in after["requirements"]], ["met" if met else "unverified", "met"]
        )
        html = self.assert_current(after, "Incomplete", 9)
        rendered = html.split('<section id="checks">')[1].split("</section>")[0]
        for check in after["checks"]:
            name = check["name"]
            claimed = check["coverage"][0]["cases"]
            self.assertCountEqual(claimed, cases[name], name)
            row = rendered.split(f'<th scope="row">{name}</th>')[1].split("</tr>")[0]
            for case in ("two", "refusal", "quantity"):
                self.assertEqual(f"<pre>{case}</pre>" in row, case in cases[name], (name, case))

    def test_overlapping_correction_cannot_borrow_the_selected_checks_proof(self):
        for original, fresh, withdrawals in (
            (False, True, ["repair", "fresh"]),
            (False, True, ["fresh"]),
            (False, True, ["repair"]),
            (False, False, ["repair"]),
            (True, True, ["repair", "fresh"]),
        ):
            frozen, record = self.overlap(original=original)
            checks = deepcopy(frozen["report"]["checks"])
            if not original:
                checks[0]["coverage"][0]["cases"].append("refusal")
            if fresh:
                checks[0]["evidence"].append("fresh")
            record["proof"] = dict(
                reason="Audit A on refusal",
                evidence=["repair"],
                checks=checks,
                observations=frozen["observations"],
            )
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            keep = [dict(kind="check", id="A", evidence=["old"], reason="Original run stands")]
            after = self.call(
                "checkpoint",
                self.checkpoint(before, "Correction disputed", withdrawn=withdrawals, standing=keep),
            )
            self.assertEqual(after["checks"], frozen["report"]["checks"])
            self.assertFalse(any(set(j["evidence"]) & set(withdrawals) for j in after["judgments"]))
            self.assert_overlap(
                before,
                after,
                {
                    "A": ["two", "refusal"] if original else ["two"],
                    "refusal-check": ["refusal"],
                    "B": ["quantity"],
                },
            )

    def test_blanket_support_needs_all_receipts_even_on_a_secondary_check(self):
        for second in (False, True):
            frozen, record = self.overlap(original=True)
            frozen["report"]["checks"][0]["evidence"].append("joint")
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            keep = [
                dict(kind="check", id="A", evidence=["old"], reason="Only two is independently supported")
            ]
            after = self.call(
                "checkpoint",
                self.checkpoint(before, "Joint support lost", withdrawn=["joint"], standing=keep),
            )
            self.assertEqual(after["checks"][0]["coverage"][0]["cases"], ["two"])
            if second:
                after = self.call(
                    "checkpoint", self.checkpoint(after, "Independent run lost", withdrawn=["independent"])
                )
            self.assert_overlap(
                before,
                after,
                {"A": ["two"], "refusal-check": [] if second else ["refusal"], "B": ["quantity"]},
                met=not second,
            )

    def test_alternate_claim_does_not_replace_the_missing_actual_observation(self):
        frozen, record = self.overlap(original=True)
        before = self.finish(frozen, record)
        self.assertEqual(before["verdict"], "Ready")
        after = self.call(
            "checkpoint", self.checkpoint(before, "Observed result withdrawn", withdrawn=["independent"])
        )
        self.assertEqual(after["checks"][0], frozen["report"]["checks"][0])
        self.assertFalse(any(j["kind"] == "observation" and "refusal" in j["id"] for j in after["judgments"]))
        self.assert_overlap(
            before, after, {"A": ["two", "refusal"], "refusal-check": [], "B": ["quantity"]}, met=False
        )

    def test_same_case_name_in_two_requirements_keeps_separate_receipts(self):
        self.new()
        self.cfg["criteria"]["B"]["cases"] = {"refusal": CASES["B"]["quantity"]}
        frozen, record = self.start()
        report = frozen["report"]
        a, b = report["checks"]
        b["coverage"][0]["cases"] = ["refusal"]
        a["coverage"].extend(b["coverage"])
        a["evidence"].append("panel.py B")
        report["checks"] = [a]
        frozen["observations"]["B"] = {"refusal": dict(frozen["observations"]["B"]["quantity"], check="A")}
        report["requirements"][1]["evidence"] = ["assessment"]
        before = self.finish(frozen, record)
        self.assertEqual(before["verdict"], "Ready")
        keep = [dict(kind="check", id="A", evidence=["panel.py A"], reason="A's original cases")]
        after = self.call(
            "checkpoint", self.checkpoint(before, "Only B lost", withdrawn=["panel.py B"], standing=keep)
        )
        self.assertEqual(
            [set(r["cases"]) for r in after["checks"][0]["coverage"]], [{"two", "refusal"}, set()]
        )
        self.assertEqual([r["status"] for r in after["requirements"]], ["met", "unverified"])
        self.assert_current(after, "Incomplete", 9)

    def test_moved_observation_preserves_only_the_previously_proven_secondary_case(self):
        frozen, record = self.overlap(original=True)
        a, other, _ = frozen["report"]["checks"]
        a["evidence"].append("other-run")
        frozen["observations"]["A"]["refusal"].update(check="A", source="other-run")
        checks = deepcopy(frozen["report"]["checks"])
        facts = deepcopy(frozen["observations"])
        facts["A"]["refusal"].update(check=other["name"], source="independent")
        record["proof"] = dict(
            reason="Separate confirmation", evidence=["repair"], checks=checks, observations=facts
        )
        before = self.finish(frozen, record)
        self.assertEqual(before["verdict"], "Ready")
        keep = [
            dict(kind="check", id="A", evidence=["other-run"], reason="Refusal remains on the original run")
        ]
        after = self.call(
            "checkpoint", self.checkpoint(before, "First case withdrawn", withdrawn=["old"], standing=keep)
        )
        self.assertEqual(after["checks"][0]["coverage"][0]["cases"], ["refusal"])
        self.assertEqual(after["requirements"][0]["status"], "unverified")
        final = self.call(
            "checkpoint", self.checkpoint(after, "Second case withdrawn", withdrawn=["other-run"])
        )
        self.assert_overlap(
            after, final, {"A": [], "refusal-check": ["refusal"], "B": ["quantity"]}, met=False
        )

    def test_secondary_reuse_only_covers_the_applicable_target(self):
        for direct in (False, True):
            frozen, record = self.overlap()
            other = deepcopy(frozen["report"]["checks"][1])
            other.update(name="also", evidence=["other"])
            coverage = other["coverage"][0]
            target = deepcopy(coverage["identity"])
            if not direct:
                coverage["identity"] = dict(target, candidate="earlier")
            coverage["reuse"] = dict(verified=True, target_identity=target, evidence=["link"])
            frozen["report"]["checks"].insert(0, other)
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            after = self.call("checkpoint", self.checkpoint(before, "Wrong mapping", withdrawn=["link"]))
            self.assertEqual(after["checks"][0]["status"], "passed")
            self.assertFalse(after["checks"][0]["coverage"][0]["reuse"]["verified"])
            self.assert_overlap(
                before,
                after,
                {
                    "A": ["two"],
                    "refusal-check": ["refusal"],
                    "also": ["refusal"] if direct else [],
                    "B": ["quantity"],
                },
            )

    def test_withdrawing_added_corroboration_preserves_only_reattested_original_proof(self):
        for variant in ("original", "cumulative", "changed", "replacement"):
            self.new()
            frozen, record = self.start()
            checks = deepcopy(frozen["report"]["checks"])
            facts = deepcopy(frozen["observations"])
            checks[0]["evidence"].append("new run")
            facts["A"]["refusal"]["corroboration"] = ["new run"]
            original = frozen["observations"]["A"]["refusal"]
            if variant == "changed":
                original["actual"] = "open 2"
            if variant == "replacement":
                original["source"] = "old receipt"
                frozen["report"]["checks"][0]["evidence"].append("old receipt")
            record["proof"] = dict(
                reason="Additional evidence", evidence=["supplement"], checks=checks, observations=facts
            )
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            (obs,) = [
                x
                for x in before["judgments"]
                if x["kind"] == "observation" and json.loads(x["id"]) == ["A", "refusal"]
            ]
            keep = [dict(kind="check", id="A", evidence=["panel.py A"], reason="Independently observed A")]
            if variant != "cumulative":
                keep.append(dict(obs, evidence=["panel.py A"], reason="Independent same-candidate refusal"))
            after = self.call(
                "checkpoint",
                self.checkpoint(
                    before, "Withdraw supplement", withdrawn=["supplement", "new run"], standing=keep
                ),
            )
            expected = variant == "original"
            self.assertEqual(after["requirements"][0]["status"], "met" if expected else "unverified")
            self.assertEqual(after["requirements"][1], before["requirements"][1])
            self.assertEqual(after["checks"][0]["evidence"], ["panel.py A"])
            self.assertEqual(
                set(after["checks"][0]["coverage"][0]["cases"]), {"two", "refusal"} if expected else {"two"}
            )
            current = [
                x["evidence"]
                for x in after["judgments"]
                if x["kind"] == "observation" and x["id"] == obs["id"]
            ]
            self.assertEqual(current, [["panel.py A"]] if expected else [])
            self.assertFalse(any("new run" in x["evidence"] for x in after["judgments"]))
            html = self.assert_current(after, "Incomplete", 9)
            self.assertEqual(
                "refusal" in html.split('<section id="checks">')[1].split("</section>")[0], expected
            )

    def test_supplemented_cases_follow_surviving_support_in_either_withdrawal_order(self):
        for first, remaining in (("old", "added"), ("added", "old")):
            self.new()
            frozen, record = self.start()
            check = frozen["report"]["checks"][0]
            check["evidence"] = ["panel.py A", "old"]
            frozen["observations"]["A"]["refusal"]["source"] = "old"
            checks = deepcopy(frozen["report"]["checks"])
            facts = deepcopy(frozen["observations"])
            checks[0]["evidence"].append("added")
            facts["A"]["refusal"].update(source="added", corroboration=["old"])
            record["proof"] = dict(
                reason="Independent repeat", evidence=["correction"], checks=checks, observations=facts
            )
            record["dependencies"] = [
                dict(judgment=dict(kind="overall", id="overall"), requires=dict(kind="requirement", id="A"))
            ]
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            (obs,) = [
                x
                for x in before["judgments"]
                if x["kind"] == "observation" and json.loads(x["id"]) == ["A", "refusal"]
            ]
            keep = dict(
                kind="check", id="A", reason="Two panels independently confirmed", evidence=["panel.py A"]
            )
            after = self.call(
                "checkpoint",
                self.checkpoint(
                    before,
                    "First receipt retired",
                    withdrawn=[first],
                    standing=[
                        dict(keep, evidence=["panel.py A", remaining], reason="Both cases stand"),
                        dict(
                            obs,
                            evidence=[remaining],
                            reason="Remaining receipt independently confirms refusal",
                        ),
                    ],
                ),
            )
            self.assertEqual(after["overall"], 9)
            self.assertIn(dict(obs, evidence=[remaining]), after["judgments"])
            self.assertEqual(after["requirements"][0]["status"], "met")
            next_result = self.call(
                "checkpoint", self.checkpoint(after, "Correction withdrawn", withdrawn=["correction"])
            )
            if remaining == "old":
                self.assertEqual(next_result["requirements"][0]["status"], "met")
                self.assertIn(dict(obs, evidence=["old"]), next_result["judgments"])
                last = self.call(
                    "checkpoint",
                    self.checkpoint(
                        next_result, "Original also withdrawn", withdrawn=["old"], standing=[keep]
                    ),
                )
            else:
                last = next_result
            self.assertEqual(last["requirements"][0]["status"], "unverified")
            self.assertEqual(last["checks"][0]["coverage"][0]["cases"], ["two"])
            for receipt in (first, remaining):
                self.call(
                    "checkpoint",
                    self.checkpoint(
                        last,
                        "Attempted restoration",
                        standing=[dict(obs, evidence=[receipt], reason="History only")],
                    ),
                    "unknown or duplicate",
                )
            self.call(
                "report", dict(decision=after["decision"], summary_source="stale"), "wrong review decision"
            )
            self.assert_current(last, "Incomplete", None)

    def test_one_check_separates_unchanged_supplemented_and_introduced_cases(self):
        self.new()
        self.cfg["criteria"]["A"]["cases"] = dict(CASES["A"], retry="closed 1")
        frozen, record = self.start()
        frozen["report"]["checks"][0]["evidence"].append("older")
        frozen["observations"]["A"]["refusal"]["corroboration"] = ["older"]
        checks = deepcopy(frozen["report"]["checks"])
        facts = deepcopy(frozen["observations"])
        checks[0]["evidence"].append("new")
        facts["A"]["refusal"].update(source="older", corroboration=["new", "panel.py A"])
        facts["A"]["retry"] = dict(check="A", actual="closed 1", source="new")
        record["proof"] = dict(
            reason="Extra confirmation and a new retry",
            evidence=["repair"],
            checks=checks,
            observations=facts,
        )
        before = self.finish(frozen, record)
        self.assertEqual(before["verdict"], "Ready")
        (refusal,) = [
            x
            for x in before["judgments"]
            if x["kind"] == "observation" and json.loads(x["id"]) == ["A", "refusal"]
        ]
        keep = [
            dict(kind="check", id="A", evidence=["older", "panel.py A"], reason="Original check"),
            dict(refusal, evidence=["panel.py A", "older"], reason="Original pair still sufficient"),
        ]
        after = self.call(
            "checkpoint",
            self.checkpoint(
                before, "Additional evidence disputed", withdrawn=["repair", "new"], standing=keep
            ),
        )
        self.assertEqual(after["checks"][0]["status"], "passed")
        self.assertEqual(set(after["checks"][0]["coverage"][0]["cases"]), {"two", "refusal"})
        self.assertEqual(set(after["requirements"][0]["required_cases"]), {"two", "refusal", "retry"})
        self.assertEqual([r["status"] for r in after["requirements"]], ["unverified", "met"])
        self.assert_current(after, "Incomplete", 9)

    def test_supplemented_reuse_must_retain_the_original_applicable_boundary(self):
        for original in (True, False):
            self.new()
            frozen, record = self.start()
            row = frozen["report"]["checks"][0]["coverage"][0]
            target = deepcopy(row["identity"])
            row["identity"] = dict(target, candidate="older")
            row["reuse"] = dict(
                verified=True,
                target_identity=target if original else dict(target, candidate="different"),
                evidence=["old mapping"],
            )
            checks = deepcopy(frozen["report"]["checks"])
            checks[0]["coverage"][0]["reuse"].update(
                target_identity=target, evidence=["new mapping", "old mapping"]
            )
            record["proof"] = dict(
                reason="Applicability audit",
                evidence=["repair"],
                checks=checks,
                observations=frozen["observations"],
            )
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            (mapping,) = [x for x in before["judgments"] if x["kind"] == "reuse"]
            keep = dict(mapping, evidence=["old mapping"], reason="Original equivalence stands")
            after = self.call(
                "checkpoint",
                self.checkpoint(
                    before, "Invalid audit", withdrawn=["repair", "new mapping"], standing=[keep]
                ),
            )
            coverage = after["checks"][0]["coverage"][0]
            self.assertEqual(coverage["reuse"]["verified"], original)
            self.assertEqual(coverage["reuse"]["evidence"], ["old mapping"] if original else [])
            self.assertEqual(set(coverage["cases"]), {"two", "refusal"} if original else set())
            self.assertEqual(after["requirements"][0]["status"], "met" if original else "unverified")
            self.assertEqual(after["requirements"][1]["status"], "met")
            self.assert_current(after, "Incomplete", 9)

    def test_narrowed_check_requires_the_complete_current_observation_basis(self):
        for sufficient in (False, True):
            self.new()
            frozen, record = self.start()
            check = frozen["report"]["checks"][0]
            check["evidence"] = ["part-a", "part-b", "retired-check"]
            facts = frozen["observations"]["A"]
            facts["two"]["source"] = "part-a"
            facts["refusal"].update(source="part-b", corroboration=["part-a"])
            frozen["report"]["requirements"][0]["evidence"] = ["separate summary"]
            record["summary"] = "Refusal was assessed on parts a and b together."
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            (obs,) = [
                x
                for x in before["judgments"]
                if x["kind"] == "observation" and json.loads(x["id"]) == ["A", "refusal"]
            ]
            keep = [
                dict(
                    kind="check",
                    id="A",
                    evidence=["part-a"],
                    reason="Both cases independently repeated" if sufficient else "Two panels only",
                )
            ]
            if sufficient:
                keep.append(dict(obs, evidence=["part-a"], reason="Part a independently shows refusal"))
            after = self.call(
                "checkpoint",
                self.checkpoint(before, "Retired run", withdrawn=["retired-check"], standing=keep),
            )
            self.assertEqual(after["checks"][0]["status"], "passed")
            cases = after["checks"][0]["coverage"][0]["cases"]
            self.assertEqual(set(cases), {"two", "refusal"} if sufficient else {"two"})
            self.assertEqual(after["requirements"][0]["status"], "met" if sufficient else "unverified")
            supported = [
                x["evidence"]
                for x in after["judgments"]
                if x["kind"] == "observation" and x["id"] == obs["id"]
            ]
            self.assertEqual(supported, [["part-a"]] if sufficient else [])
            html = self.assert_current(after, "Incomplete", 9)
            checks = html.split('<section id="checks">')[1].split("</section>")[0]
            self.assertEqual("refusal" in checks, sufficient)
            self.assertIn("two", checks)

    def test_withdrawing_a_case_correction_preserves_unchanged_assertions_and_other_requirements(self):
        for extra_receipt in (False, True):
            self.new()
            frozen, record = self.start()
            checks = deepcopy(frozen["report"]["checks"])
            facts = deepcopy(frozen["observations"])
            del frozen["observations"]["A"]["refusal"]
            if extra_receipt:
                checks[0]["evidence"].append("new case")
                facts["A"]["refusal"]["source"] = "new case"
            record["proof"] = dict(
                reason="Observed refusal on A only", evidence=["repair"], checks=checks, observations=facts
            )
            record["challenged"]["B"]["quantity"] = "Independent B analysis"
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            keep = []
            if not extra_receipt:
                for item in before["judgments"]:
                    if (item["kind"] in ("check", "requirement") and item["id"] == "B") or (
                        item["kind"] in ("challenge", "observation") and json.loads(item["id"])[0] == "B"
                    ):
                        keep.append(dict(item, reason="Independently observed unchanged B"))
                self.assertEqual(len(keep), 4)
            after = self.call(
                "checkpoint",
                self.checkpoint(before, "A correction disputed", withdrawn=["repair"], standing=keep),
            )
            self.assertEqual(after["requirements"][0]["status"], "unverified")
            for group in ("checks", "requirements"):
                self.assertEqual(after[group][1], before[group][1])
            check = after["checks"][0]
            self.assertEqual(check["status"], "passed")
            self.assertEqual(check["evidence"], ["panel.py A"])
            self.assertEqual(check["coverage"][0]["cases"], ["two"])
            self.assertFalse(any("new case" in item["evidence"] for item in after["judgments"]))
            if not extra_receipt:
                self.assert_current(after, "Incomplete", 9)
                continue
            later = self.call(
                "checkpoint", self.checkpoint(after, "Other case lost", withdrawn=["panel.py A"])
            )
            self.assertEqual(later["checks"][0]["status"], "unverified")
            self.assertEqual(later["checks"][1], before["checks"][1])
            self.call(
                "checkpoint",
                self.checkpoint(
                    later,
                    "Restore the repair",
                    standing=[
                        dict(kind="proof", id="correction", evidence=["repair"], reason="Older receipt")
                    ],
                ),
                "unknown or duplicate",
            )
            self.assert_current(later, "Incomplete", 9)

    def test_corrected_reuse_and_explicit_full_dependency(self):
        for full in (False, True):
            self.new()
            frozen, record = self.start()
            coverage = frozen["report"]["checks"][0]["coverage"][0]
            target = deepcopy(coverage["identity"])
            coverage["identity"] = dict(target, candidate="old")
            checks = deepcopy(frozen["report"]["checks"])
            checks[0]["coverage"][0]["reuse"] = dict(
                target_identity=target, verified=True, evidence=["equivalence"]
            )
            record["proof"] = dict(
                reason="Corrected applicability",
                evidence=["review"],
                checks=checks,
                observations=deepcopy(frozen["observations"]),
            )
            if full:
                record["dependencies"] = [
                    dict(judgment=dict(kind="check", id="B"), requires=dict(kind="proof", id="correction"))
                ]
            before = self.finish(frozen, record)
            self.assertEqual(before["verdict"], "Ready")
            after = self.call(
                "checkpoint", self.checkpoint(before, "Applicability disputed", withdrawn=["review"])
            )
            self.assertFalse(after["checks"][0]["coverage"][0]["reuse"]["verified"])
            self.assertEqual(after["checks"][0]["status"], "passed")
            self.assertEqual(after["requirements"][0]["status"], "unverified")
            self.assertEqual(after["requirements"][1]["status"], "unverified" if full else "met")
            self.assert_current(after, "Incomplete", 9)

    def test_replacement_proof_requires_its_own_current_receipt(self):
        for sufficient in (True, False):
            self.new()
            frozen, challenge = self.start()
            challenge["proof"] = dict(
                checks=deepcopy(frozen["report"]["checks"]),
                observations=deepcopy(frozen["observations"]),
                reason="Repeat on exact checkout",
                evidence=["first", "second"],
            )
            before = self.finish(frozen, challenge)
            self.assertEqual(before["verdict"], "Ready")
            keep = (
                [
                    dict(
                        kind="proof",
                        id="correction",
                        evidence=["second"],
                        reason="Second run independently covers every case",
                    )
                ]
                if sufficient
                else []
            )
            after = self.call(
                "checkpoint",
                self.checkpoint(before, "First run withdrawn", withdrawn=["first"], standing=keep),
            )
            for group, status in (("checks", "passed"), ("requirements", "met")):
                self.assertEqual(
                    [item["status"] for item in after[group]], [status if sufficient else "unverified"] * 2
                )
            self.assertEqual("second" in after["verification"]["evidence"], sufficient)
            self.assert_current(after, "Incomplete", 9)

    def test_case_corroboration_is_explicit_and_cannot_cover_a_different_case(self):
        for independent in (False, True):
            self.new()
            frozen, review = self.start()
            check = frozen["report"]["checks"][0]
            check["evidence"].append("second")
            frozen["report"]["requirements"][0]["evidence"] = ["assessment"]
            facts = frozen["observations"]["A"]
            facts["two"]["source"] = "second"
            facts["refusal"]["corroboration"] = ["second"]
            before = self.finish(frozen, review)
            self.assertEqual(before["verdict"], "Ready")
            keep = [dict(kind="check", id="A", evidence=["second"], reason="Second run exercised two panels")]
            if independent:
                obs = next(
                    x for x in before["judgments"] if x["kind"] == "observation" and "refusal" in x["id"]
                )
                keep.append(
                    dict(obs, evidence=["second"], reason="Closed panel also rejected a further call")
                )
            after = self.call(
                "checkpoint",
                self.checkpoint(before, "Wrong first run", withdrawn=["panel.py A"], standing=keep),
            )
            self.assertEqual(after["checks"][0]["status"], "passed")
            self.assertEqual(
                set(after["checks"][0]["coverage"][0]["cases"]),
                {"two", "refusal"} if independent else {"two"},
            )
            self.assertEqual(after["requirements"][0]["status"], "met" if independent else "unverified")
            self.assert_current(after, "Incomplete", 9)

    def test_dependency_validation_and_withdrawal_of_independent_challenge(self):
        self.new()
        frozen, record = self.start()
        score = dict(kind="overall", id="overall")
        criterion = dict(kind="requirement", id="A")
        edge = dict(judgment=score, requires=criterion)
        args = dict(
            adjudicator="challenger",
            source="review",
            frozen=self.call("freeze", frozen)["frozen"],
            comparison=None,
            challenge=record,
        )
        for edges, reason in (
            ([edge, edge], "invalid dependency"),
            ([edge, dict(judgment=criterion, requires=score)], "circular"),
            ([dict(edge, requires=dict(criterion, id="unknown"))], "unknown judgment"),
            ([dict(edge, requires=dict(kind="calibration", id="calibration"))], "unsupported dependency"),
        ):
            record["dependencies"] = edges
            self.call("adjudicate", args, reason)
        record["dependencies"] = [edge]
        record["challenged"]["A"]["two"] = "other reader's panel exercise"
        before = self.call("adjudicate", args)
        after = self.call(
            "checkpoint",
            self.checkpoint(
                before, "Not independently challenged", withdrawn=["other reader's panel exercise"]
            ),
        )
        self.assertEqual([x["status"] for x in after["requirements"]], ["unverified", "met"])
        self.assertEqual(after["checks"][0]["status"], "passed")
        self.assert_current(after, "Incomplete", None)

    def test_inherited_score_needs_frozen_support_and_unknown_impact_removes_current_assurance(self):
        for scenario in ("empty", "shared", "unknown", "exposed"):
            self.new()
            frozen, record = self.start()
            if scenario == "empty":
                frozen["report"]["verification"]["evidence"] = []
            before = self.finish(frozen, record)
            if scenario == "empty":
                self.assertEqual((before["overall"], before["verdict"]), (None, "Incomplete"))
                continue
            self.assertEqual(before["overall"], 9)
            args = self.checkpoint(before, "Wrong inspection", withdrawn=["native inspection"])
            if scenario == "unknown":
                del args["impact"]
            elif scenario == "exposed":
                args["exposure"] = ["Comparison leaked"]
            after = self.call("checkpoint", args)
            self.assertEqual(after["dimensions"][0]["score"], 9 if scenario == "shared" else None)
            self.assertEqual(after["checks"][0]["status"], "passed" if scenario == "shared" else "unverified")
            html = self.assert_current(after, "Incomplete", None)
            self.assertIn("Historical overall quality · 9/10", html)

    def test_sole_receipt_wrong_revision_and_unknown_impact_withhold_the_verdict(self):
        for scoped in (False, True):
            self.new()
            frozen, record = self.start()
            record["additions"] = [self.blocker()]
            before = self.finish(frozen, record)
            reason = "F1's sole receipt reproduction/1 was taken on another revision. There is no demonstration of F1 on this candidate."
            args = self.checkpoint(before, reason, withdrawn=["reproduction/1"])
            if not scoped:
                del args["impact"]
            after = self.call("checkpoint", args)
            self.assertEqual(after["verdict"], "Incomplete")
            self.assertFalse(after["grounds"])
            finding = after["findings"][0]
            self.assertFalse(finding["verified"])
            self.assertEqual(finding["confidence"], "unknown")
            self.assertFalse(finding["evidence"])
            self.assertIn(args["source"], finding["counterevidence"])
            self.call(
                "report", dict(decision=before["decision"], summary_source="stale"), "wrong review decision"
            )
            html = self.publish(after)
            self.assertIn("Unverified", html)
            self.assertIn("Withheld · finding · F1", html)
            self.assertNotIn("Verified evidence recorded", html)
            (original,) = self.coord.glob("*-" + before["decision"] + ".txt")
            old = json.loads(original.read_bytes())["report"]
            self.assertEqual(old["verdict"], "Changes required")
            self.assertEqual(old["findings"][0]["evidence"], ["reproduction/1"])

    def test_corroboration_is_specific_to_the_ground_and_can_be_withdrawn_only_once(self):
        self.new(MODES[1])
        frozen, record = self.start()
        record["additions"] = [
            dict(self.blocker(), evidence=["bad", "independent"]),
            dict(self.blocker("F2"), evidence=["bad"]),
        ]
        before = self.finish(frozen, record)
        survives = dict(
            kind="finding", id="F1", evidence=["independent"], reason="Separate replay on the exact candidate"
        )
        args = self.checkpoint(before, "Wrong fixture", withdrawn=["bad"], standing=[survives])
        impact = args["impact"]
        for change, refusal in (
            (dict(adjudicator="reader"), "designated adjudicator"),
            (dict(withdrawn=["unknown"]), "unknown receipt"),
            (dict(standing=[dict(survives, evidence=["bad"])]), "unsupported ground"),
            (dict(standing=[dict(survives, evidence=["new"])]), "unsupported ground"),
            (dict(standing=[dict(survives, id="F2")]), "unsupported ground"),
            (dict(standing=[dict(survives, kind="requirement")]), "unknown or duplicate"),
            (dict(standing=[survives, survives]), "unknown or duplicate"),
        ):
            self.call("checkpoint", dict(args, impact=dict(impact, **change)), refusal)
        self.call("checkpoint", dict(args, exposure=["unfiltered scores"]), "exposure withholds")
        after = self.call("checkpoint", args)
        self.assertEqual(after["verdict"], "Changes required")
        self.assertEqual(after["findings"][0]["evidence"], ["independent"])
        self.assertTrue(after["findings"][0]["verified"])
        self.assertFalse(after["findings"][1]["verified"])
        self.assertEqual(len(after["grounds"]), 1)
        self.call("checkpoint", args, "wrong review decision")
        self.call(
            "checkpoint",
            self.checkpoint(after, "again", standing=[dict(survives, evidence=["bad"])]),
            "unsupported ground",
        )
        held = self.call(
            "checkpoint", self.checkpoint(after, "Second replay disputed", withdrawn=["independent"])
        )
        self.assertEqual(held["verdict"], "Incomplete")
        self.call("checkpoint", self.checkpoint(held, "reopen", standing=[survives]), "unknown or duplicate")
        html = self.publish(held)
        for item in (
            "Second replay disputed",
            "Wrong fixture",
            "Withdrawn evidence · bad",
            before["decision"],
            after["decision"],
        ):
            self.assertIn(item, html)

    def test_quality_and_requirement_receipts_do_not_outlive_their_proof(self):
        self.new()
        frozen, record = self.start()
        record.update(
            requirements={"A": dict(status="unmet", reason="No closure", evidence=["bad"])},
            dimensions={"Correctness": dict(score=6, reason="Refusal missing", evidence=["bad"])},
            overall=dict(score=7, reason="Second failure", evidence=["unaffected"]),
        )
        first = self.finish(frozen, record)
        self.assertEqual(first["verdict"], "Changes required")
        keep = dict(kind="overall", id="overall", reason="Separate failure remains", evidence=["unaffected"])
        args = self.checkpoint(first, "Obsolete trace", withdrawn=["bad"], standing=[keep])
        second = self.call("checkpoint", args)
        self.assertEqual((second["verdict"], second["overall"]), ("Changes required", 7))
        self.assertIsNone(second["dimensions"][0]["score"])
        self.assertIn("Requirement A is unverified.", second["gaps"])
        final = self.call("checkpoint", self.checkpoint(second, "Wrong baseline", withdrawn=["unaffected"]))
        self.assertEqual(final["verdict"], "Incomplete")
        self.assertIsNone(final["overall"])
        self.assertFalse(final["grounds"])
        html = self.publish(final)
        for marker in (
            "Withheld · requirement · A",
            "Withheld · dimension · Correctness",
            "Withheld · overall · overall",
            "Wrong baseline",
        ):
            self.assertIn(marker, html)

    def test_defect_stands_with_unrelated_gap_but_exposure_withholds_assurance(self):
        self.new()
        frozen, record = self.start()
        record["additions"] = [self.blocker()]
        result = self.finish(frozen, record)
        self.assertEqual(result["verdict"], "Changes required")
        args = dict(
            decision=result["decision"],
            summary_source="announced",
            source="other check",
            exposure=[],
            objections=["Missing B observation"],
            impact=dict(
                adjudicator="challenger",
                withdrawn=[],
                standing=[dict(result["grounds"][0], reason="B is independent of the failure on A")],
            ),
        )
        updated = self.call("checkpoint", args)
        self.assertEqual(updated["verdict"], "Changes required")
        self.assertIn("Missing B observation", " ".join(updated["gaps"]))
        self.call(
            "report", dict(decision=result["decision"], summary_source="announced"), "wrong review decision"
        )
        del args["impact"]
        args.update(
            decision=updated["decision"],
            source="late exposure",
            exposure=["unfiltered results"],
            objections=[],
        )
        held = self.call("checkpoint", args)
        self.assertEqual(held["verdict"], "Incomplete")
        self.call(
            "report", dict(decision=updated["decision"], summary_source="update"), "wrong review decision"
        )
        self.assertIn("unfiltered results", self.publish(held))

    def test_publish_changes_after_unrelated_evidence_gap(self):
        self.new()
        frozen, record = self.start()
        record["additions"] = [self.blocker()]
        result = self.finish(frozen, record)
        final = self.call(
            "checkpoint",
            dict(
                decision=result["decision"],
                summary_source="announced",
                source="new gap",
                exposure=[],
                objections=["B needs another run"],
                impact=dict(
                    adjudicator="challenger",
                    withdrawn=[],
                    standing=[
                        dict(result["grounds"][0], reason="The separate A receipt still establishes F1")
                    ],
                ),
            ),
        )
        self.assertEqual(final["verdict"], "Changes required")
        html = self.publish(final)
        for marker in ("Changes required", "F1", "B needs another run"):
            self.assertIn(marker, html)

    def review_client(self):
        from test_workflow import Caller

        client = Caller()
        client.setUp()
        self.addCleanup(client.doCleanups)
        client.start()
        client.enroll("reader", "review")
        client.enroll("challenger", "verify")
        criteria = {"A": "1 0", "B": "6"}
        client.act(
            "open",
            "main",
            0,
            task="join",
            owner="lead",
            criteria=criteria,
            authority="workload review",
            independent_review=True,
        )
        return client, criteria

    def test_required_review_matches_the_protected_preview_tree(self):
        from test_landing import LocalGit

        client, criteria = self.review_client()
        repo = LocalGit(client.coord)
        self.head = repo.set("heads/main", repo.commit({"panel.py": "# prior\n"}, [repo.initial]))
        repo.set("heads/rate", repo.commit({"panel.py": SOURCE}, [self.head]))
        spec = dict(
            repo="sample",
            change="rate",
            target="main",
            stream="totals",
            method="merge",
            consumer="panel.py",
            maintainer="one",
        )
        plan = client.act("inspect-delivery", "main", 0, task="join", spec=spec)
        client.act(
            "bind-change", "main", 0, task="join", spec=spec, expected=plan["expected"], authority="fixture"
        )
        client.assign("one", 0, task="join", resource="rate")
        self.reviewer = Path(client.act("scratch", "lead", 1, task="join", lifetime="review")["path"])
        tip = repo.prepare("main", "rate")
        preview = client.act("preview-change", "one", 1, task="join", grant="join/one", source="preview")
        client.act("submit", "one", 1, task="join", grant="join/one", source="delivery", **preview)
        candidate = preview["candidate"]
        for actor, role in [("reader", "reviewer"), ("challenger", "verifier")]:
            client.act(
                "assess",
                actor,
                1,
                task="join",
                role=role,
                candidate=candidate,
                objections=[],
                scores={"overall": 9, "A": 9, "B": 9},
                cases={k: dict(actual=v, reference="observed") for k, v in criteria.items()},
            )
        self.author = self.base / "preview"
        self.author.mkdir()
        for checkout in (self.author, self.reviewer):
            git(checkout, "init", "-q")
            git(checkout, "config", "core.autocrlf", "false")
            git(checkout, "fetch", "--no-tags", str(repo.repo), tip)
            git(checkout, "checkout", "--detach", tip)
        for mismatch in (True, False):
            for checkout in (self.author, self.reviewer):
                (checkout / "panel.py").write_bytes((SOURCE + ("# different\n" if mismatch else "")).encode())
            self.new()
            result = self.finish(*self.start())
            self.assertEqual(result["verdict"], "Ready")
            review = dict(path=str(self.coord), binding=self.binding, decision=result["decision"])
            response = client.act(
                "accept",
                "lead",
                1,
                "review of this delivery" if mismatch else None,
                task="join",
                source="approval",
                candidate=candidate,
                review=review,
            )
            self.assertFalse(response.get("cleanup_pending"), response)
            self.assertEqual(self.reviewer.exists(), mismatch)
        self.assertEqual((self.author / "panel.py").read_bytes(), SOURCE.encode())

    def test_workflow_requires_current_full_review_and_consumes_its_allocation(self):
        import shutil

        client, criteria = self.review_client()
        client.assign("one", 0, task="join")
        home = Path(client.act("scratch", "lead", 1, task="join", lifetime="review")["path"])
        shutil.copytree(self.reviewer, home, dirs_exist_ok=True)
        self.reviewer = home
        self.new()
        result = self.finish(*self.start())
        self.assertEqual(result["verdict"], "Ready")
        payload = json.dumps(
            self.packet["inventory"], ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        candidate = hashlib.sha256(payload.encode()).hexdigest()
        client.act(
            "submit",
            "one",
            1,
            task="join",
            grant="join/one",
            payload=payload,
            source="inventory",
            candidate=candidate,
        )
        for actor, role in [("reader", "reviewer"), ("challenger", "verifier")]:
            client.act(
                "assess",
                actor,
                1,
                task="join",
                role=role,
                candidate=candidate,
                objections=[],
                scores={"overall": 9, "A": 9, "B": 9},
                cases={k: dict(actual=v, reference="observed") for k, v in criteria.items()},
            )
        permit = dict(candidate=candidate, source="approval", task="join")
        client.act("accept", "lead", 1, "missing fields", **permit)
        review = dict(path=str(self.coord), binding=self.binding, decision=result["decision"])
        client.act(
            "accept", "lead", 1, "current independent decision", review=review | {"decision": "old"}, **permit
        )
        self.assertTrue(home.is_dir())
        client.act("accept", "lead", 1, review=review, **permit)
        self.assertFalse(home.exists())
        self.assertTrue((self.author / "panel.py").is_file())

    def test_deliver_report_expires_private_material_only_after_success(self):
        self.new()
        frozen, record = self.start()
        record.update(additions=[self.blocker()], complete=False, objections=["Missing proof"])
        result = self.finish(frozen, record)
        receipt = self.call("report", dict(decision=result["decision"], summary_source="shared"))
        self.assertEqual(result["verdict"], "Changes required")
        report = Path(receipt["path"]).read_bytes()
        destination = self.base / "author-report.html"
        destination.write_bytes(b"preserve")
        scratch = Path(self.call("scratch")["path"])
        (scratch / "capture").write_text("intermediate render")
        args = dict(
            decision=result["decision"],
            destination=str(destination),
            sha256=receipt["sha256"],
            workspace=receipt["workspace"],
        )
        self.call("deliver", args, "different report")
        self.assertEqual(destination.read_bytes(), b"preserve")
        self.assertTrue(self.call("status")["stages"])
        destination.unlink()
        self.call("deliver", args)
        self.assertEqual(destination.read_bytes(), report)
        self.assertFalse(self.coord.exists())
        self.assertTrue(self.call("deliver", args)["confirmed"])
        self.assertEqual(destination.read_bytes(), report)

    def test_reporter_failure_preserves_primary_decision_and_partial_proof(self):
        self.new()
        frozen, record = self.start()
        record.update(
            additions=[self.blocker()], complete=False, objections=["B was truncated. Total unknown."]
        )
        frozen["observations"]["B"].clear()
        result = self.finish(frozen, record)
        self.assertEqual(result["verdict"], "Changes required")
        args = dict(decision=result["decision"], summary_source="announced")
        path = self.coord / "review.html"
        path.write_bytes(b"foreign output")
        self.call("report", args, "different report")
        stages = self.call("status")["stages"]
        self.assertNotIn("handoff", stages)

        def retained(stage):
            (file,) = self.coord.glob("*-" + stages[stage] + ".txt")
            data = file.read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), stages[stage])
            return json.loads(data)

        self.assertEqual(stages["decision"], result["decision"])
        failure = retained("report-failure-1")
        self.assertEqual(failure["input"], args)
        self.assertIn("different report", failure["error"])
        self.assertEqual(retained("decision")["report"]["findings"][0]["id"], "F1")
        self.assertEqual(retained("independent")["observations"], frozen["observations"])
        self.assertEqual(path.read_bytes(), b"foreign output")
        path.rename(self.coord / "occupied.html")
        html = self.publish(result)
        for label in ("F1", "Total unknown", "B lacks the observation"):
            self.assertIn(label, html)
        self.assertEqual(self.call("status")["stages"]["report-failure-1"], stages["report-failure-1"])

    def test_modes_and_public_assertions(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.new(mode)
                independent, challenge_record = self.start()
                self.assertEqual(set(self.packet["criteria"]), {"A", "B"} if mode[0] == "full" else {"A"})
                source = (self.reviewer / "panel.py").read_bytes()
                program = (
                    source
                    + b"""
x,y=Panel(),Panel()
x.add()
assert x.value==1 and y.value==0
x.close()
try:x.add()
except ValueError as e:assert str(e)=="closed" and x.value==1
else:raise AssertionError()
"""
                )
                if mode[0] == "full":
                    program += b"assert scale(3)==6"
                else:
                    independent["report"]["findings"] = [
                        dict(finding(), in_scope=False, requirement_ids=[], title="Question outside A")
                    ]
                subprocess.run(
                    [sys.executable, "-I", "-B", "-"], input=program, cwd=self.coord, check=True, timeout=10
                )
                self.call("compare", {}, "freeze before")
                result = self.finish(independent, challenge_record)
                self.assertEqual(result["verdict"], "Ready")
                self.assertIn(" ".join(mode), result["boundary"])
                args = dict(decision=result["decision"], summary_source="native summary 1")
                receipt = self.call("report", args)
                self.assertEqual(self.call("report", args), receipt)
                self.assertFalse(receipt["authority"])
                self.assertEqual(Path(receipt["path"]), self.coord / "review.html")
                html = (self.coord / "review.html").read_bytes()
                self.assertIn(result["boundary"].encode(), html)
                self.assertIn(b"schema version 2", html)
                self.assertNotIn(b"schema version 1", html)
                self.assertEqual(hashlib.sha256(html).hexdigest(), receipt["sha256"])
                self.assertFalse((self.author / ".orchestration").exists())
                self.call("freeze", independent, "unavailable")
                self.call("packet", dict(recipient="reader"), "closed")
                self.call("status", actor="reader", refusal="original review controller")

    def test_failed_claims_and_missing_coverage_in_both_disclosures(self):
        for mode in MODES:
            self.new(mode)
            assessment, independent = self.start()
            report = assessment["report"]
            del assessment["observations"]["A"]["refusal"]
            report["checks"][0].update(kind="measurement", status="recorded")
            independent["challenged"]["A"].pop("refusal")
            if mode[0] == "full":
                report["checks"][1]["kind"] = "source_proof"
            independent["objections"].append("Missing public close procedure")
            result = self.finish(assessment, independent)
            self.assertEqual(result["verdict"], "Incomplete")
            gaps = " ".join(result["gaps"])
            if mode[0] == "full":
                self.assertIn("no matching assertion for quantity", gaps)
            for marker in (
                "refusal",
                "matching assertion",
                "Missing public close procedure",
                "Independent challenge missing",
            ):
                self.assertIn(marker, gaps)
            self.new(mode)
            assessment, independent = self.start()
            report = assessment["report"]
            report["findings"] = [
                dict(
                    finding(),
                    kind="defect",
                    title="Silent acceptance after close",
                    verified=True,
                    source="panel.py",
                    evidence=["observed acceptance"],
                    requirement_ids=["A"],
                    blocking=True,
                    expected="closed",
                    observed="accepted",
                    validation="call add after close",
                    fix="check liveness",
                )
            ]
            report["dimensions"][0]["score"] = 8
            independent["findings"]["F1"] = dict(upheld=True, source="second call")
            independent["objections"] = ["Missing second node proof"]
            result = self.finish(assessment, independent)
            self.assertEqual(result["verdict"], "Changes required")
            self.assertIn("Missing second node proof", " ".join(result["gaps"]))
            self.assertEqual(result["findings"][0]["id"], "F1")

    def test_refuse_scope_or_identity_substitution_and_collision(self):
        self.new()
        independent, adjudication = self.start()
        self.call("packet", dict(recipient="other"), "unassigned")
        wrong = deepcopy(independent)
        wrong["report"]["requirements"].pop()
        self.call("freeze", wrong, "unknown requirement reference")
        wrong["report"]["checks"].pop()
        wrong["observations"].pop("B")
        self.call("freeze", wrong, "obligations")
        wrong = deepcopy(independent)
        wrong["report"]["checks"][0]["coverage"][0]["identity"] = {"candidate": "private"}
        wrong["report"]["checks"][0]["coverage"][0]["reuse"] = {
            "verified": True,
            "target_identity": self.packet["identity"],
            "evidence": ["unproved"],
        }
        wrong["observations"]["A"]["two"]["actual"] = "1 1"
        decision = self.finish(wrong, adjudication)
        self.assertEqual(decision["verdict"], "Incomplete")
        self.assertIn("did not establish", " ".join(decision["gaps"]))
        args = dict(decision=decision["decision"], summary_source="summary")
        target = self.coord / "review.html"
        target.write_bytes(b"occupied")
        self.call("report", args, "different report")
        self.assertEqual(target.read_bytes(), b"occupied")
        (self.author / "panel.py").write_text("other", encoding="utf-8")
        self.call("report", args, "candidate bytes differ")
        self.assertEqual(target.read_bytes(), b"occupied")

    def test_contamination_and_separation(self):
        self.new()
        self.cfg["isolation"]["separated"] = False
        result = self.finish(*self.start())
        self.assertEqual(result["verdict"], "Incomplete")
        self.new(MODES[1])
        independent, adjudication = self.start()
        independent["exposure"] = ["Previous opinion in memory"]
        adjudication["exposure"] = ["Previous output via message"]
        result = self.finish(independent, adjudication)
        self.assertEqual(result["verdict"], "Incomplete")
        self.assertIn("Previous opinion", " ".join(result["gaps"]))
        self.assertIn("Previous output", " ".join(result["gaps"]))

    def test_default_and_explicit_authority_for_reassessment(self):
        self.new()
        self.cfg.update(disclosure="staged")
        self.call("open", refusal="author decision required")
        self.assertFalse(list(self.coord.iterdir()))
        self.cfg.pop("disclosure")
        self.cfg["previous"] = dict(
            request="first", origin="controller", participants=["reader", "prior"], receipt="old handoff"
        )
        self.call("open", refusal="fresh")
        self.cfg["previous"].update(origin="new", participants=["previous", "prior"])
        self.call("open", refusal="fresh")
        self.cfg["previous"].update(origin="controller")
        self.cfg["isolation"]["contained"] = False
        self.call("open", refusal="custody")
        self.cfg["isolation"]["contained"] = True
        (self.author / "extra").write_bytes(b"unknown")
        self.call("open", refusal="unaccounted")
        (self.author / "extra").unlink()
        self.start()
        self.assertEqual((self.packet["scope"], self.packet["disclosure"]), MODES[0])
        self.assertNotIn("previous", json.dumps(self.packet))

    def test_nonprivate_checkout_or_state_and_stale_input(self):
        self.new()
        original = self.cfg["author_checkout"]
        self.cfg["author_checkout"] = str(self.reviewer)
        self.call("open", refusal="separate reviewer")
        self.cfg["author_checkout"] = original
        (self.coord / "other").write_bytes(b"foreign")
        self.call("open", refusal="fresh review")
        self.new()
        independent, _ = self.start()
        independent["report"]["overall_score"] = 9.5
        self.call("freeze", independent, "integer")
        (self.reviewer / "panel.py").write_bytes(b"drift")
        self.call("packet", dict(recipient="reader"), "candidate bytes differ")
