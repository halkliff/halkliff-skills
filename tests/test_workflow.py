from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/orchestrate-work/scripts/workflow.py"
ROUTES = {
    "lead": ("coordinator", "sol", "high"),
    "code": ("worker", "sol", "low"),
    "bulk": ("worker", "terra", "medium"),
    "review": ("reviewer", "sol", "high"),
    "verify": ("verifier", "sol", "high"),
}
BASE = "version = 1\n[limits]\nthreshold = 9\nrounds = 3\n" + "".join(
    f'[routes.{key}]\nrole="{role}"\nmodel="{model}"\neffort="{effort}"\n'
    for key, (role, model, effort) in ROUTES.items()
)
CANDIDATE = hashlib.sha256(b"replacement").hexdigest()
OLD = hashlib.sha256(b"original").hexdigest()


READINESS = dict(
    behavior="checked rendered output", changed_tests=[], exercised={}, affected=["reopen result"]
)
PROBE = dict(main="read result", alternate="read after replacement", expected="original semantics preserved")


def responsibilities(criteria):
    return {
        key: dict(failure=f"{key} lost after replacement", observe=f"read {key} from the new consumer")
        for key in criteria
    }


class Caller(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.coord = Path(temp.name).resolve()
        self.personal = self.coord / "preferences.toml"
        self.personal.write_text(BASE, encoding="utf-8")
        self.settings: dict = dict(
            host="local",
            project="skills",
            roots=[str(ROOT)],
            checkout=str(ROOT),
            coord=str(self.coord),
            controller="main",
            contract="d" * 64,
            layers={"personal": str(self.personal)},
        )
        self.head = subprocess.check_output(
            ["git", "--no-optional-locks", "-C", str(ROOT), "rev-parse", "HEAD"],
            text=True,
        ).strip()

    def call(self, action, request=None, refusal=None):
        proc = subprocess.run(
            [sys.executable, "-B", str(CLI), action, "--coord", str(self.coord)],
            input=json.dumps(request).encode(),
            capture_output=True,
            cwd=self.coord,
        )
        self.assertEqual(proc.returncode, 0 if refusal is None else 2, proc.stdout + proc.stderr)
        result = json.loads(proc.stdout)
        if refusal is not None:
            self.assertIn(refusal, result["refused"])
        return result

    def start(self, *, floor=False):
        if floor:
            self.personal.write_text(BASE.replace("rounds = 3", "rounds = 3\nmemory_floor = 100"))
        preview = self.call("preview", self.settings)
        self.binding = self.call(
            "init",
            dict(run="test", settings=self.settings, revision=preview["revision"], approval="author/1"),
        )
        for person, route in (("lead", "lead"), ("one", "code"), ("two", "bulk")):
            self.enroll(person, route)
        self.open("task")

    def observation(self, person, route):
        _, model, effort = ROUTES[route]
        return dict(
            source=f"host/{person}",
            subject=person,
            host="local",
            project="skills",
            cwd=str(ROOT),
            checkout=str(ROOT),
            roots=[str(ROOT)],
            coord=str(self.coord),
            head=self.head,
            model=model,
            effort=effort,
        )

    def enroll(self, person, route, refusal=None, **changes):
        args = dict(subject=person, route=route, observation=self.observation(person, route) | changes)
        return self.call("enroll", dict(self.binding, actor="main", args=args), refusal)

    def act(self, action, actor, number, refusal=None, task="task", **args):
        if action in ("ready", "submit"):
            args.setdefault("readiness", READINESS)
        if action in ("start-check", "begin-assessment"):
            args.setdefault("probe", PROBE)
        if action == "open":
            args.setdefault("responsibilities", responsibilities(args["criteria"]))
        if action == "resolve" and "review" in args:
            review = args["review"]
            args["review"] = {"responsibilities": responsibilities(review["criteria"]), **review}
        if (
            action == "assess"
            and args.get("role") == "verifier"
            and refusal is None
            and "examination" not in args
        ):
            start = self.act("begin-assessment", actor, number, task=task, candidate=args["candidate"])
            if not start.get("reuse"):
                args["examination"] = start["examination"]
        return self.call(
            action, dict(self.binding, task=task, attempt=number, actor=actor, args=args), refusal
        )

    def open(self, task):
        self.act(
            "open",
            "main",
            0,
            task=task,
            owner="lead",
            authority="decision/1",
            criteria={"content": "matches", "custody": "contained"},
        )

    def assign(self, worker, number, refusal=None, task="task", **changes):
        route = "bulk" if worker == "two" else "code"
        args = dict(
            worker=worker,
            grant=f"{task}/{worker}",
            resource="shared",
            mode="native",
            memory=0,
            observation=self.observation(worker, route),
        )
        return self.act("assign", "lead", number, refusal, task=task, **(args | changes))

    def submit(self, worker, number, candidate, refusal=None):
        return self.act(
            "submit",
            worker,
            number,
            refusal,
            grant=f"task/{worker}",
            candidate=candidate,
            source=f"chat/{worker}",
            payload="replacement" if candidate == CANDIDATE else "original",
        )

    def assess(self, role, actor, number, refusal=None, **changes):
        args = dict(
            role=role,
            scores=dict(overall=9, content=9, custody=9),
            cases=dict(
                content=dict(actual="matches", reference=f"{actor}/output"),
                custody=dict(actual="contained", reference=f"{actor}/paths"),
            ),
            candidate=CANDIDATE,
            objections=[],
        )
        return self.act("assess", actor, number, refusal, **(args | changes))


class Improvement(Caller):
    def passing(self, *, rounds=3, checks=3):
        self.personal.write_text(
            BASE.replace("threshold = 9", "threshold = 8").replace(
                "rounds = 3", f"rounds = {rounds}\nverification_rounds = {checks}"
            )
        )
        self.start()
        self.enroll("judge", "verify")
        self.enroll("reader", "review")
        self.assign("one", 0)
        original = self.submit("one", 1, OLD)
        self.assess(
            "reviewer",
            "reader",
            1,
            candidate=OLD,
            scores=dict(overall=8, content=9, custody=8),
            refinements=["check keyboard dismissal"],
        )
        response = self.assess("verifier", "judge", 1, candidate=OLD)
        self.assertEqual(response["state"], "verified")
        self.assertEqual(response["improvement_available"], rounds > 1 and checks > 1)
        return self.coord / original["artifact"]

    def improve(self, refusal=None):
        return self.act(
            "improve",
            "lead",
            1,
            refusal,
            candidate=OLD,
            source="existing authority",
            finding="check keyboard dismissal",
        )

    def test_lower_dimension_keeps_original_without_refunding_rounds(self):
        original = self.passing(rounds=2)
        self.act("accept", "lead", 1, "refinements", candidate=OLD, source="premature")
        self.improve()
        self.assertEqual(self.call("status")["passing"][0]["candidate"], OLD)
        self.assign("two", 1)
        self.submit("two", 2, OLD, "separate revision")
        newer = self.coord / self.submit("two", 2, CANDIDATE)["artifact"]
        self.assess("verifier", "judge", 2)
        self.assertEqual(original.read_bytes(), b"original")
        result = self.assess("reviewer", "reader", 2, scores=dict(overall=9, content=8, custody=9))
        self.assertEqual((result["lower"], result["state"], result["round"]), (["content"], "exhausted", 2))
        self.act("accept", "lead", 2, "verified required", candidate=CANDIDATE, source="ignore regression")
        self.act("keep-pass", "lead", 2, "wrong decision candidate", candidate=CANDIDATE, source="wrong")
        self.act(
            "investigate",
            "reader",
            2,
            criterion="content",
            finding="scope uncertain",
            evidence="closed state",
            systemic=False,
        )
        self.act("keep-pass", "lead", 2, "material finding", candidate=OLD, source="still open")
        self.act("resolve-finding", "reader", 2, criterion="content", evidence="confined to revision")
        original.write_bytes(b"tampered")
        self.act("keep-pass", "lead", 2, "result bytes changed", candidate=OLD, source="stale")
        original.write_bytes(b"original")
        chosen = self.act("keep-pass", "lead", 2, candidate=OLD, source="regression in replacement only")
        self.assertEqual(chosen["attempt"], 1)
        self.assertFalse(newer.exists())
        status = self.call("status")
        self.assertEqual((status["verification_usage"]["ordinary"], status["outcomes"][0]["rounds"]), (2, 2))
        self.assertFalse(status["passing"])
        self.assertEqual(
            self.act("integrate", "main", 1, candidate=OLD, source="joined")["payload"], "original"
        )
        self.act("retire", "main", 1, candidate=OLD, source="done")
        self.assertFalse(original.exists())

    def test_matching_and_stronger_scores_promote_only_after_both(self):
        original = self.passing()
        self.improve()
        self.assign("two", 1)
        self.submit("two", 2, CANDIDATE)
        self.assess("reviewer", "reader", 2)
        self.act("accept", "lead", 2, "verified required", candidate=CANDIDATE, source="missing verifier")
        self.assertTrue(original.exists())
        self.assess("verifier", "judge", 2)
        self.assertTrue(original.exists())
        self.act("accept", "lead", 2, candidate=CANDIDATE, source="both checked")
        self.assertFalse(original.exists())
        self.assertEqual(
            self.act("integrate", "main", 2, candidate=CANDIDATE, source="joined")["payload"], "replacement"
        )
        self.act("retire", "main", 2, candidate=CANDIDATE, source="done")

    def test_next_iteration_protects_the_stronger_pass_for_each_role(self):
        original = self.passing()
        self.improve()
        self.assign("two", 1)
        stronger = self.coord / self.submit("two", 2, CANDIDATE)["artifact"]
        self.assess("reviewer", "reader", 2)
        self.assess("verifier", "judge", 2)
        self.act("improve", "lead", 2, candidate=CANDIDATE, source="continue", finding="test keyboard repeat")
        self.assertFalse(original.exists())
        self.assign("one", 2, grant="distinct")
        payload = "third revision"
        third = hashlib.sha256(payload.encode()).hexdigest()
        self.act("submit", "one", 3, grant="distinct", candidate=third, payload=payload, source="keys")
        self.assess("reviewer", "reader", 3, candidate=third)
        result = self.assess(
            "verifier", "judge", 3, candidate=third, scores=dict(overall=8, content=9, custody=9)
        )
        self.assertEqual(result["lower"], ["overall"])
        self.assertTrue(stronger.exists())
        self.act("keep-pass", "lead", 3, "wrong decision candidate", candidate=OLD, source="superseded")
        self.act("keep-pass", "lead", 3, candidate=CANDIDATE, source="keep higher confidence")
        self.assertEqual(
            self.act("integrate", "main", 2, candidate=CANDIDATE, source="joined")["payload"], "replacement"
        )
        self.act("retire", "main", 2, candidate=CANDIDATE, source="done")
        self.assertFalse(stronger.exists())

    def test_spent_verification_stops_improvement(self):
        self.passing(checks=1)
        self.improve("no improvement allowance")
        self.act("accept", "lead", 1, candidate=OLD, source="no more examinations")

    def test_spent_review_stops_improvement(self):
        self.passing(rounds=1)
        self.improve("no improvement allowance")
        self.act("accept", "lead", 1, candidate=OLD, source="no more reviews")

    def test_floor_conflict_requires_a_whole_approved_scale(self):
        base = BASE.replace("threshold = 9", "threshold = 5")
        self.personal.write_text(base)
        self.call("preview", self.settings, "conflicts")
        policy = """
[scoring]
plan="verification plan / author approval"
good_from=5
bands={"0-4"="rework","5-9"="good","10"="excellent"}
top_proof={journey="integrated journey"}
"""
        self.personal.write_text(base + policy.replace("5-9", "6-9"))
        self.call("preview", self.settings, "cover 0 through 10")
        self.personal.write_text(base + policy.replace("5-9", "4-9"))
        self.call("preview", self.settings, "overlap")
        self.personal.write_text(base + policy)
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        scores = dict(overall=5, content=10, custody=5)
        self.assess(
            "reviewer",
            "reader",
            1,
            "missing fields",
            scores=scores,
            assurance=dict(content=dict(formal="different plan")),
        )
        self.assess(
            "reviewer", "reader", 1, scores=scores, assurance=dict(content=dict(journey="integrated journey"))
        )
        self.assess("verifier", "judge", 1, scores=dict(overall=5, content=6, custody=5))
        self.act("accept", "lead", 1, candidate=CANDIDATE, source="approved plan")

    def test_perfect_marks_need_path_and_formal_evidence(self):
        self.start()
        self.enroll("reader", "review")
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        scores = dict(overall=10, content=10, custody=10)
        self.assess("reviewer", "reader", 1, "missing fields", scores=scores)
        proofs = {
            key: dict(paths="all transitions/" + key, formal="model invariant/" + key) for key in scores
        }
        self.assertTrue(self.assess("reviewer", "reader", 1, scores=scores, assurance=proofs)["passed"])


class Workflow(Caller):
    def test_replacement_and_independent_acceptance(self):
        self.start()
        self.assign("one", 0)
        self.act("interrupt", "lead", 1, source="interrupt/request")
        self.assign("two", 1, "assignment unavailable")
        self.submit("one", 1, OLD, "not active")
        self.act("stopped", "lead", 1, source="host/stop")
        self.assertEqual(self.assign("two", 1)["attempt"], 2)
        self.submit("one", 1, OLD, "superseded")
        self.submit("one", 2, OLD, "wrong grant or worker")
        self.assertEqual(list(self.coord.glob("result-*")), [])
        result = self.submit("two", 2, CANDIDATE)
        artifact = self.coord / result["artifact"]
        self.assertEqual(artifact.read_bytes(), b"replacement")
        self.submit("one", 1, OLD, "superseded")
        self.enroll("inspector", "review")
        self.enroll("challenger", "verify")
        self.assess("reviewer", "two", 2, "expected enrolled reviewer")
        self.assess("reviewer", "inspector", 2, "wrong assessment candidate", candidate=OLD)
        self.assess("reviewer", "inspector", 2)
        self.act("accept", "lead", 2, "verified required", candidate=CANDIDATE, source="premature")
        self.assess("verifier", "challenger", 2)
        self.act("hold", "main", 2, hold="freeze", source="author/2")
        self.act("accept", "lead", 2, "held", candidate=CANDIDATE, source="stale")
        self.act("resume", "main", 2, "hold mismatch", hold="other", source="wrong")
        self.act("resume", "main", 2, hold="freeze", source="author/3")
        self.act("accept", "lead", 2, "wrong decision candidate", candidate=OLD, source="old")
        self.act("accept", "lead", 2, candidate=CANDIDATE, source="accepted")
        self.act("integrate", "lead", 2, "wrong decision owner", candidate=CANDIDATE, source="join")
        artifact.write_bytes(b"original")
        self.act("integrate", "main", 2, "result bytes changed", candidate=CANDIDATE, source="joined")
        artifact.write_bytes(b"replacement")
        joined = self.act("integrate", "main", 2, candidate=CANDIDATE, source="joined")
        self.assertEqual(joined["payload"], "replacement")
        self.act("retire", "main", 2, candidate=CANDIDATE, source="retained")
        self.submit("two", 2, CANDIDATE, "retired")
        status = self.call("status")
        self.assertEqual(status["outcomes"], [])
        self.assertFalse(artifact.exists())
        self.assertFalse(status["attempts"])

    def test_rework_with_identical_bytes_requires_fresh_receipts_and_authority(self):
        self.start()
        self.enroll("inspector", "review")
        self.enroll("challenger", "verify")
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        failed = self.assess("reviewer", "inspector", 1, scores=dict(overall=9, content=9, custody=8))
        self.assertEqual(failed, {"state": "rework", "round": 1, "passed": False})
        self.assign("two", 1)
        self.submit("two", 2, CANDIDATE)
        self.assess("verifier", "challenger", 1, "superseded")
        self.assess("verifier", "challenger", 2, "wrong assessment candidate", candidate=OLD)
        self.assertEqual(self.call("status")["outcomes"][0]["rounds"], 1)
        self.assess("verifier", "challenger", 2)
        self.act("accept", "lead", 2, "verified required", candidate=CANDIDATE, source="one-vote")
        verified = self.assess("reviewer", "inspector", 2)
        self.assertEqual(verified, {"state": "verified", "round": 2, "passed": True})
        self.act("accept", "lead", 2, candidate=CANDIDATE, source="current")
        self.act("hold", "main", 2, hold="freeze", source="before-join")
        self.act("integrate", "main", 2, "held", candidate=CANDIDATE, source="stale-join")
        database = self.coord / "workflow.sqlite3"
        before = database.read_bytes()
        (outcome,) = self.call("status")["outcomes"]
        self.assertEqual(database.read_bytes(), before)
        self.assertEqual((outcome["state"], outcome["hold"], outcome["attempt"]), ("accepted", "freeze", 2))
        self.act("resume", "main", 2, hold="freeze", source="released")
        joined = self.act("integrate", "main", 2, candidate=CANDIDATE, source="joined")
        self.assertEqual(joined["payload"], "replacement")
        self.act("hold", "main", 2, hold="keep", source="before-retire")
        self.act("retire", "main", 2, "held", candidate=CANDIDATE, source="too-soon")
        self.act("resume", "main", 2, hold="keep", source="resolved")
        self.act("retire", "main", 2, candidate=CANDIDATE, source="retained")
        self.assertFalse(self.call("status")["outcomes"])
        self.assertFalse(list(self.coord.glob("result-*")))

    def test_absolute_configuration_layer_required_even_when_relative_file_exists(self):
        self.call("preview", self.settings)
        for path in (self.personal.name, str(self.coord / ".." / self.coord.name / self.personal.name)):
            with self.subTest(path=path):
                self.call("preview", self.settings | {"layers": {"personal": path}}, "absolute")
        self.assertFalse((self.coord / "workflow.sqlite3").exists())

    def test_adverse_review_with_one_perfect_dimension_consumes_its_round(self):
        self.start()
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        self.enroll("inspector", "review")
        cases = dict(
            content=dict(actual="matches", reference="observed/content"),
            custody=dict(actual="escaped", reference="observed/custody"),
        )
        self.assess(
            "reviewer",
            "inspector",
            1,
            "perfect score",
            scores=dict(overall=7, content=7, custody=10),
            assurance={"custody": {"paths": "fixture/all-paths", "formal": "fixture/containment"}},
            cases=cases,
        )
        result = self.assess(
            "reviewer",
            "inspector",
            1,
            scores=dict(overall=7, content=10, custody=7),
            assurance={"content": {"paths": "fixture/all-inputs", "formal": "fixture/content-equality"}},
            cases=cases,
            objections=["Custody criterion failed"],
        )
        self.assertEqual(result, dict(state="rework", round=1, passed=False))
        self.assign("two", 1)
        self.assertEqual(self.call("status")["outcomes"][0]["rounds"], 1)

    def test_distinct_resource_cannot_release_a_stopping_worker(self):
        self.start()
        self.assign("one", 0, resource="A")
        self.act("interrupt", "lead", 1, source="interrupt/request")
        self.assign("two", 1, "assignment unavailable", resource="B")
        (outcome,) = self.call("status")["outcomes"]
        self.assertEqual((outcome["attempt"], outcome["state"], outcome["live"]), (1, "stopping", 1))
        self.act("stopped", "main", 1, source="host/stop")
        self.assertEqual(self.assign("two", 1, resource="B")["attempt"], 2)

    def test_frozen_configuration_and_placement(self):
        project = self.coord / "project.toml"
        project.write_text("version=1\n[limits]\nthreshold=8\n")
        self.settings["layers"]["project"] = str(project)
        first = self.call("preview", self.settings)
        project.write_text("# Same meaning\nversion = 1\n[limits]\nthreshold = 8\n")
        self.assertEqual(first, self.call("preview", self.settings))
        project.write_text("version=1\n[limits]\nthreshold=8.5\n")
        self.call("preview", self.settings, "integer")
        project.write_text("version=1\n[limits]\nthreshold=9\n")
        self.call(
            "init",
            dict(run="test", settings=self.settings, revision=first["revision"], approval="author/1"),
            "preview changed",
        )
        self.assertFalse((self.coord / "workflow.sqlite3").exists())
        self.start()
        project.write_text("not TOML")
        actual = self.call("status")["config"]
        self.assertEqual(actual["limits"], {"threshold": 9, "rounds": 3})
        self.assertEqual(actual["origins"]["limits.threshold"], "project")
        for key, value in (
            ("project", "same-label"),
            ("host", "remote"),
            ("model", "luna"),
            ("effort", "medium"),
            ("subject", "impostor"),
            ("head", "0" * 40),
            ("coord", str(ROOT)),
            ("cwd", str(self.coord)),
        ):
            with self.subTest(key=key):
                self.enroll("extra", "code", f"wrong {key}", **{key: value})
        self.enroll("extra", "code", "project roots changed", roots=[str(ROOT), str(self.coord)])
        self.assign("one", 0, "containment unavailable", mode="write")
        self.assign(
            "one", 0, "wrong project", observation=self.observation("one", "code") | {"project": "moved"}
        )
        self.assertEqual(self.call("status")["outcomes"][0]["state"], "ready")

    def test_state_alias_and_interrupted_transaction(self):
        self.start()
        self.assign("one", 0)
        database = self.coord / "workflow.sqlite3"
        before = self.call("status")
        aborted = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                "import os, sqlite3, sys\n"
                "db = sqlite3.connect(sys.argv[1])\n"
                "db.execute('BEGIN IMMEDIATE')\n"
                "db.execute(\"UPDATE outcome SET state='retired'\")\n"
                "os._exit(23)",
                str(database),
            ]
        )
        self.assertEqual(aborted.returncode, 23)
        self.assertEqual(self.call("status"), before)
        alias = self.coord / "other-owner.sqlite3"
        os.link(database, alias)
        self.submit("one", 1, OLD, "unsafe state path")
        self.assertFalse(list(self.coord.glob("result-*")))
        alias.unlink()
        self.assertEqual(self.call("status"), before)
        with sqlite3.connect(database) as db:
            db.execute("UPDATE run SET config='{}'")
        db.close()
        self.call("status", refusal="configuration changed")

    def test_concurrent_claims_and_interruption(self):
        self.start(floor=True)
        self.open("other")
        with ThreadPoolExecutor(2) as pool:
            jobs = [
                pool.submit(
                    subprocess.run,
                    [sys.executable, "-B", str(CLI), "assign", "--coord", str(self.coord)],
                    input=json.dumps(
                        dict(
                            self.binding,
                            task=task,
                            actor="lead",
                            attempt=0,
                            args=dict(
                                worker=worker,
                                grant=f"{task}/{worker}",
                                resource=resource,
                                memory=30,
                                available=150,
                                mode="native",
                                observation=self.observation(worker, route),
                            ),
                        )
                    ).encode(),
                    capture_output=True,
                )
                for task, worker, route, resource in (
                    ("task", "one", "code", "A"),
                    ("other", "two", "bulk", "B"),
                )
            ]
        results = [future.result() for future in jobs]
        self.assertEqual(sorted(result.returncode for result in results), [0, 2])
        (denied,) = [json.loads(r.stdout) for r in results if r.returncode]
        self.assertIn("memory", denied["refused"])
        rows = self.call("status")["outcomes"]
        (running,) = [r for r in rows if r["live"]]
        (pending,) = [r for r in rows if not r["live"]]
        other = "one" if running["worker"] == "two" else "two"
        self.act("interrupt", "lead", 1, task=running["id"], source="request")
        self.assign(other, 0, "memory", task=pending["id"], memory=30, available=150)
        self.assign(
            other, 0, "UNIQUE", task=pending["id"], resource=running["resource"].upper(), available=150
        )
        self.enroll("light", "code")
        self.open("light")
        self.assign("light", 0, task="light", resource="independent", available=150)
        self.act("stopped", "lead", 1, task=running["id"], source="stop")
        self.assertEqual(
            self.assign(other, 0, task=pending["id"], memory=30, available=150)["state"], "active"
        )

    def test_a_failed_review_consumes_a_round_even_without_verification(self):
        self.start()
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        self.enroll("assessor", "review")
        self.assess("reviewer", "assessor", 1, "integer", scores=dict(overall=9.5, content=9, custody=10))
        self.assess("reviewer", "assessor", 1, "missing fields", cases={})
        self.assess(
            "reviewer",
            "assessor",
            1,
            "perfect score",
            scores=dict(overall=10, content=10, custody=10),
            objections=["missing proof"],
        )
        self.assess(
            "reviewer",
            "assessor",
            1,
            scores=dict(overall=0, content=0, custody=0),
            objections=["wrong output"],
        )
        self.assign("two", 1)
        self.submit("two", 2, CANDIDATE)
        self.assess("reviewer", "assessor", 2)
        self.assertEqual(self.call("status")["outcomes"][0]["rounds"], 2)

    @unittest.skipUnless(sys.platform == "win32", "Windows directory share modes")
    def test_live_submission_blocks_directory_replacement(self):
        import ctypes
        from ctypes import wintypes
        import time

        self.start()
        self.assign("one", 0)
        api = ctypes.WinDLL("kernel32", use_last_error=True)
        open_dir = api.CreateFileW
        open_dir.argtypes = (
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        )
        open_dir.restype = wintypes.HANDLE
        api.CloseHandle.argtypes = (wintypes.HANDLE,)

        def can_rename():
            # Request DELETE access without modifying the directory while the child starts.
            h = open_dir(str(self.coord), 0x10000, 7, None, 3, 0x02000000, None)
            if h == wintypes.HANDLE(-1).value:
                self.assertEqual(ctypes.get_last_error(), 32)
                return False
            api.CloseHandle(h)
            return True

        req = dict(
            self.binding,
            actor="one",
            task="task",
            attempt=1,
            args=dict(
                candidate=CANDIDATE,
                payload="replacement",
                grant="task/one",
                source="native/1",
                readiness=READINESS,
            ),
        )
        with tempfile.TemporaryDirectory(dir=self.coord.parent) as sibling:
            target = Path(sibling) / "redirected"
            db = sqlite3.connect(self.coord / "workflow.sqlite3")
            self.addCleanup(db.close)
            db.execute("BEGIN IMMEDIATE")
            self.assertTrue(can_rename())
            with subprocess.Popen(
                [sys.executable, "-B", str(CLI), "submit", "--coord", str(self.coord)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=sibling,
            ) as child:
                try:
                    assert child.stdin
                    child.stdin.write(json.dumps(req).encode())
                    child.stdin.close()
                    deadline = time.monotonic() + 4
                    while can_rename() and time.monotonic() < deadline:
                        time.sleep(0.01)
                    self.assertIsNone(child.poll())
                    self.assertFalse(can_rename())
                    with self.assertRaises(PermissionError):
                        self.coord.rename(target)
                finally:
                    if target.exists():
                        target.rename(self.coord)
                    db.rollback()
                child.wait(timeout=12)
                assert child.stdout and child.stderr
                response = child.stdout.read()
                self.assertEqual(child.returncode, 0, (response, child.stderr.read()))
                output = json.loads(response)
            self.assertTrue(can_rename())
            self.assertEqual(list(Path(sibling).iterdir()), [])
            self.assertEqual((self.coord / output["artifact"]).read_bytes(), b"replacement")
