"""Exercise audience and evidence boundaries through the installed-style controller."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import test_workflow as f


class Visibility(f.Caller):
    def setUp(self):
        super().setUp()
        if self._testMethodName == "test_exhaustion_needs_author_decision":
            self.personal.write_text(f.BASE.replace("rounds = 3", "rounds = 1"))
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")

    def command(self, action, actor="main", refusal=None, **args):
        if action == "flag" and "attempt" not in args:
            row = next(item for item in self.call("status")["outcomes"] if item["id"] == args["task"])
            args.update(attempt=row["attempt"], generation=row["generation"])
        return self.call(action, dict(self.binding, actor=actor, args=args), refusal)

    def snapshot(self):
        return {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.coord.iterdir() if p.is_file()
        }

    def prove(self):
        self.assign("one", 0)
        self.submit("one", 1, f.CANDIDATE)
        self.assess("reviewer", "reader", 1)
        self.assess("verifier", "judge", 1)
        self.act("accept", "lead", 1, candidate=f.CANDIDATE, source="accepted")

    def check_reserved(self, reason, responsible="main"):
        before = self.snapshot()
        for viewer in ("main", "lead"):
            row = self.command("catch-up", viewer)["outcomes"][0]
            self.assertIn(reason, row["gaps"])
            self.assertIsNone(row["evidence"])
            self.assertEqual((row["owner"], row["next"]), ("lead", responsible))
        limited = self.command("catch-up", "other")["outcomes"][0]
        self.assertEqual(limited["gaps"], ["evidence pending"])
        self.assertEqual(limited["next"], "lead")
        self.assertEqual(before, self.snapshot())
        dashboard = self.command("dashboard", previous=None)
        html = Path(dashboard["path"]).read_text(encoding="utf-8")
        self.assertIn("Next</span>" + responsible, html)
        self.assertIn(reason, html)
        self.assertEqual(dashboard["progress"]["demonstrated"], 0)

    def test_held_integration_keeps_controller_authority(self):
        self.enroll("other", "lead")
        self.prove()
        self.act("integrate", "main", 1, candidate=f.CANDIDATE, source="joined")
        self.act("hold", "main", 1, hold="freeze", source="review pending")
        self.check_reserved("held")

    def test_invalidated_retirement_requires_controller_resolution(self):
        self.enroll("other", "lead")

        def record(previous, wording, source):
            self.command(
                "record",
                id="delivery",
                scope="target",
                owner="author",
                kind="author",
                wording=wording,
                source=source,
                previous=previous,
                verifier="judge",
                attestation="review/" + source,
            )

        record(0, "old", "first")
        self.act("depend", "lead", 0, premise="delivery", version=1, source="first")
        self.prove()
        self.act("integrate", "main", 1, candidate=f.CANDIDATE, source="joined")
        self.act("retire", "main", 1, candidate=f.CANDIDATE, source="retired")
        record(1, "replacement", "second")
        self.assertFalse(self.command("catch-up")["outcomes"])

    def test_strategy_blocks_retirement_until_the_independent_reply(self):
        self.enroll("other", "lead")
        self.prove()
        self.act("integrate", "main", 1, candidate=f.CANDIDATE, source="joined")
        self.act("challenge", "lead", 1, reason="aging delivery")
        self.check_reserved("independent strategy review due", "independent verifier")
        self.act("retire", "main", 1, "strategy check required", candidate=f.CANDIDATE, source="premature")
        self.act(
            "strategy",
            "judge",
            1,
            source="independent alternatives",
            cause="stale input",
            approach="refresh before use",
            control="change input after check",
            before="consumed stale input",
            after="stale input refused",
        )
        self.act("retire", "main", 1, candidate=f.CANDIDATE, source="settled")
        self.assertFalse(self.command("catch-up")["outcomes"])

    def test_author_decision_preserves_concurrent_hold(self):
        self.enroll("other", "lead")
        self.prove()
        self.act("integrate", "main", 1, candidate=f.CANDIDATE, source="joined")
        self.command("flag", task="task", kind="author", detail="changed meaning", source="input")
        self.act("hold", "main", 1, hold="freeze", source="paused")
        self.check_reserved("author decision pending", "author")
        self.assertIn("held", self.command("catch-up")["outcomes"][0]["gaps"])

    def test_read_only_idle_owner_missing_artifact_and_longest_dependency(self):
        self.open("parent")
        self.open("all")
        for child, parent in (("all", "parent"), ("parent", "task")):
            self.act(
                "depend", "lead", 0, task=child, upstream=parent, source="order", agreement="needs output"
            )
        self.prove()
        before = self.snapshot()
        view = self.command("catch-up")
        self.assertEqual(before, self.snapshot())
        self.assertEqual(view["progress"], {"total": 3, "demonstrated": 0})
        self.assertEqual(view["longest_unproved_path"], ["task", "parent", "all"])
        self.assertEqual(view["owners"]["lead"]["live"], 0)
        self.assertIn("task", view["owners"]["lead"]["outstanding"])
        self.assertIsNone(view["forecast"])
        self.act("integrate", "main", 1, candidate=f.CANDIDATE, source="joined")
        view = self.command("catch-up")
        self.assertEqual(view["progress"]["demonstrated"], 1)
        self.assertEqual(view["longest_unproved_path"], ["parent", "all"])
        artifact = self.coord / view["outcomes"][-1]["evidence"]["artifact"]
        self.assertEqual(artifact.read_bytes(), b"replacement")
        artifact.write_bytes(b"changed")
        prior = self.snapshot()
        current = self.command("catch-up")
        self.assertEqual(current["progress"]["demonstrated"], 0)
        self.assertIn("result bytes changed", current["outcomes"][-1]["gaps"])
        self.assertEqual(prior, self.snapshot())

    def test_discovery_is_selective_and_a_reader_cannot_get_the_dashboard(self):
        self.enroll("other", "lead")
        self.act(
            "open", "main", 0, task="scope", owner="other", criteria=dict(result="proof"), authority="order"
        )
        self.command(
            "flag",
            task="scope",
            kind="author",
            detail="owner-specific behavior decision",
            source="decision/9",
        )
        self.command("flag", task="task", kind="fact", detail="inspect files", source="research/2")
        before = self.snapshot()
        lead = self.command("catch-up", "lead")
        self.assertEqual(len(lead["outcomes"]), 2)
        self.assertNotIn("owner-specific", json.dumps(lead))
        self.assertNotIn("decision/9", json.dumps(lead))
        self.assertIn("inspect files", json.dumps(lead))
        self.assertIn("owner-specific", json.dumps(self.command("catch-up", "other")))
        for actor in ("one", "reader", "judge", "unknown"):
            self.command("catch-up", actor, "coordinator")
            self.command("dashboard", actor, "private dashboard", previous=None)
        self.assertEqual(before, self.snapshot())
        self.command("clear-flag", task="scope", flag="decision/9", source="author/answer")
        self.assertEqual([x["kind"] for x in self.command("catch-up")["flags"]], ["fact"])

    def test_memory_is_optional_and_drops_superseded_suggestions(self):
        for key in ("rule", "unrelated"):
            self.command(
                "record",
                id=key,
                scope="local",
                kind="proposal",
                owner="lead",
                wording="possible " + key,
                source=key + "/1",
                previous=0,
                verifier="judge",
                attestation="review",
            )
        selection = dict(task="task", premise="rule", role="coordinator", version=1, source="include")
        request = dict(task="task", project="skills", subjects=["rule", "unrelated"])
        self.command("select-fact", refusal="disabled", **selection)
        self.command("recall-policy", enabled=True, source="on")
        self.command("select-fact", **selection)
        visible = self.command("recall", "lead", **request)
        self.assertFalse(visible["authority"])
        self.assertEqual([fact["wording"] for fact in visible["facts"]], ["possible rule"])
        self.command("recall", "lead", "wrong project", **dict(request, project="different"))
        self.command("recall", "reader", "worker", **request)
        self.act("depend", "lead", 0, "unconfirmed", premise="rule", source="by memory", version=1)
        self.assign("one", 0)
        self.assertEqual(self.command("recall", "one", **request)["facts"], [])
        self.command(
            "record",
            id="rule",
            scope="local",
            kind="author",
            owner="author",
            wording="approved scope",
            source="order/2",
            previous=1,
            verifier="judge",
            attestation="independent",
        )
        self.assertEqual(self.command("recall", "lead", **request)["facts"], [])
        self.command("select-fact", refusal="non-authoritative", **dict(selection, version=2))
        self.command("recall-policy", enabled=False, source="off")
        self.assertFalse(self.command("recall", "lead", **request)["enabled"])
        self.assertEqual(len(self.call("status")["premises"]), 3)

    def test_failed_attempt_and_author_decision_remain_visible_without_restarting(self):
        self.assign("one", 0)
        self.act(
            "failed",
            "one",
            1,
            source="result missing",
            grant="task/one",
            disposition="truncated",
            primary="interrupted",
        )
        self.open("other")
        self.command("flag", task="task", kind="fact", detail="Check partial output", source="inspect")
        self.command("flag", task="other", kind="author", detail="Change public behavior?", source="choice")
        before = self.snapshot()
        view = self.command("catch-up")
        self.assertEqual(view["owners"]["lead"], dict(live=0, outstanding=["other", "task"]))
        choice, failed = view["outcomes"]
        self.assertEqual((choice["next"], choice["gaps"]), ("author", ["author decision pending"]))
        self.assertEqual((failed["next"], failed["last_disposition"]), ("lead", "truncated"))
        self.assertEqual([f["owner"] for f in view["flags"] if f["kind"] == "fact"], ["lead"])
        self.assertEqual((view["progress"]["demonstrated"], view["forecast"]), (0, None))
        self.assertEqual(self.snapshot(), before)
        self.command("flag", task="task", kind="aging", detail="No integrated consumer", source="age/1")
        self.assign("two", 1, "strategy check required")
        self.act("strategy", "lead", 1, "expected enrolled verifier", source="self")
        self.act(
            "strategy",
            "judge",
            1,
            source="independent review",
            cause="stale input",
            approach="refresh before use",
            control="change input after check",
            before="consumed stale input",
            after="stale input refused",
        )
        self.assertEqual(self.command("catch-up")["owners"]["lead"]["live"], 0)
        self.assertEqual(len(self.call("status")["attempts"]), 1)

    def test_recall_is_bound_to_worker_and_current_version(self):
        self.command("recall-policy", enabled=True, source="enable")
        record = dict(
            id="limit",
            scope="local",
            kind="estimate",
            owner="lead",
            wording="two",
            source="estimate/1",
            previous=0,
            verifier="judge",
            attestation="review",
        )
        self.command("record", **record)
        self.command("select-fact", task="task", premise="limit", role="worker", version=1, source="choose")
        args = dict(task="task", project="skills", subjects=["limit"])
        self.command("recall", "one", "current worker", **args)
        self.assign("one", 0)
        self.command("recall", "two", "current worker", **args)
        self.command("recall", "one", "wrong project", **dict(args, project="another"))
        self.command("recall", "reader", "current worker", **args)
        self.assertEqual(self.command("recall", "lead", **args)["facts"], [])
        self.assertEqual(
            self.command("recall", "one", **args)["facts"],
            [dict(id="limit", scope="local", kind="estimate", wording="two", version=1)],
        )
        self.command("recall-policy", enabled=False, source="disable")
        self.assertEqual(self.command("recall", "one", **args)["facts"], [], "disabled memory escaped")
        self.command("recall-policy", enabled=True, source="restore")
        self.assertEqual(len(self.command("recall", "one", **args)["facts"]), 1)
        self.command("record", **dict(record, wording="three", source="estimate/2", previous=1))
        self.assertEqual(self.command("recall", "one", **args)["facts"], [])
        self.act("failed", "one", 1, source="cancelled by owner", grant="task/one", disposition="cancelled")
        self.command("recall", "one", "current worker", **args)

    def test_replacing_an_active_route_closes_recall_and_marks_dashboard_stale(self):
        self.assign("one", 0)
        args = dict(task="task", project="skills", subjects=["limit"])
        self.assertEqual(self.command("recall", "one", **args)["facts"], [])
        first = self.command("dashboard", previous=None)
        self.personal.write_text(f.BASE.replace('model="sol"\neffort="low"', 'model="new-sol"\neffort="low"'))
        impact = self.command("impact", settings=self.settings)
        changed = self.command(
            "configure", settings=self.settings, expected=impact["expected"], approval="scope/2"
        )
        self.command("recall", "one", "wrong run or revision", **args)
        self.binding["revision"] = changed["revision"]
        self.command("recall", "one", "no current assignment", **args)
        self.assertFalse(self.command("dashboard-check")["current"])
        view = self.command("catch-up")
        self.assertEqual(view["outcomes"][0]["state"], "stopping")
        self.assertEqual(view["custody"]["reservations"][0]["worker"], "one")
        self.assertEqual(self.command("dashboard-check")["snapshot"], first["snapshot"])

    def test_exhaustion_needs_author_decision(self):
        self.assign("one", 0)
        self.submit("one", 1, f.CANDIDATE)
        result = self.assess("reviewer", "reader", 1, scores=dict(overall=8, content=8, custody=9))
        self.assertEqual(result["state"], "exhausted")
        row = self.command("catch-up")["outcomes"][0]
        self.assertIn("assessment limit exhausted", row["gaps"])
        self.assertEqual(row["next"], "author")
        html = Path(self.command("dashboard", previous=None)["path"]).read_text(encoding="utf-8")
        self.assertIn("assessment limit exhausted", html)

    def test_late_flag_cannot_reopen_retired_work(self):
        self.prove()
        self.act("integrate", "main", 1, candidate=f.CANDIDATE, source="joined")
        self.act("retire", "main", 1, candidate=f.CANDIDATE, source="released")
        self.command(
            "flag",
            task="task",
            kind="author",
            detail="late choice",
            source="delayed",
            attempt=1,
            generation=0,
            refusal="retired",
        )
        self.assertEqual(self.command("catch-up")["progress"]["demonstrated"], 0)

    def test_delayed_observation_cannot_silently_change_ownership(self):
        self.assign("one", 0)
        args = dict(task="task", attempt=1, generation=0)
        self.command("flag", **args, kind="author", detail="unresolved choice", source="choice")
        self.act("failed", "one", 1, source="cancelled by owner", grant="task/one", disposition="cancelled")
        self.assign("two", 1)
        self.command(
            "flag", **args, kind="aging", detail="previous owner", source="delayed", refusal="obsolete"
        )
        self.command(
            "flag",
            **dict(args, attempt=2, generation=1),
            kind="risk",
            detail="generation",
            source="other",
            refusal="obsolete",
        )
        flags = self.command("catch-up")["flags"]
        self.assertEqual([(r["attempt"], r["source"]) for r in flags], [(1, "choice")])
        self.assertFalse(self.call("status")["challenges"])

    def test_proof_rechecks_recorded_inputs_even_when_the_result_still_matches(self):
        bound = self.coord / "brief.txt"
        bound.write_bytes(b"expected")
        entry = dict(file=bound.name, sha256=hashlib.sha256(bound.read_bytes()).hexdigest())
        self.assign("one", 0, inputs=dict(version=2, current={"case": entry}, historical={}, shared={}))
        self.submit("one", 1, f.CANDIDATE)
        self.assess("reviewer", "reader", 1)
        self.assess("verifier", "judge", 1)
        self.act("accept", "lead", 1, candidate=f.CANDIDATE, source="accepted")
        self.act("integrate", "main", 1, candidate=f.CANDIDATE, source="joined")
        dashboard = self.command("dashboard", previous=None)
        self.assertEqual(dashboard["progress"]["demonstrated"], 1)
        for data in (b"changed", None):
            if data:
                bound.write_bytes(data)
            else:
                bound.unlink()
            view = self.command("catch-up")
            self.assertEqual(view["progress"]["demonstrated"], 0, "stale integrated claim")
            self.assertIn("input", str(view["outcomes"][0]["gaps"]).lower())
            self.assertFalse(self.command("dashboard-check")["current"])
            self.assertEqual(self.call("status")["outcomes"][0]["candidate"], f.CANDIDATE)

    def test_repeated_payloads_share_bytes_but_not_receipts(self):
        payload = "Repeated fixture Δ\n" * 5000
        candidate = hashlib.sha256(payload.encode()).hexdigest()
        names = []
        for number, worker in enumerate(["one", "two"], 1):
            self.assign(worker, number - 1)
            receipt = self.act(
                "submit",
                worker,
                number,
                grant="task/" + worker,
                source="case/" + worker,
                candidate=candidate,
                payload=payload,
            )
            names.append(receipt["artifact"])
            if number == 1:
                self.assess(
                    "reviewer", "reader", 1, candidate=candidate, scores=dict(overall=8, content=8, custody=9)
                )
        self.assertEqual(names[0], names[1], "duplicate payload stored")
        self.assertEqual(len(list(self.coord.glob("result-*"))), 1)
        stored = self.coord / names[0]
        self.assertLess(stored.stat().st_size, len(payload.encode()))
        import gzip

        self.assertEqual(gzip.decompress(stored.read_bytes()), payload.encode())
        attempts = self.call("status")["attempts"]
        self.assertEqual(
            [(a["worker"], a["number"], a["result_ref"], a["artifact"]) for a in attempts],
            [("one", 1, "case/one", names[0]), ("two", 2, "case/two", names[0])],
        )
        self.assess("reviewer", "reader", 2, candidate=candidate)
        self.assess("verifier", "judge", 2, candidate=candidate)
        self.act("accept", "lead", 2, candidate=candidate, source="accepted")
        joined = self.act("integrate", "main", 2, candidate=candidate, source="joined")
        self.assertEqual(joined["payload"], payload)
        damaged = stored.read_bytes()
        for changed in (damaged[:-1], damaged + b"suffix", b"plain"):
            stored.write_bytes(changed)
            self.assertEqual(self.command("catch-up")["progress"]["demonstrated"], 0)
        stored.write_bytes(damaged)
        self.assertEqual(self.command("catch-up")["progress"]["demonstrated"], 1)

    def test_dashboard_refresh_requires_the_last_artifact_and_never_advances_work(self):
        isolated = subprocess.run([sys.executable, "-I", "-B", str(f.CLI), "--help"], capture_output=True)
        self.assertEqual(isolated.returncode, 0, isolated.stderr)
        self.prove()
        self.act("integrate", "main", 1, candidate=f.CANDIDATE, source="joined")
        before = self.snapshot()
        first = self.command("dashboard", previous=None)
        path = Path(first["path"])
        self.assertEqual(path, self.coord / "progress.html")
        self.assertEqual(first["snapshot"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertTrue(first["current"])
        self.assertIn("Recorded result", path.read_text(encoding="utf-8"))
        self.assertEqual(self.command("dashboard", previous=first["snapshot"]), first)
        self.assertEqual(self.snapshot(), dict(before, **{"progress.html": first["snapshot"]}))
        self.open("pending")
        self.command("flag", kind="aging", task="pending", detail="</script><img src=x>", source="queue")
        self.assertFalse(self.command("dashboard-check")["current"])
        prior = self.snapshot()
        self.command("dashboard", refusal="changed", previous=None)
        second = self.command("dashboard", previous=first["snapshot"])
        self.assertNotEqual(first["snapshot"], second["snapshot"])
        self.assertEqual(self.snapshot(), dict(prior, **{"progress.html": second["snapshot"]}))
        html = path.read_text(encoding="utf-8")
        self.assertNotIn("<img", html)
        for marker in ("&lt;img", "strategy review due", "Content-Security-Policy", "dashboard-check"):
            self.assertIn(marker, html)
        self.assertEqual(self.call("status")["challenges"][0]["reason"], "</script><img src=x>")
        path.write_bytes(b"foreign")
        self.command("dashboard", refusal="unrecognized", previous=hashlib.sha256(b"foreign").hexdigest())
        self.assertEqual(path.read_bytes(), b"foreign")
