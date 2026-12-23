"""Exercise retirement through the public controller and its on-disk outputs."""

from contextlib import closing
import json
import os
import subprocess
import sys
import test_workflow
import sqlite3
from pathlib import Path

from test_workflow import Caller, CANDIDATE, OLD


class Retirement(Caller):
    def setUp(self):
        super().setUp()
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")

    def dispose(self, task="task", number=1):
        return self.act("retire", "main", number, task=task, candidate=CANDIDATE, source="confirmed-use")

    def passed(self, task="task", number=1):
        self.assess("verifier", "judge", number, task=task)
        self.assess("reviewer", "reader", number, task=task)
        self.act("accept", "lead", number, task=task, candidate=CANDIDATE, source="local")
        return self.act("integrate", "main", number, task=task, candidate=CANDIDATE, source="used")

    def test_release_at_each_boundary_and_retry_a_locked_copy(self):
        self.assign("one", 0)
        bad = self.coord / self.submit("one", 1, OLD)["artifact"]
        self.assess("reviewer", "reader", 1, candidate=OLD, objections=["first-failure"])
        self.assign("two", 1)
        code = self.coord / self.submit("two", 2, CANDIDATE)["artifact"]
        self.assertTrue(bad.exists())
        self.assess("verifier", "judge", 2)
        self.assertFalse(bad.exists())
        status = self.call("status")
        self.assertEqual([entry["number"] for entry in status["attempts"]], [2])
        self.assertEqual(status["failure_summaries"][0]["failed_attempts"], 1)
        self.assess("reviewer", "reader", 2)
        self.act("accept", "lead", 2, candidate=CANDIDATE, source="approval")
        self.assertTrue(code.is_file())
        with closing(sqlite3.connect(self.coord / "workflow.sqlite3")) as db:
            self.assertFalse(db.execute("SELECT * FROM assessment").fetchall())
        self.act("integrate", "main", 2, candidate=CANDIDATE, source="used")
        if os.name == "nt":
            with code.open("rb"):
                self.assertTrue(self.dispose(number=2)["cleanup_pending"])
            self.act("cleanup", "main", 0)
        else:
            self.dispose(number=2)
        self.assertFalse(code.exists())
        state = self.call("status")
        for key in ("failure_summaries", "attempts", "terminal", "cleanup_pending", "effects"):
            self.assertEqual(state[key], [], key)
        self.assertEqual(self.call("recover", dict(self.binding, actor="lead"))["pending"], [])

    def test_a_live_input_consumer_retains_the_producer_result(self):
        self.open("sibling")
        self.assign("one", 0)
        path = self.coord / self.submit("one", 1, CANDIDATE)["artifact"]
        self.assign(
            "two",
            0,
            task="sibling",
            inputs=dict(
                version=2,
                current={},
                historical={},
                shared={"contract": dict(file=path.name, sha256=CANDIDATE)},
            ),
        )
        self.passed()
        self.dispose()
        self.assertEqual(path.read_bytes(), b"replacement")
        self.act(
            "submit",
            "two",
            1,
            task="sibling",
            grant="sibling/two",
            candidate=OLD,
            payload="original",
            source="consumed input",
        )
        for role, actor in [("reviewer", "reader"), ("verifier", "judge")]:
            self.assess(role, actor, 1, candidate=OLD, task="sibling")
        for action, actor in [("accept", "lead"), ("integrate", "main"), ("retire", "main")]:
            self.act(action, actor, 1, task="sibling", candidate=OLD, source="live")
        self.assertFalse(path.exists())

    def test_two_live_owners_and_unrelated_data(self):
        untouched = self.coord / ("result-" + "0" * 64 + ".txt")
        untouched.write_bytes(b"author")
        self.open("sibling")
        for task, worker in (("task", "one"), ("sibling", "two")):
            self.assign(worker, 0, task=task)
            result = self.act(
                "submit",
                worker,
                1,
                task=task,
                grant=f"{task}/{worker}",
                candidate=CANDIDATE,
                payload="replacement",
                source="output",
            )
        path = self.coord / result["artifact"]
        self.passed()
        self.dispose()
        self.assertTrue(path.exists())
        self.assertEqual(self.passed("sibling")["payload"], "replacement")
        self.dispose("sibling")
        self.assertFalse(path.exists())
        self.assertEqual(untouched.read_bytes(), b"author")

    def test_unidentified_creation_never_adopts_an_empty_replacement(self):
        self.assign("one", 0)
        request = dict(
            self.binding,
            task="task",
            actor="one",
            attempt=1,
            operation="early",
            args=dict(
                grant="task/one",
                payload="replacement",
                source="worker",
                candidate=CANDIDATE,
                readiness=test_workflow.READINESS,
            ),
        )
        injection = """
import os,sys,runpy,sqlite3
sys.path.insert(0,os.path.dirname(sys.argv[1]))
connect=sqlite3.connect
def stop(sql):
    if sql.startswith("UPDATE pending_write SET token"):
        os._exit(78)
def observed(*args, **kwargs):
    db=connect(*args,**kwargs)
    db.set_trace_callback(stop)
    return db
sqlite3.connect=observed
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name="__main__")
"""

        def interrupt(action, operation):
            stopped = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    injection,
                    str(test_workflow.CLI),
                    action,
                    "--coord",
                    str(self.coord),
                ],
                input=json.dumps(operation).encode(),
                capture_output=True,
                cwd=self.coord,
            )
            self.assertEqual(stopped.returncode, 78, stopped.stdout + stopped.stderr)

        allocate = request | dict(actor="lead", operation="allocation", args={"lifetime": "review"})
        interrupt("scratch", allocate)
        (owned,) = self.coord.glob("scratch-*")
        owned.rename(self.coord / "parked-folder")
        owned.mkdir()
        replacement = owned.stat()
        self.call("scratch", allocate, "unconfirmed creation")
        self.assertTrue(os.path.samestat(replacement, owned.stat()))
        owned.rename(self.coord / "protected-folder")
        self.assertEqual(self.call("scratch", allocate)["replayed"], "allocation")
        self.assertTrue(owned.is_dir())
        interrupt("submit", request)
        (staged,) = self.coord.glob("creating-*")
        parked = self.coord / "parked"
        staged.rename(parked)
        staged.touch()
        alien = staged.stat()
        self.call("submit", request, "unconfirmed creation")
        self.assertTrue(os.path.samestat(alien, staged.stat()))
        self.assertEqual(staged.read_bytes(), b"")
        self.assertFalse(list(self.coord.glob("result-*")))
        self.assertIn(staged.name, self.call("status")["unconfirmed_creations"])
        staged.rename(self.coord / "protected")
        self.assertEqual(self.call("submit", request)["replayed"], "early")
        self.assertFalse(self.call("status")["publication_pending"])
        self.assertEqual(self.passed()["payload"], "replacement")
        self.dispose()
        self.assertEqual((self.coord / "protected").read_bytes(), b"")
        self.assertEqual(parked.read_bytes(), b"")
        self.assertFalse(owned.exists())
        self.assertTrue((self.coord / "protected-folder").is_dir())

    def test_interrupted_publication_replays_without_adopting_replacement(self):
        self.assign("one", 0)
        request = dict(
            self.binding,
            task="task",
            actor="one",
            attempt=1,
            operation="publish",
            args=dict(
                candidate=CANDIDATE,
                payload="replacement",
                grant="task/one",
                source="delivery",
                readiness=test_workflow.READINESS,
            ),
        )
        injection = """
import os, sys, runpy
sys.path.insert(0,os.path.dirname(sys.argv[1]))
from workcore import retirement
publish=retirement.publication
def interrupt(*args):
    publish(*args)
    os._exit(77)
retirement.publication=interrupt
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name="__main__")
"""
        stopped = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                injection,
                str(test_workflow.CLI),
                "submit",
                "--coord",
                str(self.coord),
            ],
            input=json.dumps(request).encode(),
            capture_output=True,
            cwd=self.coord,
        )
        self.assertEqual(stopped.returncode, 77, stopped.stdout + stopped.stderr)
        (filename,) = self.call("status")["publication_pending"]
        result = self.coord / filename
        self.assertEqual(result.read_bytes(), b"replacement")
        saved = self.coord / "original"
        result.rename(saved)
        result.write_bytes(b"replacement")
        self.call("submit", request, "published result replaced")
        self.assertEqual(result.read_bytes(), b"replacement")
        result.unlink()
        saved.rename(result)
        self.assertEqual(self.call("submit", request)["replayed"], "publish")
        self.assertFalse(self.call("status")["publication_pending"])
        self.assertFalse(list(self.coord.glob("creating-*")))
        self.assertEqual(self.passed()["payload"], "replacement")
        self.dispose()
        self.assertFalse(result.exists())

    def test_interrupted_deletion_cannot_recreate_pending_bytes(self):
        self.open("sibling")
        self.assign("one", 0)
        code = self.coord / self.submit("one", 1, CANDIDATE)["artifact"]
        self.passed()
        self.assign("two", 0, task="sibling")
        # A crash after unlink leaves the committed removal intent without its receipt.
        with closing(sqlite3.connect(self.coord / "workflow.sqlite3")) as db:
            token = db.execute("SELECT identity FROM owned WHERE filename=?", (code.name,)).fetchone()[0]
        self.dispose()
        with closing(sqlite3.connect(self.coord / "workflow.sqlite3")) as db, db:
            db.execute("INSERT INTO pending_removal VALUES(?,?,NULL)", (code.name, token))

        def resubmit(refusal=None):
            return self.act(
                "submit",
                "two",
                1,
                refusal,
                task="sibling",
                grant="sibling/two",
                source="second",
                candidate=CANDIDATE,
                payload="replacement",
            )

        resubmit("cleanup pending")
        self.assertFalse(code.exists())
        self.act("cleanup", "main", 0)
        code.write_bytes(b"replacement")
        resubmit("unowned result")
        self.assertEqual(code.read_bytes(), b"replacement")
        code.unlink()
        self.assertEqual(resubmit()["state"], "submitted")
        self.passed("sibling")
        self.dispose("sibling")
        self.assertFalse(code.exists())

    def test_scratch_tree_replacement_is_never_swept(self):
        self.assign("one", 0)
        owned = Path(self.act("scratch", "lead", 1, lifetime="failure")["path"])
        (owned / "capture").write_bytes(b"old")
        parked = owned.with_name("moved")
        owned.rename(parked)
        owned.mkdir()
        other = owned / "author"
        other.write_bytes(b"keep")
        self.submit("one", 1, CANDIDATE)
        self.passed()
        self.assertTrue(self.call("status")["cleanup_pending"])
        self.assertEqual(other.read_bytes(), b"keep")
        owned.rename(self.coord / "protected")
        parked.rename(owned)
        self.act("cleanup", "main", 0)
        self.assertFalse(owned.exists())
        self.assertEqual((self.coord / "protected/author").read_bytes(), b"keep")
