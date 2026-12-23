"""Adversarial journeys through workflow.py. All permissions are fixture inputs."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import subprocess
import sys

import test_workflow as fixture
from test_workflow import BASE, CANDIDATE, Caller


class Continuity(Caller):
    def control(self, action, *, actor="main", refusal=None, **args):
        return self.call(action, dict(self.binding, actor=actor, args=args), refusal)

    def state(self, key="task"):
        return next(row for row in self.call("status")["outcomes"] if row["id"] == key)

    def premise(self, previous, statement, source, **changes):
        options = dict(
            id="loader.Q43",
            scope="loader",
            owner="author",
            kind="author",
            wording=statement,
            source=source,
            previous=previous,
            verifier="judge",
            attestation="semantic/" + source,
        )
        return self.control("record", **(options | changes))

    def test_correction_between_dispatch_and_protected_write(self):
        self.start()
        self.enroll("judge", "verify")
        self.enroll("peer", "lead")
        self.open("guide")
        self.open("independent")
        first = self.premise(0, "Browser only", "old")
        self.act("depend", "lead", 0, premise="loader.Q43", version=first["version"], source="owner/1")
        self.act(
            "depend",
            "lead",
            0,
            task="guide",
            upstream="task",
            source="producer/ack",
            agreement="consumer/ack",
        )
        self.act("subscribe", "lead", 0, task="guide", upstream="task", source="follow")
        self.assign("one", 0)
        self.assign("two", 0, task="independent", resource="other")
        request = dict(
            self.binding,
            actor="one",
            task="task",
            attempt=1,
            args=dict(
                grant="task/one",
                candidate=CANDIDATE,
                payload="replacement",
                source="worker/1",
                readiness=fixture.READINESS,
            ),
        )
        # Pause the actual entry point after parsing its complete input, immediately before acquiring the
        # transaction that checks the grant and publishes the controller's file.
        harness = """
import io, runpy, sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).parent))
import workcore.runtime as runtime
original=runtime.transaction
gate=sys.stdin.buffer
def barrier(*a,**kw):
    print("waiting",flush=True)
    assert gate.readline()==b"go\\n"
    return original(*a,**kw)
runtime.transaction=barrier
sys.stdin=io.TextIOWrapper(io.BytesIO(gate.readline()))
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name="__main__")
"""
        with subprocess.Popen(
            [sys.executable, "-B", "-c", harness, str(fixture.CLI), "submit", "--coord", str(self.coord)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=self.coord,
        ) as child:
            assert child.stdin and child.stdout
            try:
                child.stdin.write(json.dumps(request).encode() + b"\n")
                child.stdin.flush()
                self.assertEqual(child.stdout.readline().strip(), b"waiting")
                second = self.premise(1, "SSR with warning unless browser requested", "correction")
                self.assertEqual(second["affected"], ["guide", "task"])
                self.assertEqual(self.state()["state"], "stopping")
                self.assertEqual(self.state("independent")["state"], "active")
            finally:
                output, err = child.communicate(b"go\n", timeout=15)
        self.assertEqual(child.returncode, 2, err)
        self.assertIn("invalidated", json.loads(output)["refused"])
        self.assertEqual(list(self.coord.glob("result-*")), [])
        self.assertEqual(self.state()["live"], 1)
        self.act("stopped", "lead", 1, source="observed/stop")
        self.act("resolve", "main", 1, "stale correction", generation=0, source="old")
        self.act(
            "resolve",
            "main",
            1,
            generation=1,
            source="reconciled",
            review=dict(
                criteria={"content": "matches", "custody": "contained"},
                verifier="judge",
                attestation="review/reconciled",
            ),
        )
        self.act("transfer", "lead", 1, "controller", owner="peer", receipt="peer/1", source="lead/2")
        self.act("transfer", "main", 1, owner="peer", receipt="peer/1", source="main/3")
        self.assign("one", 1, "coordinator required")
        self.assertEqual(self.state()["owner"], "peer")
        self.assertEqual(self.state("guide")["generation"], 1)
        self.assertEqual(self.state("guide")["blocked"], 1)
        self.assign("one", 0, "invalidated", task="guide")
        self.assertEqual(self.call("status")["outcomes"][0]["id"], "guide")

    def pool(self, key="task", units=4):
        self.control("allocate", id="organization", unit="checks", ceiling=units, authority="author/cap")
        self.control(
            "allocate",
            id="owners",
            unit="checks",
            ceiling=units,
            parent="organization",
            authority="allocation/1",
        )
        self.act("budget", "main", 0, task=key, pool="owners")

    def test_improvement_needs_remaining_capacity_in_every_resource_pool(self):
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        self.pool(units=2)
        self.control("allocate", id="time", unit="minutes", ceiling=1, authority="author/cap")
        self.act("budget", "main", 0, pool="time")
        units = {"checks": 1, "minutes": 1}
        self.assign("one", 0, reserve=units)
        self.act(
            "submit",
            "one",
            1,
            grant="task/one",
            payload="replacement",
            candidate=CANDIDATE,
            source="worker",
            charges=units,
        )
        self.assess("reviewer", "reader", 1, refinements=["keyboard repeat"])
        passed = self.assess("verifier", "judge", 1)
        self.assertFalse(passed["improvement_available"])
        choice = dict(candidate=CANDIDATE, source="keep valid delivery")
        self.act("improve", "lead", 1, "no improvement allowance", finding="keyboard repeat", **choice)
        self.assertEqual(self.state()["state"], "verified")
        self.assertFalse(self.call("status")["passing"])
        self.act("accept", "lead", 1, **choice)
        self.assertEqual(self.act("integrate", "main", 1, **choice)["payload"], "replacement")

    def test_shared_budget_can_run_out_after_the_offer(self):
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        self.pool(units=2)
        self.open("peer")
        self.act("budget", "main", 0, task="peer", pool="owners")
        self.assign("one", 0, reserve={"checks": 1})
        self.act(
            "submit",
            "one",
            1,
            grant="task/one",
            payload="replacement",
            candidate=CANDIDATE,
            source="worker",
            charges={"checks": 1},
        )
        self.assess("reviewer", "reader", 1, refinements=["keyboard repeat"])
        self.assertTrue(self.assess("verifier", "judge", 1)["improvement_available"])
        self.assign("two", 0, task="peer", reserve={"checks": 1})
        choice = dict(candidate=CANDIDATE, source="decision", finding="keyboard repeat")
        self.act("improve", "lead", 1, "no improvement allowance", **choice)
        self.act("interrupt", "lead", 1, task="peer", source="unused")
        self.act("stopped", "lead", 1, task="peer", source="release", charges={"checks": 0})
        self.assertEqual(self.act("improve", "lead", 1, **choice)["state"], "rework")

    def test_committed_response_lost_then_paused(self):
        self.start()
        self.pool()
        self.assign("one", 0, reserve={"checks": 4})
        request = dict(
            self.binding,
            actor="one",
            task="task",
            attempt=1,
            operation="run.1",
            args=dict(
                readiness=fixture.READINESS,
                payload="replacement",
                candidate=CANDIDATE,
                grant="task/one",
                source="worker/1",
                charges={"checks": 3},
                observed=["alpha", "beta"],
                total=2,
            ),
        )
        # Drop stdout from the actual child. Only the exit status reaches its parent.
        subprocess.run(
            [sys.executable, "-B", str(fixture.CLI), "submit", "--coord", str(self.coord)],
            cwd=self.coord,
            input=json.dumps(request).encode(),
            stdout=subprocess.DEVNULL,
            check=True,
        )
        self.act("hold", "main", 1, hold="freeze", source="author/2")
        before = self.call("status")
        self.assertEqual(len(before["terminal"]), 1)
        self.assertEqual(before["terminal"][0]["total"], 2)
        self.assertEqual([r["consumed"] for r in before["charges"]], [3])
        self.assertEqual([r["remaining"] for r in before["allocations"] if r["id"] == "owners"], [1])
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.call("submit", request), range(2)))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0]["replayed"], "run.1")
        self.assertNotIn("payload", results[0]["receipt"])
        self.call("submit", request | {"actor": "two"}, "operation identity conflict")
        self.assertEqual(self.call("status"), before)
        self.assertEqual(self.state()["hold"], "freeze")
        self.assertEqual([p.read_bytes() for p in self.coord.glob("result-*")], [b"replacement"])

    def test_independent_limits_and_incomplete_failure(self):
        self.start()
        self.open("other")
        self.pool()
        self.act("budget", "main", 0, task="other", pool="owners")
        self.control(
            "allocate",
            id="over",
            parent="organization",
            unit="checks",
            ceiling=1,
            authority="bad",
            refusal="ceiling",
        )
        self.assign("one", 0, "missing fields")

        def claim(pair):
            task, worker = pair
            args = dict(
                worker=worker,
                grant=f"{task}/{worker}",
                resource=task,
                mode="native",
                memory=0,
                observation=self.observation(worker, "code" if worker == "one" else "bulk"),
                reserve={"checks": 3},
            )
            p = subprocess.run(
                [sys.executable, "-B", str(fixture.CLI), "assign", "--coord", str(self.coord)],
                cwd=self.coord,
                input=json.dumps(dict(self.binding, task=task, attempt=0, actor="lead", args=args)).encode(),
                capture_output=True,
            )
            return p.returncode, json.loads(p.stdout)

        with ThreadPoolExecutor(2) as pool:
            result = sorted(pool.map(claim, [("task", "one"), ("other", "two")]))
        self.assertEqual([code for code, _ in result], [0, 2])
        self.assertIn("allocation exhausted", result[1][1]["refused"])
        (row,) = [r for r in self.call("status")["outcomes"] if r["live"]]
        task, worker = row["id"], row["worker"]
        args = dict(
            grant=f"{task}/{worker}",
            disposition="failed",
            primary="compiler/first",
            reporter="reporter/second",
            source="terminal/1",
            observed=["first"],
        )
        self.act("failed", worker, 1, "incomplete population", task=task, total=2, **args)
        self.act("failed", worker, 1, task=task, **args)
        state = self.call("status")
        (rec,) = state["terminal"]
        self.assertEqual(
            (rec["primary_failure"], rec["reporter_failure"], rec["total"]),
            ("compiler/first", "reporter/second", None),
        )
        self.assertEqual(json.loads(rec["observed"]), ["first"])
        self.assertIsNone(state["charges"][0]["consumed"])
        other = "one" if worker == "two" else "two"
        self.assign(other, 1, "unreconciled reservation", task=task, reserve={"checks": 1})
        self.act("settle", "main", 1, task=task, charges={"checks": 2}, source="meter/1")
        self.assign(other, 1, task=task, reserve={"checks": 2})
        self.act(
            "failed",
            other,
            2,
            task=task,
            disposition="cancelled",
            observed=["known"],
            source="job/2",
            grant=f"{task}/{other}",
            charges={"checks": 1},
        )
        rows = self.call("status")["terminal"]
        self.assertEqual([r["disposition"] for r in rows], ["failed", "cancelled"])
        self.assertTrue(all(r["total"] is None for r in rows))

    def test_controlled_inputs_and_both_legacy_bindings(self):
        self.start(floor=True)
        self.pool()
        received = {"file": "input.txt", "sha256": CANDIDATE}
        p = self.coord / "input.txt"
        p.write_bytes(b"replacement")
        shared = {"stock": received}
        args = dict(version=1, current=shared, shared=shared, prior_tree=shared)
        self.assign(
            "one",
            0,
            "ambiguous historical namespace",
            available=109,
            inputs=args | dict(original_stock=shared),
            reserve={"checks": 1},
        )
        p.write_bytes(b"wrong")
        self.assign("one", 0, "input digest mismatch", available=109, inputs=args, reserve={"checks": 1})
        self.assertEqual(self.call("status")["charges"], [])
        p.write_bytes(b"replacement")
        self.assign(
            "one",
            0,
            "insufficient observed memory",
            memory=9,
            available=108,
            inputs=args,
            reserve={"checks": 1},
        )
        self.assign("one", 0, memory=9, available=109, inputs=args, reserve={"checks": 1})
        self.assertTrue(
            self.act("sample", "main", 1, source="meter/1", available=99, used=6)["stop_required"]
        )
        self.act("sample", "main", 1, "not running", source="meter/2", available=119, used=6)
        self.submit("one", 1, CANDIDATE, "not active")
        self.act("stopped", "main", 1, source="observed/stop", charges={"checks": 1})
        args["original_stock"] = args.pop("prior_tree")
        self.assign("two", 1, available=109, inputs=args, reserve={"checks": 2})
        p.write_bytes(b"changed")
        payload = dict(
            grant="task/two",
            candidate=CANDIDATE,
            payload="replacement",
            source="chat/two",
            charges={"checks": 1},
        )
        self.act("submit", "two", 2, "input digest mismatch", **payload)
        self.assertEqual(list(self.coord.glob("result-*")), [])
        p.write_bytes(b"replacement")
        self.act("submit", "two", 2, **payload)
        self.assertEqual(
            [r["disposition"] for r in self.call("status")["terminal"]], ["stopped", "submitted"]
        )

    def test_config_preview_replay_and_changed_placement(self):
        self.start()
        self.assign("one", 0)
        self.open("unrelated")
        self.assign("two", 0, task="unrelated", resource="distinct")
        initial = self.call("status")
        self.personal.write_text(BASE.replace('model="sol"\neffort="low"', 'model="new-sol"\neffort="low"'))
        self.assertEqual(initial, self.call("status"))
        preview = self.control("impact", settings=self.settings)
        self.assertEqual(
            (preview["routes"], preview["affected"], preview["owners"]), (["code"], ["task"], ["lead"])
        )
        args = dict(settings=self.settings, expected=preview["expected"], approval="author/change")
        self.control("configure", actor="lead", refusal="controller", **args)
        self.control("configure", refusal="impact changed", **(args | dict(expected="wrong")))
        self.assertEqual(initial["revision"], self.call("status")["revision"])
        change = dict(self.binding, actor="main", operation="accepted-change", args=args)
        result = self.call("configure", change)
        self.assertEqual(self.call("configure", change)["receipt"]["revision"], result["revision"])
        self.submit("one", 1, CANDIDATE, "wrong run or revision")
        self.binding["revision"] = result["revision"]
        self.assertEqual(self.state()["state"], "stopping")
        self.assertEqual(self.state("unrelated")["state"], "active")
        self.act("stopped", "main", 1, source="observed")
        self.act("resolve", "main", 1, generation=1, source="rebind")
        self.open("later")
        self.assign("one", 0, "placement requires refresh", task="later")
        observation = self.observation("one", "code") | dict(source="verified anew", model="new-sol")
        self.control("refresh", subject="one", route="code", observation=observation)
        self.assign("one", 0, task="later", observation=observation)
        self.assertEqual(self.state("later")["worker"], "one")

    def test_holds_withdrawal_and_stale_owner(self):
        self.start()
        self.assign("one", 0)
        self.act("hold", "main", 1, hold="pause", source="author/1")
        self.submit("one", 1, CANDIDATE, "held")
        frozen = self.call("status")
        for _ in range(2):
            self.assertEqual(self.call("recover", dict(self.binding, actor="main")), frozen)
        self.act("resume", "main", 1, "hold mismatch", hold="old", source="author/2")
        self.act("resume", "main", 1, hold="pause", source="author/3")
        self.act("revoke", "main", 1, grant="task/one", source="withdraw")
        self.submit("one", 1, CANDIDATE, "invalidated")
        self.assertEqual(list(self.coord.glob("result-*")), [])
        self.assertEqual(self.state()["live"], 1)
        self.act("stopped", "main", 1, source="worker/exit")
        self.act("resolve", "main", 1, generation=1, source="owner/1")
        self.assign("two", 1, "UNIQUE", grant="task/one")
        self.assign("two", 1)
        self.submit("one", 1, CANDIDATE, "superseded")
        self.submit("two", 2, CANDIDATE)
        self.assertEqual(self.state()["candidate"], CANDIDATE)

    def test_coalesced_dependencies_and_unrelated_work(self):
        self.start()
        self.enroll("judge", "verify")
        self.enroll("peer", "lead")
        self.premise(0, "Original", "v1")
        self.premise(1, "not an author rule", "estimate", kind="estimate", refusal="misattributed authority")
        self.act("depend", "lead", 0, premise="loader.Q43", version=1, source="owner/1")
        for consumer in ["code", "guide", "policy", "audit", "other"]:
            self.open(consumer)
        for key, upstream in [("code", "task"), ("guide", "code"), ("policy", "task"), ("guide", "policy")]:
            self.act("depend", "lead", 0, task=key, upstream=upstream, source="asked", agreement="agreed")
        self.act("depend", "lead", 0, "cycle", upstream="guide", source="cycle", agreement="cycle")
        self.act("transfer", "main", 0, task="audit", owner="peer", receipt="peer/1", source="main/3")
        self.act("subscribe", "peer", 0, task="audit", upstream="task", source="follow")
        affected = ["code", "guide", "policy", "task"]
        self.assertEqual(self.premise(1, "Admit generic branches", "v2")["affected"], affected)
        self.premise(1, "Stale", "old", refusal="stale decision")
        self.assertEqual(self.premise(2, "Keep feature, fix and release too", "v3")["affected"], affected)
        self.assertEqual(self.state("guide")["generation"], 2)
        self.assertFalse(self.state("other")["blocked"])
        self.assign("one", 0, task="other")
        self.act("resolve", "main", 0, "dependency pending", task="guide", source="early", generation=2)

        def inbox():
            return self.call("recover", dict(self.binding, actor="peer"))

        projection = inbox()
        self.assertEqual([r["id"] for r in projection["outcomes"]], ["audit", "task"])
        self.assertNotIn("wording", json.dumps(projection))
        self.call("recover", dict(self.binding, actor="judge"), "coordinator")
        (notice,) = projection["pending"]
        self.assertEqual(notice, dict(task="audit", topic="task", serial=2))
        self.act("hold", "main", 0, task="audit", hold="stop", source="stop/1")
        self.act("wake", "peer", 0, "held", **notice)
        self.assertEqual(inbox()["pending"], [notice])
        self.act("resume", "main", 0, task="audit", hold="stop", source="resume/1")
        self.act("wake", "lead", 0, "coordinator", **notice)
        self.act("wake", "peer", 0, "stale", **(notice | {"serial": 1}))
        self.act("wake", "peer", 0, **notice)
        self.act("wake", "peer", 0, "stale", **notice)
        self.assertEqual(inbox()["pending"], [])

    def test_transfer_preserves_assessments_stage_and_scope(self):
        self.start()
        self.enroll("peer", "lead")
        self.enroll("inspector", "review")
        self.enroll("challenger", "verify")
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        self.assess("reviewer", "inspector", 1)
        self.assess("verifier", "challenger", 1)
        args = dict(owner="peer", receipt="peer/ack", source="main/1")
        proof = dict(stage="delivery", candidate=CANDIDATE, verifier="challenger", source="review/unchanged")
        for change in (dict(stage="design"), dict(candidate="other")):
            self.act("transfer", "main", 1, "revalidation", revalidation=proof | change, **args)
        self.act("transfer", "main", 1, revalidation=proof, **args)
        self.act("accept", "lead", 1, "decision owner", candidate=CANDIDATE, source="stale")
        self.act("accept", "peer", 1, candidate=CANDIDATE, source="peer/accept")
        self.assertEqual(self.state()["rounds"], 1)

    def test_exhaustion_and_independent_strategy(self):
        self.personal.write_text(BASE.replace("rounds = 3", "rounds = 2"))
        self.start()
        self.enroll("inspector", "review")
        self.enroll("judge", "verify")
        self.enroll("peer", "lead")
        self.enroll("third", "code")
        for i, worker in enumerate(["one", "two"], 1):
            self.assign(worker, i - 1)
            self.submit(worker, i, CANDIDATE)
            self.assess("reviewer", "inspector", i, scores=dict(overall=0, content=0, custody=9))
        self.act("transfer", "main", 2, owner="peer", receipt="peer/ack", source="main/1")
        self.act("transfer", "main", 2, owner="lead", receipt="lead/ack", source="main/2")
        self.assertEqual(self.state()["state"], "exhausted")
        self.act("rename", "main", 2, label="new-name", source="label/1")
        self.assertEqual(self.state()["label"], "new-name")
        self.act(
            "open",
            "main",
            0,
            "UNIQUE",
            task="NEW-NAME",
            owner="lead",
            authority="rename",
            criteria={"x": "y"},
        )
        self.assertEqual(self.state()["rounds"], 2)
        self.assign("third", 2, "assignment unavailable")
        grant = dict(outcome="task", stage="delivery", extra=1, source="author/specific")
        self.act("extend", "main", 2, "scope mismatch", **(grant | dict(outcome="other")))
        self.act("extend", "main", 2, "scope mismatch", **(grant | dict(stage="design")))
        self.act("extend", "main", 2, **grant)
        self.assign("third", 2, "strategy check")
        self.act("strategy", "lead", 2, "verifier", source="self")
        self.act("strategy", "judge", 2, "missing fields", source="reference only")
        self.act(
            "strategy",
            "judge",
            2,
            source="independent/challenge",
            cause="stale input",
            approach="refresh before use",
            control="change input after check",
            before="consumed stale input",
            after="stale input refused",
        )
        self.assign("third", 2)
        self.assertEqual(self.state()["rounds"], 2)
        self.submit("third", 3, CANDIDATE)
        self.assess("reviewer", "inspector", 3, scores=dict(overall=0, content=0, custody=9))
        self.assertEqual(self.state()["state"], "exhausted")
        self.act("extend", "main", 3, "UNIQUE", **grant)

    def test_author_meaning_at_each_consumer(self):
        self.start()
        self.enroll("judge", "verify")
        self.enroll("reader", "review")
        self.premise(
            0,
            "Use SSR with the specified warning when no target is supplied. Keep browser-only explicit.",
            "fixture/1",
        )
        self.premise(
            0,
            "Keep generic work, feature, fix and release branches.",
            "fixture/2",
            id="policy.Q43",
            scope="branches",
        )
        self.premise(
            0,
            "A working estimate",
            "fixture/3",
            id="memory.1",
            scope="resources",
            kind="estimate",
            owner="main",
        )
        expected = {
            "omitted": "SSR + warning",
            "explicit": "browser only",
            "branch": "generic work, feature, fix, release",
            "history": "unchanged",
        }
        self.act("open", "main", 0, task="examples", owner="lead", authority="fixture/1", criteria=expected)
        for key in ("loader.Q43", "policy.Q43"):
            self.act("depend", "lead", 0, task="examples", premise=key, version=1, source="consumer")
        for n, worker in enumerate(("one", "two"), 1):
            self.assign(worker, n - 1, task="examples")
            actual = (
                expected
                if n == 2
                else expected | dict(omitted="browser only", branch="only temporary milestone prefix")
            )
            payload = json.dumps(actual)
            candidate = hashlib.sha256(payload.encode()).hexdigest()
            self.act(
                "submit",
                worker,
                n,
                task="examples",
                source=f"examples/{n}",
                candidate=candidate,
                payload=payload,
                grant="examples/" + worker,
            )
            for role, actor in [("reviewer", "reader"), ("verifier", "judge")]:
                scores = {key: 9 if actual[key] == value else 0 for key, value in expected.items()}
                cases = {
                    key: dict(actual=value, reference=f"fixture/{actor}/{n}/{key}")
                    for key, value in actual.items()
                }
                decision = self.act(
                    "assess",
                    actor,
                    n,
                    task="examples",
                    role=role,
                    scores=dict(scores, overall=min(scores.values())),
                    cases=cases,
                    candidate=candidate,
                    objections=[],
                )
                self.assertEqual(decision["passed"], n == 2)
                if n == 1:
                    self.assertEqual(decision["state"], "rework")
                    break
        self.assertEqual(self.state("examples")["state"], "verified")
        self.assertEqual(self.state("examples")["rounds"], 2)
        self.assertEqual(
            {r["id"]: r["kind"] for r in self.call("status")["premises"]},
            {"loader.Q43": "author", "policy.Q43": "author", "memory.1": "estimate"},
        )

    def test_transitive_correction_after_terminal_before_dependent_use(self):
        self.start()
        self.enroll("judge", "verify")
        self.premise(0, "owner policy", "old")
        self.open("downstream")
        self.act("depend", "lead", 0, premise="loader.Q43", version=1, source="root")
        self.act(
            "depend", "lead", 0, task="downstream", upstream="task", source="requested", agreement="agreed"
        )
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        self.assertEqual(
            self.premise(1, "corrected policy", "replacement")["affected"], ["downstream", "task"]
        )
        self.act("assess", "judge", 1, "invalidated", role="verifier")
        self.assign("two", 0, "invalidated", task="downstream")
        self.act(
            "resolve", "main", 0, "dependency pending", task="downstream", generation=1, source="premature"
        )
        self.act(
            "resolve",
            "main",
            1,
            generation=1,
            source="root/2",
            review=dict(
                criteria={"content": "matches", "custody": "contained"},
                verifier="judge",
                attestation="review/root/2",
            ),
        )
        self.assign("two", 1)
        self.assertEqual(self.state("downstream")["blocked"], 1)
        self.assertEqual([p.read_bytes() for p in self.coord.glob("result-*")], [b"replacement"])
        self.assertEqual([r["version"] for r in self.call("status")["premises"]], [1, 2])

    def test_replacement_criteria_keep_their_reader_and_remaining_allowance(self):
        self.start()
        self.enroll("judge", "verify")
        self.premise(0, "original", "first")
        self.act("depend", "lead", 0, premise="loader.Q43", version=1, source="original")
        self.assign("one", 0)
        tickets = []
        for criterion in ("content", "custody"):
            self.act(
                "plan-check",
                "lead",
                1,
                criterion=criterion,
                verifier="judge",
                requires=[],
                repair=True,
                source="agreed",
            )
            ticket = self.act(
                "ready",
                "one",
                1,
                criterion=criterion,
                grant="task/one",
                candidate=CANDIDATE,
                payload="replacement",
                source="first",
            )
            self.act("start-check", "judge", 1, **ticket)
            tickets.append(ticket)
        self.act(
            "finish-check",
            "judge",
            1,
            **tickets[0],
            actual="matches",
            reference="first",
            challenge="other input",
        )
        self.premise(1, "corrected", "second")
        self.act("stopped", "lead", 1, source="cessation")
        review = dict(
            criteria={"output": "matches", "ownership": "contained"}, verifier="judge", attestation="checked"
        )
        self.act("resolve", "main", 1, "active examination", generation=1, source="update", review=review)
        self.act("abandon-check", "judge", 1, **tickets[1], reason="revised")
        self.act("resolve", "main", 1, "mapping", generation=1, source="update", review=review)
        review["mapping"] = {"content": "output", "custody": "ownership"}
        self.act("resolve", "main", 1, generation=1, source="update", review=review)
        self.assign("two", 1)
        for criterion, actual in review["criteria"].items():
            current = self.act(
                "ready",
                "two",
                2,
                criterion=criterion,
                grant="task/two",
                candidate=CANDIDATE,
                payload="replacement",
                source="second",
            )
            self.assertEqual(self.act("start-check", "judge", 2, **current)["used"], 2)
            self.act(
                "finish-check",
                "judge",
                2,
                **current,
                actual=actual,
                reference="second",
                challenge="alternate",
            )
        self.assertEqual(self.submit("two", 2, CANDIDATE)["state"], "submitted")

    def test_retained_prerequisite_never_renews_exhausted_verification(self):
        self.personal.write_text(
            BASE.replace("rounds = 3", "rounds = 3\nverification_rounds = 1\nverification_reserve = 1")
        )
        self.start()
        self.enroll("judge", "verify")
        self.enroll("reader", "review")
        self.premise(0, "original", "initial")
        self.open("consumer")
        self.act("depend", "lead", 0, premise="loader.Q43", version=1, source="initial")
        self.act("depend", "lead", 0, task="consumer", upstream="task", source="ask", agreement="ack")
        self.assign("one", 0)
        criteria = {"content": "matches", "custody": "contained"}

        def signal(worker, n, key):
            self.act(
                "plan-check",
                "lead",
                n,
                criterion=key,
                verifier="judge",
                requires=[],
                repair=True,
                source="observable contract",
            )
            return self.act(
                "ready",
                worker,
                n,
                criterion=key,
                grant="task/" + worker,
                candidate=CANDIDATE,
                payload="replacement",
                source="current work",
            )

        for key, actual in criteria.items():
            ticket = signal("one", 1, key)
            self.act("start-check", "judge", 1, **ticket)
            self.act(
                "finish-check",
                "judge",
                1,
                **ticket,
                actual=actual,
                challenge="different input",
                reference="exercise",
            )
        self.submit("one", 1, CANDIDATE)
        self.assess(
            "verifier",
            "judge",
            1,
            cases={k: dict(actual=v, reference="exercise") for k, v in criteria.items()},
        )
        self.assess("reviewer", "reader", 1)
        for action, person in (("accept", "lead"), ("integrate", "main"), ("retire", "main")):
            self.act(action, person, 1, candidate=CANDIDATE, source="confirmed")
        self.assertFalse(list(self.coord.glob("result-*")))
        self.assertFalse(self.call("status")["attempts"])
        self.premise(1, "updated", "correction")
        self.act(
            "resolve",
            "main",
            1,
            generation=1,
            source="same obligation",
            review=dict(criteria=criteria, verifier="judge", attestation="unchanged"),
        )
        self.assign("two", 1)
        ticket = signal("two", 2, "content")
        self.act("start-check", "judge", 2, "verification exhausted", **ticket)
        self.assertEqual(self.call("status")["verification_usage"], {"ordinary": 2, "exceptional": 0})
        self.act("grant-check", "main", 2, criterion="content", reason="prior obligation, approved reserve")
        self.assertEqual(self.act("start-check", "judge", 2, **ticket)["used"], 2)
        self.assertEqual(self.call("status")["verification_usage"], {"ordinary": 2, "exceptional": 1})

    def test_correction_after_retirement(self):
        self.start()
        self.enroll("judge", "verify")
        self.enroll("reader", "review")
        self.premise(0, "old", "first")
        self.open("consumer")
        self.act("depend", "lead", 0, premise="loader.Q43", version=1, source="first")
        self.act("depend", "lead", 0, task="consumer", upstream="task", source="ask", agreement="ack")
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        self.assess("reviewer", "reader", 1)
        self.assess("verifier", "judge", 1)
        self.act("accept", "lead", 1, candidate=CANDIDATE, source="accept")
        self.act("integrate", "main", 1, candidate=CANDIDATE, source="integrate")
        self.act("retire", "main", 1, candidate=CANDIDATE, source="retire")
        self.act("resolve", "main", 1, "retired", generation=0, source="no correction")
        affected = self.premise(1, "corrected", "second")
        self.assertEqual(affected["affected"], ["consumer", "task"])
        self.assertTrue(self.state("consumer")["blocked"])
        self.act("resolve", "lead", 1, "controller", generation=1, source="self")
        self.act(
            "resolve",
            "main",
            1,
            generation=1,
            source="author/updated",
            review=dict(
                criteria={"content": "matches", "custody": "contained"},
                verifier="judge",
                attestation="review/author/updated",
            ),
        )
        self.assertEqual(self.state()["rounds"], 1)
        self.assign("two", 1)
        self.assertTrue(self.state("consumer")["blocked"])
        self.assertEqual(self.state()["attempt"], 2)

        self.submit("two", 2, CANDIDATE)
        self.act("accept", "lead", 2, "verified required", candidate=CANDIDATE, source="old")
        self.assess("reviewer", "reader", 2)
        self.assess("verifier", "judge", 2)
        self.act("accept", "lead", 2, candidate=CANDIDATE, source="fresh")
        self.act("integrate", "main", 2, candidate=CANDIDATE, source="new join")
        self.assertEqual(self.state()["rounds"], 2)
        attempts = [a for a in self.call("status")["attempts"] if a["task"] == "task"]
        self.assertEqual([(a["number"], a["worker"]) for a in attempts], [(2, "two")])
        self.assertEqual([p.read_bytes() for p in self.coord.glob("result-*")], [b"replacement"])
        self.act(
            "resolve",
            "main",
            0,
            task="consumer",
            generation=1,
            source="fresh producer",
            review=dict(
                criteria={"content": "matches", "custody": "contained"},
                verifier="judge",
                attestation="review/fresh producer",
            ),
        )
        self.assertEqual(self.state("consumer")["blocked"], 0)

    def evaluated(self, task, number, worker, role, person, actual, expected):
        ok = actual == expected
        scores = {key: 9 if actual[key] == value else 5 for key, value in expected.items()}
        cases = {
            key: dict(actual=value, reference=f"checks/{task}/{number}/{key}")
            for key, value in actual.items()
        }
        return self.act(
            "assess",
            person,
            number,
            task=task,
            role=role,
            scores=dict(scores, overall=9 if ok else 5),
            cases=cases,
            candidate=CANDIDATE,
            objections=[],
        )

    def completed(self, task, worker, expected=None, number=1):
        if expected is None:
            expected = {"content": "matches", "custody": "contained"}
        self.assign(worker, number - 1, task=task, resource=task)
        self.act(
            "submit",
            worker,
            number,
            task=task,
            grant=f"{task}/{worker}",
            candidate=CANDIDATE,
            payload="replacement",
            source=f"payload/{task}/{number}",
        )
        for role, subject in [("reviewer", "reader"), ("verifier", "judge")]:
            self.assertTrue(self.evaluated(task, number, worker, role, subject, expected, expected)["passed"])
        self.act("accept", "lead", number, task=task, candidate=CANDIDATE, source="accept")
        self.act("integrate", "main", number, task=task, candidate=CANDIDATE, source="joined")

    def test_revise_expectations_without_reset(self):
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        old = {"omitted": "browser only", "explicit": "browser only"}
        corrected = old | {"omitted": "SSR + warning"}
        self.premise(0, "Browser only", "original")
        self.act("open", "main", 0, task="loader", owner="lead", authority="original", criteria=old)
        self.act("depend", "lead", 0, task="loader", premise="loader.Q43", version=1, source="consumer/1")
        self.assign("one", 0, task="loader")
        self.act(
            "submit",
            "one",
            1,
            task="loader",
            grant="loader/one",
            candidate=CANDIDATE,
            payload="replacement",
            source="delivery/1",
        )
        self.assertFalse(self.evaluated("loader", 1, "one", "reviewer", "reader", corrected, old)["passed"])
        self.premise(1, "SSR + warning unless explicit", "new")
        review = dict(criteria=corrected, verifier="judge", attestation="expectations/v2")
        self.act("resolve", "main", 1, "review required", task="loader", generation=1, source="decision/2")
        self.act(
            "resolve",
            "main",
            1,
            "enrolled verifier",
            task="loader",
            generation=1,
            source="decision/2",
            review=review | dict(verifier="one"),
        )
        self.assertEqual(
            len([r for r in self.call("status")["criteria_history"] if r["task"] == "loader"]), 1
        )
        self.act("resolve", "main", 1, task="loader", generation=1, source="decision/2", review=review)
        self.assign("two", 1, task="loader")
        self.act(
            "submit",
            "two",
            2,
            task="loader",
            grant="loader/two",
            candidate=CANDIDATE,
            payload="replacement",
            source="delivery/2",
        )
        self.assertFalse(self.evaluated("loader", 2, "two", "reviewer", "reader", old, corrected)["passed"])
        self.act(
            "strategy",
            "judge",
            2,
            task="loader",
            source="challenge/changed-default",
            cause="stale input",
            approach="refresh before use",
            control="change input after check",
            before="consumed stale input",
            after="stale input refused",
        )
        self.enroll("third", "code")
        self.completed("loader", "third", corrected, 3)
        self.assertEqual(self.state("loader")["rounds"], 3)
        history = self.call("status")["criteria_history"]
        self.assertEqual(
            [(r["generation"], json.loads(r["criteria"])) for r in history if r["task"] == "loader"],
            [(0, old), (1, corrected)],
        )

    def test_transitive_hold_at_effect(self):
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        self.open("middle")
        self.open("consumer")
        self.open("other")
        for downstream, upstream in [("middle", "task"), ("consumer", "middle")]:
            self.act("depend", "lead", 0, task=downstream, upstream=upstream, source="asked", agreement="ack")
        self.completed("task", "one")
        self.completed("middle", "one")
        self.assign("one", 0, task="consumer", resource="consumer")
        self.assign("two", 0, task="other", resource="other")
        self.act("hold", "main", 1, hold="upstream", source="pause")

        def blocked_by_inputs():
            state = self.call("recover", dict(self.binding, actor="lead"))
            return {row["id"] for row in state["outcomes"] if row["dependency_pending"]}

        self.assertEqual(blocked_by_inputs(), {"middle", "consumer"})
        self.act(
            "sample", "main", 1, "dependency pending", task="consumer", available=1, used=1, source="held"
        )
        self.assertEqual(self.call("status")["samples"], [])
        self.act("sample", "main", 1, task="other", available=1, used=1, source="independent")
        self.assertEqual([r["task"] for r in self.call("status")["samples"]], ["other"])
        args = dict(grant="consumer/one", candidate=CANDIDATE, payload="replacement", source="delivery")
        before = list(self.coord.glob("result-*"))
        self.act("submit", "one", 1, "dependency pending", task="consumer", **args)
        self.assertEqual(before, list(self.coord.glob("result-*")))
        self.assertEqual(self.state("consumer")["live"], 1)
        self.act("submit", "two", 1, task="other", **(args | dict(grant="other/two")))
        self.act("resume", "main", 1, hold="upstream", source="authorized")
        self.assertFalse(blocked_by_inputs())
        self.act("sample", "main", 1, task="consumer", available=1, used=1, source="resumed")
        self.assertEqual([r["source"] for r in self.call("status")["samples"]], ["resumed", "independent"])
        self.act("submit", "one", 1, task="consumer", **args)

    def test_stopped_during_partial_failure(self):
        for reason in ("hold", "withdraw"):
            with self.subTest(reason=reason):
                if reason == "hold":
                    self.start()
                    self.pool()
                    number, worker = 1, "one"
                else:
                    self.act("resume", "main", 1, hold="stop", source="approved")
                    number, worker = 2, "two"
                self.assign(worker, number - 1, reserve={"checks": 2})
                if number == 1:
                    self.act("hold", "main", number, hold="stop", source="author")
                    self.act("interrupt", "main", number, source="stop/request")
                else:
                    self.act("revoke", "main", number, grant="task/two", source="withdraw")
                self.act(
                    "stopped",
                    "lead",
                    number,
                    source="observed/exit",
                    observed=["first"],
                    primary="compiler/error",
                    reporter="diagnostic/error",
                    charges={"checks": 1},
                )
                state = self.call("recover", dict(self.binding, actor="main"))
                row = state["terminal"][-1]
                self.assertEqual(
                    (row["number"], row["primary_failure"], row["reporter_failure"], row["total"]),
                    (number, "compiler/error", "diagnostic/error", None),
                )
                self.assertEqual(json.loads(row["observed"]), ["first"])
                self.assertEqual(list(self.coord.glob("result-*")), [])

    def test_future_round_limit_keeps_exhausted_caps(self):
        self.personal.write_text(BASE.replace("rounds = 3", "rounds = 1"))
        self.start()
        self.enroll("reader", "review")
        self.open("other")
        for task in ("task", "other"):
            self.assign("one", 0, task=task)
            self.act(
                "submit",
                "one",
                1,
                task=task,
                grant=f"{task}/one",
                candidate=CANDIDATE,
                payload="replacement",
                source=task + "/1",
            )
            self.evaluated(
                task,
                1,
                "one",
                "reviewer",
                "reader",
                {"content": "wrong", "custody": "contained"},
                {"content": "matches", "custody": "contained"},
            )
            self.assertEqual(self.state(task)["state"], "exhausted")
        self.personal.write_text(BASE)
        impact = self.control("impact", settings=self.settings)
        applied = self.control(
            "configure", settings=self.settings, expected=impact["expected"], approval="future/default"
        )
        self.binding["revision"] = applied["revision"]
        for task in ("task", "other"):
            if self.state(task)["blocked"]:
                self.act("resolve", "main", 1, task=task, generation=1, source="resolved")
            self.assertEqual(self.state(task)["state"], "exhausted")
            self.assign("two", 1, "assignment unavailable", task=task)
        self.act("extend", "main", 1, outcome="task", stage="delivery", extra=1, source="author/task-1")
        self.assign("two", 1)
        self.assertEqual(self.state("other")["state"], "exhausted")
        self.open("fresh")
        self.assertEqual(self.state("fresh")["round_limit"], 3)

    def notice(self):
        self.start()
        self.enroll("judge", "verify")
        self.open("news")
        self.premise(0, "old", "v1")
        self.act("depend", "lead", 0, task="news", premise="loader.Q43", version=1, source="consumer")
        self.act("subscribe", "lead", 0, upstream="news", source="requested")
        self.premise(1, "new", "v2")
        return dict(topic="news", serial=1)

    def test_replay_lost_wake_and_confirm_once(self):
        notice = self.notice()
        request = dict(self.binding, actor="lead", task="task", attempt=0, operation="wake.1", args=notice)
        subprocess.run(
            [sys.executable, "-B", str(fixture.CLI), "wake", "--coord", str(self.coord)],
            cwd=self.coord,
            input=json.dumps(request).encode(),
            stdout=subprocess.DEVNULL,
            check=True,
        )
        self.act("hold", "main", 0, hold="freeze", source="pause")
        expected = {"task": "task", **notice}
        recovered = self.call("recover", dict(self.binding, actor="lead"))
        self.assertEqual(recovered["awaiting_ack"], [expected])
        replay = self.call("wake", request)
        self.assertEqual(replay, {"replayed": "wake.1", "receipt": {"actionable": "task", **notice}})
        self.assign("one", 0, "held")
        self.act("resume", "main", 0, hold="freeze", source="resume")
        self.act("wake", "lead", 0, "stale", **notice)
        self.premise(2, "third", "v3")
        both = self.call("recover", dict(self.binding, actor="lead"))
        self.assertEqual(both["awaiting_ack"], [expected])
        self.assertEqual(both["pending"], [expected | dict(serial=2)])
        self.act("ack", "lead", 0, **notice, source="consumer/ack")
        self.act("ack", "lead", 0, "stale", **notice, source="duplicate")
        after = self.call("recover", dict(self.binding, actor="lead"))
        self.assertFalse(after["awaiting_ack"])
        self.assertEqual(after["pending"], [expected | dict(serial=2)])

    def test_pending_accounting_blocks_wake(self):
        notice = self.notice()
        self.pool()
        self.assign("one", 0, reserve={"checks": 1})
        self.act("interrupt", "main", 1, source="stop")
        self.act("stopped", "main", 1, source="confirmed")
        self.act("wake", "lead", 1, "not actionable", **notice)
        self.assertEqual(
            self.call("recover", dict(self.binding, actor="lead"))["pending"], [dict(task="task", **notice)]
        )
        self.act("settle", "main", 1, source="meter", charges={"checks": 1})
        self.act("wake", "lead", 1, **notice)

    def test_zero_estimate_still_observes_hard_floor(self):
        self.start(floor=True)
        self.assign("one", 0, "insufficient observed memory", memory=0, available=99)
        self.assign("one", 0, "insufficient observed memory", memory=0)
        self.assign("one", 0, memory=0, available=100)

    def test_retirement_preserves_unconfirmed_delivery(self):
        notice = self.notice()
        self.enroll("reader", "review")
        self.call(
            "wake", dict(self.binding, actor="lead", task="task", attempt=0, operation="wake.1", args=notice)
        )
        self.completed("task", "one")
        self.act("retire", "main", 1, "outstanding notice", candidate=CANDIDATE, source="too soon")

        def own():
            return self.call("recover", dict(self.binding, actor="lead"))

        self.assertEqual(own()["awaiting_ack"], [dict(task="task", **notice)])
        self.assertEqual(self.state()["state"], "integrated")
        self.act("ack", "lead", 1, **notice, source="lead/ack")
        self.act("retire", "main", 1, candidate=CANDIDATE, source="closed")
        self.assertEqual(own()["awaiting_ack"], [])
        self.premise(2, "later", "v3")
        self.assertEqual(own()["pending"], [])
        self.assertNotIn("task", [o["id"] for o in self.call("status")["outcomes"]])

    def test_retirement_checks_pending_topic_and_serial(self):
        notice = self.notice()
        self.enroll("reader", "review")
        self.completed("task", "one")
        self.act("retire", "main", 1, "outstanding notice", candidate=CANDIDATE, source="too soon")
        self.premise(2, "further corrected", "v3")
        self.act("reconcile", "lead", 1, "stale", **notice, source="review/1")
        self.act("reconcile", "main", 1, "coordinator", topic="news", serial=2, source="owner only")
        self.act("reconcile", "lead", 1, topic="news", serial=2, source="review/2")
        self.act("reconcile", "lead", 1, "stale", topic="news", serial=2, source="duplicate")
        receipt = self.call("status")["reconciled"]
        self.assertEqual([(r["task"], r["serial"], r["source"]) for r in receipt], [("task", 2, "review/2")])
        self.assertEqual(self.call("status")["pending"], [])
        self.act("retire", "main", 1, candidate=CANDIDATE, source="closed")

    def lost(self, action, request):
        subprocess.run(
            [sys.executable, "-B", str(fixture.CLI), action, "--coord", str(self.coord)],
            cwd=self.coord,
            input=json.dumps(request).encode(),
            stdout=subprocess.DEVNULL,
            check=True,
        )
        return self.call(action, request)["receipt"]

    def test_lost_sample_stop_is_historical(self):
        self.start(floor=True)
        self.pool()
        self.assign("one", 0, memory=5, available=105, reserve={"checks": 2})
        request = dict(
            self.binding,
            actor="main",
            task="task",
            attempt=1,
            operation="meter.1",
            args=dict(source="meter/low", available=99, used=5),
        )
        self.assertEqual(self.lost("sample", request), {"stop_required": True})
        self.assertEqual(self.state()["state"], "stopping")
        self.act("stopped", "lead", 1, source="ceased", charges={"checks": 1})
        self.assign("two", 1, memory=4, available=104, reserve={"checks": 2})
        self.assertEqual(self.call("sample", request)["receipt"], {"stop_required": True})
        state = self.call("status")
        self.assertEqual(len(state["samples"]), 1)
        self.assertEqual([r["consumed"] for r in state["charges"]], [1, None])
        self.assertEqual(self.state()["state"], "active")

    def test_inherited_pause_keeps_cessation_and_settlement(self):
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        self.open("middle")
        self.open("consumer")
        for key, upstream in [("middle", "task"), ("consumer", "middle")]:
            self.act("depend", "lead", 0, task=key, upstream=upstream, source="asked", agreement="ack")
        self.completed("task", "one")
        self.completed("middle", "one")
        self.pool("consumer")
        self.assign("one", 0, task="consumer", reserve={"checks": 2})
        self.act("hold", "main", 1, hold="outer", source="pause/1")
        self.act("hold", "main", 1, task="middle", hold="inner", source="pause/2")
        self.act("interrupt", "main", 1, task="consumer", source="stop")
        self.act("stopped", "lead", 1, task="consumer", source="ceased")
        self.act("settle", "main", 1, task="consumer", source="meter", charges={"checks": 1})
        self.act("resume", "main", 1, hold="outer", source="release/1")
        self.assign("two", 1, "dependency pending", task="consumer", reserve={"checks": 1})
        self.assertTrue(self.state("consumer")["dependency_pending"])
        self.act("resume", "main", 1, task="middle", hold="inner", source="release/2")
        self.assign("two", 1, task="consumer", reserve={"checks": 1})
        self.assertEqual(self.state("consumer")["attempt"], 2)

    def test_undelivered_and_delivered_obligations_follow_owner(self):
        notice = self.notice()
        self.enroll("reader", "review")
        self.enroll("peer", "lead")
        wake = dict(self.binding, actor="lead", task="task", attempt=0, operation="wake.1", args=notice)
        self.lost("wake", wake)
        self.premise(2, "revision", "v3")
        self.act("transfer", "main", 0, owner="peer", receipt="peer/1", source="main/1")
        self.act("ack", "lead", 0, "coordinator required", source="old", **notice)
        self.assertEqual(self.call("recover", dict(self.binding, actor="lead"))["awaiting_ack"], [])
        current = self.call("recover", dict(self.binding, actor="peer"))
        self.assertEqual(current["awaiting_ack"], [dict(task="task", **notice)])
        self.assertEqual(current["pending"], [dict(task="task", topic="news", serial=2)])
        self.act(
            "assign",
            "peer",
            0,
            worker="one",
            observation=self.observation("one", "code"),
            grant="task/one",
            resource="task",
            mode="native",
            memory=0,
        )
        self.premise(3, "during work", "v4")
        self.act("wake", "peer", 1, "not actionable", topic="news", serial=3)
        self.submit("one", 1, CANDIDATE)
        self.assess("reviewer", "reader", 1)
        self.assess("verifier", "judge", 1)
        self.act("accept", "peer", 1, candidate=CANDIDATE, source="owner")
        self.act("integrate", "main", 1, candidate=CANDIDATE, source="used")
        ack = dict(
            self.binding,
            actor="peer",
            task="task",
            attempt=1,
            operation="ack.1",
            args=dict(notice, source="peer/confirmation"),
        )
        self.assertEqual(self.lost("ack", ack), {"acknowledged": "task", "topic": "news", "serial": 1})
        self.act("retire", "main", 1, "outstanding notice", candidate=CANDIDATE, source="early")
        self.act("hold", "main", 1, hold="review", source="pause")
        self.act("reconcile", "peer", 1, "held", topic="news", serial=3, source="premature")
        self.act("resume", "main", 1, hold="review", source="release")
        self.act("reconcile", "peer", 1, topic="news", serial=3, source="examined")
        self.act("retire", "main", 1, candidate=CANDIDATE, source="closed")
        self.call("ack", ack, "retired")
        self.call("wake", wake, "retired")
        state = self.call("status")
        self.assertEqual(
            (len(state["deliveries"]), len(state["attempts"]), len(state["reconciled"])), (0, 0, 0)
        )
        self.assertFalse(state["awaiting_ack"] or state["pending"])
