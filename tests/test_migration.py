"""A paused workload moves between real portable callers without reviving prior authority."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import shutil
import subprocess
import sys

import test_workflow as w


class Migration(w.Caller):
    def setUp(self):
        super().setUp()
        original = w.CLI
        self.addCleanup(setattr, w, "CLI", original)
        self.old = self.coord / "source"
        self.new = self.coord / "target"
        for directory in [self.old, self.new]:
            for skill in ("orchestrate-work", "configure-orchestration"):
                shutil.copytree(
                    original.parents[2] / skill / "scripts",
                    directory / skill / "scripts",
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
        dashboard = self.new / "orchestrate-work/scripts/workcore/dashboard.py"
        style = dashboard.read_text(encoding="utf8")
        upgraded = style.replace("#f6f6f2", "#fafafa")
        self.assertNotEqual(style, upgraded)
        dashboard.write_text(upgraded, encoding="utf8")
        self.select(self.old)
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        self.records = {key: key + ".md" for key in ("plan", "verification", "custody")}
        for key, filename in self.records.items():
            (self.coord / filename).write_text("Historical " + key, encoding="utf8")

    def select(self, root):
        w.CLI = root / "orchestrate-work/scripts/workflow.py"

    def move(self, root, step, args, *, actor="main", operation=None, refusal=None):
        command = {k: self.binding[k] for k in ("run", "revision")}
        command.update(actor=actor, args=args)
        if operation:
            command["operation"] = operation
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(root / "configure-orchestration/scripts/configure.py"),
                "migration-" + step,
            ],
            cwd=self.coord,
            input=json.dumps(dict(coord=str(self.coord), command=command)).encode(),
            capture_output=True,
            timeout=45,
        )
        self.assertEqual(proc.returncode, 2 if refusal else 0, (step, proc.stdout, proc.stderr))
        answer = json.loads(proc.stdout)
        if refusal:
            self.assertIn(refusal, answer["refused"])
        return answer

    def preview(self, source, target, refusal=None):
        return self.move(source, "preview", dict(target=str(target), records=self.records), refusal=refusal)

    def prepare(self, source, target, op):
        before = self.call("status")
        result = self.preview(source, target)
        self.assertEqual(before, self.call("status"))
        self.assertNotEqual(
            result["proposal"]["source"]["contents"], result["proposal"]["target"]["contents"]
        )
        request = dict(proposal=result["proposal"], approval="author/" + op)
        receipt = self.move(source, "stage", request, operation=op)
        self.assertEqual(self.move(source, "stage", request, operation=op), receipt)
        self.assertEqual(receipt["expected"], result["expected"])
        pending = self.call("recover", dict(self.binding, actor="main"))
        self.assertEqual(pending["runtime"]["pending"], op)
        self.assertEqual(pending["runtime_history"][-1]["proposal"], result["proposal"])
        return dict(id=op, expected=receipt["expected"], source="comparison/" + op)

    def test_transfer_lost_response_and_rollback_preserve_actual_work(self):
        self.assign("one", 0)
        self.submit("one", 1, w.CANDIDATE)
        self.assess("reviewer", "reader", 1)
        self.assess("verifier", "judge", 1)
        self.act("hold", "main", 1, hold="pause", source="author/stay")
        before = self.call("status")
        proof = self.prepare(self.old, self.new, "first")
        self.act("resume", "main", 1, "migration in progress", hold="pause", source="early")
        self.move(self.new, "apply", proof, operation="activate", refusal="independent verification")
        self.move(self.new, "verify", proof, operation="reconcile", actor="lead", refusal="verifier")
        self.move(self.new, "verify", proof, operation="reconcile", actor="judge")
        approved = proof | dict(source="approved/transfer")
        self.move(self.new, "apply", approved, operation="activate")
        self.call("status", refusal="wrong runtime pin")
        self.select(self.new)
        receipt = self.move(self.new, "apply", approved, operation="activate")
        self.assertEqual(receipt, dict(id="first", epoch=1, stage="selected"))
        self.move(self.new, "apply", proof, operation="activate", refusal="different migration operation")
        after = self.call("status")
        self.assertEqual(after["runtime"]["active"]["root"], str(self.new))
        self.assertIsNone(after["runtime"]["pending"])
        for key in ("outcomes", "attempts", "participants", "revision", "config", "effects"):
            self.assertEqual(after[key], before[key])
        self.assertEqual(after["outcomes"][0]["rounds"], 1)
        self.act("resume", "main", 1, "stale runtime epoch", hold="pause", source="old")
        self.binding["epoch"] = 1
        self.act("accept", "lead", 1, "outcome held", candidate=w.CANDIDATE, source="premature")
        back = self.prepare(self.new, self.old, "back")
        self.move(self.old, "verify", back, operation="reverse", actor="judge")
        self.move(self.old, "apply", back | dict(source="approved/rollback"), operation="restore")
        self.call("status", refusal="wrong runtime pin")
        self.select(self.old)
        self.assertEqual(self.call("status")["outcomes"], before["outcomes"])
        self.assertEqual(self.call("status")["runtime"]["epoch"], 2)
        self.act("resume", "main", 1, "stale runtime epoch", hold="pause", source="old")
        self.assertEqual(self.move(self.new, "apply", approved, operation="activate"), receipt)
        self.assertEqual(self.call("status")["runtime"]["epoch"], 2)
        self.binding["epoch"] = 2
        self.act("resume", "main", 1, hold="pause", source="separate approval")
        self.act("accept", "lead", 1, candidate=w.CANDIDATE, source="accepted")
        self.assertEqual(
            self.act("integrate", "main", 1, candidate=w.CANDIDATE, source="joined")["payload"], "replacement"
        )

    def test_changed_checkpoint_and_changed_caller_require_new_review(self):
        self.preview(self.old, self.new, "hold every open")
        self.assign("one", 0)
        self.act("hold", "main", 1, hold="stop", source="author")
        self.preview(self.old, self.new, "live attempt")
        self.act("interrupt", "main", 1, source="stop")
        self.act("stopped", "main", 1, source="confirmed")
        preview = self.preview(self.old, self.new)
        record = self.coord / "custody.md"
        record.write_text("updated", encoding="utf8")
        self.move(
            self.old,
            "stage",
            dict(proposal=preview["proposal"], approval="decision"),
            operation="stale",
            refusal="stale preview",
        )
        stage = self.prepare(self.old, self.new, "stage")
        self.move(self.new, "verify", stage, actor="judge", operation="verify")
        record.write_text("replacement", encoding="utf8")
        self.move(self.new, "apply", stage, operation="switch", refusal="checkpoint changed")
        record.write_text("updated", encoding="utf8")
        guard = self.new / "orchestrate-work/scripts/workcore/store.py"
        guard.write_bytes(guard.read_bytes() + b"\n")
        self.move(self.new, "apply", stage, operation="switch", refusal="proposed runtime")
        self.move(self.old, "abort", stage, operation="cancel")
        self.preview(self.old, self.new, "incompatible runtime")
        self.assertEqual(self.call("status")["outcomes"][0]["hold"], "stop")

    def test_two_controllers_cannot_complete_opposing_decisions(self):
        self.act("hold", "main", 0, hold="paused", source="author")
        stage = self.prepare(self.old, self.new, "move")
        self.move(self.new, "verify", stage, actor="judge", operation="verify")

        def decide(kind):
            try:
                return self.move(self.new if kind == "apply" else self.old, kind, stage, operation=kind)
            except AssertionError as error:
                self.assertIn("not the staged transfer", str(error))
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            answers = list(pool.map(decide, ("apply", "abort")))
        self.assertEqual(sum(bool(a) for a in answers), 1)
        winner, loser = (self.new, self.old) if answers[0] else (self.old, self.new)
        self.select(loser)
        self.call("status", refusal="wrong runtime pin")
        self.select(winner)
        current = self.call("status")
        self.assertEqual(current["runtime"], dict(epoch=1, active=current["runtime"]["active"], pending=None))
        self.assertEqual(current["runtime"]["active"]["root"], str(winner))
        self.assertEqual(current["outcomes"][0]["hold"], "paused")

    def test_lost_monitor_does_not_revive_withdrawn_launch(self):
        self.open("news")

        def record(version, statement):
            args = dict(
                id="plan",
                scope="delivery",
                owner="author",
                kind="author",
                wording=statement,
                source=statement,
                previous=version,
                verifier="judge",
                attestation="compared/" + statement,
            )
            self.call("record", dict(self.binding, actor="main", args=args))

        record(0, "before")
        self.act("depend", "lead", 0, task="news", premise="plan", version=1, source="recorded")
        self.act("subscribe", "lead", 0, upstream="news", source="schedule")
        self.assign("one", 0)
        self.act("revoke", "main", 1, grant="task/one", source="withdraw")
        self.act("stopped", "main", 1, source="confirmed")
        self.act("resolve", "main", 1, generation=1, source="owner")
        record(1, "after")
        for key, n in [("news", 0), ("task", 1)]:
            self.act("hold", "main", n, task=key, hold="pause", source="stop")
        notice = dict(topic="news", serial=1)
        pending = self.call("status")["pending"]
        self.assertTrue(pending)
        self.act("wake", "lead", 1, "held", **notice)
        proof = self.prepare(self.old, self.new, "move")
        self.move(self.new, "verify", proof, actor="judge", operation="check")
        self.move(self.new, "apply", proof, operation="apply")
        self.select(self.new)
        recovered = self.call("recover", dict(self.binding, actor="lead"))
        self.assertEqual(recovered["epoch"], 1)
        self.assertTrue(all(o["held"] for o in recovered["outcomes"]))
        self.act("wake", "lead", 1, "stale runtime epoch", **notice)
        self.binding["epoch"] = 1
        self.act("wake", "lead", 1, "held", **notice)
        self.act("sample", "main", 1, "outcome held", available=2000, used=20, source="now")
        after = self.call("status")
        self.assertEqual(after["pending"], pending)
        self.assertEqual(after["deliveries"], [])
        self.act("resume", "main", 1, hold="pause", source="resumption")
        self.act("sample", "main", 1, "not running", available=2000, used=20, source="after")
        self.act("wake", "lead", 1, **notice)
        self.assign("two", 1, "UNIQUE", grant="task/one")
        self.assertFalse(any(a["live"] for a in self.call("status")["attempts"]))
        self.assign("two", 1, grant="separately-authorized")

    def test_transfer_rechecks_bound_files_across_attempts_and_requires_fresh_verification(self):
        def entry(name):
            path = self.coord / name
            path.write_bytes(name.encode())
            return dict(file=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())

        self.assign(
            "one", 0, inputs=dict(version=2, current={"early": entry("first.txt")}, historical={}, shared={})
        )
        self.act("interrupt", "lead", 1, source="requested")
        self.act("stopped", "lead", 1, source="stopped")
        inputs = {key: {"case": entry(key + ".txt")} for key in ("current", "historical", "shared")}
        self.assign("two", 1, inputs=dict(version=2, **inputs))
        self.submit("two", 2, w.CANDIDATE)
        self.assess("reviewer", "reader", 2)
        self.assess("verifier", "judge", 2)
        self.act("accept", "lead", 2, candidate=w.CANDIDATE, source="accepted")
        self.act("integrate", "main", 2, candidate=w.CANDIDATE, source="joined")
        self.act("hold", "main", 2, hold="pause", source="stop")
        proof = self.prepare(self.old, self.new, "move")
        self.move(self.new, "verify", proof, actor="judge", operation="check")
        before = self.call("status")
        self.assertEqual([a["number"] for a in before["attempts"]], [2])
        # The stopped worker's inputs are no longer live. Only the caller owns this file.
        (self.coord / "first.txt").unlink()
        for name in ("current.txt", "historical.txt", "shared.txt"):
            with self.subTest(name=name):
                path = self.coord / name
                original = path.read_bytes()
                path.write_bytes(b"changed")
                self.move(self.new, "apply", proof, operation="select", refusal="input digest mismatch")
                path.unlink()
                self.move(self.new, "apply", proof, operation="select", refusal="retained input unavailable")
                self.assertEqual(self.call("status"), before)
                path.write_bytes(original)
        self.move(self.old, "abort", proof, operation="cancel")
        self.binding["epoch"] = 1
        fresh = self.prepare(self.old, self.new, "fresh")
        self.move(self.new, "apply", fresh, operation="select", refusal="independent verification required")
        self.move(self.new, "verify", fresh, actor="judge", operation="recheck")
        self.move(self.new, "apply", fresh, operation="select")
        self.select(self.new)
        after = self.call("status")
        self.assertEqual(after["runtime"]["epoch"], 2)
        self.assertEqual(after["outcomes"], before["outcomes"])
        self.assertEqual(after["charges"], before["charges"])
        self.assertEqual(after["attempts"], before["attempts"])

    def test_recheck_retained_work_before_effect_and_cancel_on_drift(self):
        self.assign("one", 0)
        self.submit("one", 1, w.CANDIDATE)
        self.act("hold", "main", 1, hold="pause", source="stop")
        page = self.call("dashboard", dict(self.binding, actor="main", args=dict(previous=None)))
        proof = self.prepare(self.old, self.new, "move")
        self.call(
            "dashboard",
            dict(self.binding, actor="main", args=dict(previous=page["snapshot"])),
            "migration in progress",
        )
        self.move(self.new, "verify", proof, actor="judge", operation="check")
        result = self.coord / ("result-" + w.CANDIDATE + ".txt")
        result.write_bytes(b"edited")
        self.move(self.new, "apply", proof, operation="apply", refusal="result bytes changed")
        cancel = self.move(self.old, "abort", proof, operation="cancel")
        self.assertEqual(cancel, self.move(self.old, "abort", proof, operation="cancel"))
        self.assertEqual(self.call("status")["runtime"]["epoch"], 1)
        self.move(self.new, "apply", proof, operation="apply", refusal="not the staged transfer")
        self.call(
            "dashboard",
            dict(self.binding, actor="main", args=dict(previous=page["snapshot"])),
            "stale runtime epoch",
        )
        self.binding["epoch"] = 1
        result.write_bytes(b"replacement")
        self.assertFalse(self.call("dashboard-check", dict(self.binding, actor="main", args={}))["current"])
        current = self.call(
            "dashboard", dict(self.binding, actor="main", args=dict(previous=page["snapshot"]))
        )
        self.assertTrue(current["current"])
        self.assertNotEqual(page["snapshot"], current["snapshot"])
