"""Independent behavior checks through the workflow CLI."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
import sys

from test_workflow import BASE, Caller, CANDIDATE


class Continuous(Caller):
    def begin(self, limits="", dependent=False):
        if limits:
            self.personal.write_text(BASE.replace("rounds = 3", "rounds = 3\n" + limits))
        self.start()
        self.enroll("judge", "verify")
        self.enroll("reader", "review")
        self.assign("one", 0)
        for criterion in ("content", "custody"):
            self.act(
                "plan-check",
                "lead",
                1,
                criterion=criterion,
                verifier="judge",
                requires=["content"] if dependent and criterion == "custody" else [],
                repair=True,
                source="accepted task",
            )

    def signal(self, value, criterion="content", refusal=None):
        return self.act(
            "ready",
            "one",
            1,
            refusal,
            criterion=criterion,
            grant="task/one",
            payload=value,
            candidate=hashlib.sha256(value.encode()).hexdigest(),
            source="local work",
        )

    def start_check(self, ticket, refusal=None):
        return self.act("start-check", "judge", 1, refusal, **ticket)

    def finish(self, ticket, actual="matches", **changes):
        return self.act(
            "finish-check",
            "judge",
            1,
            **ticket,
            actual=actual,
            reference="exercise menu",
            challenge="keyboard while closed",
            **changes,
        )

    def test_rejected_planned_revision_preserves_proofs_and_charges(self):
        self.begin("verification_rounds = 2", dependent=True)
        cases = {}
        for name, expected in (("content", "matches"), ("custody", "contained")):
            ticket = self.signal("replacement", name)
            self.start_check(ticket)
            self.finish(ticket, expected)
            cases[name] = dict(actual=expected, reference="exercise menu")
        original = self.coord / self.submit("one", 1, CANDIDATE)["artifact"]
        self.assess("verifier", "judge", 1, cases=cases)
        self.assess("reviewer", "reader", 1)
        self.act("improve", "lead", 1, candidate=CANDIDATE, source="planned", finding="try faster dismissal")
        self.assign("two", 1)
        payload = "attempted improvement"
        candidate = hashlib.sha256(payload.encode()).hexdigest()
        rival = self.act(
            "ready",
            "two",
            2,
            criterion="content",
            grant="task/two",
            source="changed",
            candidate=candidate,
            payload=payload,
        )
        self.act("start-check", "judge", 2, **rival)
        self.act("interrupt", "lead", 2, source="roll back")
        self.act("stopped", "lead", 2, source="acknowledged")
        choice = dict(candidate=CANDIDATE, source="only rival behavior changed")
        self.act("keep-pass", "lead", 2, "active examination", **choice)
        self.act("abandon-check", "judge", 2, **rival, reason="withdrawn revision")
        self.assertTrue(original.exists())
        self.act("hold", "main", 2, hold="pause", source="author")
        self.act("keep-pass", "lead", 2, "held", **choice)
        self.act("resume", "main", 2, hold="pause", source="author")
        self.act("keep-pass", "lead", 2, **choice)
        status = self.call("status")
        self.assertEqual(status["verification_usage"]["ordinary"], 3)
        self.assertEqual(
            {r["criterion"]: r["used"] for r in status["verification"]}, {"content": 2, "custody": 1}
        )
        self.assertFalse(any(r["failure"] for r in status["verification"]))
        self.assertEqual(self.act("integrate", "main", 1, **choice)["payload"], "replacement")
        self.act("retire", "main", 1, **choice)
        self.assertFalse(original.exists())

    def test_latest_snapshot_and_ongoing_worker(self):
        self.begin()
        first = self.signal("opening")
        self.assertEqual(self.start_check(first)["payload"], "opening")
        skipped = self.signal("closing")
        current = self.signal("replacement")
        self.assertTrue(self.call("status")["attempts"][0]["live"])
        self.assertFalse(self.finish(first)["current"])
        self.start_check(skipped, "superseded")
        checked = self.start_check(current)
        self.assertEqual((checked["payload"], checked["used"]), ("replacement", 2))
        self.start_check(current, "already")
        self.finish(current)
        self.submit("one", 1, CANDIDATE, "verification incomplete")
        last = self.signal("replacement", "custody")
        self.assertEqual(self.start_check(last)["used"], 1)
        self.finish(last, "contained")
        self.assertEqual(self.submit("one", 1, CANDIDATE)["state"], "submitted")
        self.assertEqual(self.call("status")["outcomes"][0]["rounds"], 0)

    def test_prerequisite_change_rejects_running_and_completed_dependents(self):
        self.begin(dependent=True)
        first = self.signal("opening")
        self.start_check(first)
        self.finish(first)
        self.signal("different delivery", "custody", "dependency pending")
        stale = self.signal("opening", "custody")
        self.start_check(stale)
        second = self.signal("closing")
        self.assertFalse(self.finish(stale, "contained")["current"])
        self.signal("closing", "custody", "dependency pending")
        self.start_check(second)
        self.finish(second)
        dependent = self.signal("closing", "custody")
        self.start_check(dependent)
        self.finish(dependent, "contained")
        self.submit("one", 1, CANDIDATE, "verification incomplete")
        final = self.signal("replacement")
        self.start_check(final)
        self.finish(final)
        self.submit("one", 1, CANDIDATE, "verification incomplete")
        last = self.signal("replacement", "custody")
        self.start_check(last)
        self.finish(last, "contained")
        self.submit("one", 1, CANDIDATE)
        self.assess("verifier", "judge", 1, "examined observations")
        self.assess(
            "verifier",
            "judge",
            1,
            cases={
                "content": dict(actual="matches", reference="exercise menu"),
                "custody": dict(actual="contained", reference="exercise menu"),
            },
        )
        self.assess("reviewer", "reader", 1)
        self.act("accept", "lead", 1, candidate=CANDIDATE, source="accepted")
        self.assertEqual(self.call("status")["verification_usage"]["ordinary"], 6)

    def test_interruption_waits_for_release_before_worker_returns(self):
        self.begin()
        ticket = self.signal("locked")
        self.start_check(ticket)
        self.act("interrupt", "lead", 1, source="request")
        self.act("stopped", "lead", 1, source="cessation")
        self.assign("one", 1, "active examination", grant="next")
        self.assertTrue(list(self.coord.glob("result-*")))
        self.act("abandon-check", "judge", 1, reason="stopped", **ticket)
        self.assign("one", 1, grant="next")
        self.assertFalse(list(self.coord.glob("result-*")))
        self.assertEqual(self.call("status")["verification_usage"]["ordinary"], 1)

    def test_no_counter_reset_and_approved_reserve(self):
        self.begin("verification_rounds = 1\nverification_reserve = 1\nverification_ceiling = 3")
        capture = Path(self.act("scratch", "lead", 1, lifetime="failure")["path"])
        (capture / "details").write_text("raw private failure")
        ticket = self.signal("broken")
        self.start_check(ticket)
        self.finish(ticket, "wrong", failure="closed state changes", reproducer="press enter")
        self.assertFalse(capture.exists())
        code = self.coord / ("result-" + ticket["candidate"] + ".txt")
        self.assertEqual(code.read_text(), "broken")
        revised = self.signal("fixed")
        self.assertFalse(code.exists())
        self.start_check(revised, "exhausted")
        self.act("grant-check", "lead", 1, "controller", criterion="content", reason="verified progress")
        self.act("grant-check", "main", 1, criterion="content", reason="guard now rejects enter")
        self.assertEqual(self.call("status")["verification_usage"]["exceptional"], 0)
        self.assertEqual(self.start_check(revised)["used"], 2)
        self.assertEqual(self.call("status")["verification_usage"]["exceptional"], 1)
        self.finish(revised)
        other = self.signal("unsafe", "custody")
        self.start_check(other)
        self.finish(other, "wrong", failure="observer leaked", reproducer="attach listener")
        self.act("grant-check", "main", 1, "reserve", criterion="custody", reason="removal fixed")

    def test_recommendation_is_advisory_and_holds_remain_independent(self):
        self.begin()
        self.act(
            "investigate",
            "reader",
            1,
            criterion="content",
            finding="incompatible lifecycle",
            evidence="two different results",
            systemic=True,
        )
        first = self.signal("before")
        self.start_check(first)
        self.finish(first, "wrong", failure="closed state changes", reproducer="press enter")
        self.act("suspend", "reader", 1, "coordinator", source="suspension")
        self.act("suspend", "lead", 1, source="suspension")
        self.signal("during", refusal="suspended")
        self.act("release-group", "lead", 1, source="narrowed")
        self.submit("one", 1, CANDIDATE, "verification incomplete")
        self.assertTrue(self.signal("after"))

    def test_old_examination_cannot_release_the_new_reader(self):
        self.start()
        self.enroll("judge", "verify")
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        first = self.act("begin-assessment", "judge", 1, candidate=CANDIDATE)
        args = dict(candidate=CANDIDATE, reason="stopped", examination=first["examination"])
        self.act("abandon-assessment", "judge", 1, **args)
        second = self.act("begin-assessment", "judge", 1, candidate=CANDIDATE)
        stale = {k: v for k, v in args.items() if k != "reason"}
        self.assess("verifier", "judge", 1, "wrong examination", **stale)
        self.act("abandon-assessment", "judge", 1, "wrong examination", **args)
        self.assertNotEqual(first["examination"], second["examination"])
        self.assess("verifier", "judge", 1, examination=second["examination"])
        self.assertEqual(self.call("status")["verification_usage"]["ordinary"], 2)

    def test_interrupted_single_delivery_spends_exactly_one_start(self):
        self.start()
        self.enroll("judge", "verify")
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        self.assess("verifier", "judge", 1, "start the examination")
        first = self.act("begin-assessment", "judge", 1, candidate=CANDIDATE)
        self.act("begin-assessment", "judge", 1, "already active", candidate=CANDIDATE)
        self.act("hold", "main", 1, hold="stop", source="interrupted")
        self.act(
            "abandon-assessment",
            "judge",
            1,
            candidate=CANDIDATE,
            reason="stopped",
            examination=first["examination"],
        )
        self.assertEqual(self.call("status")["verification_usage"]["ordinary"], 1)
        self.act("resume", "main", 1, hold="stop", source="clear")
        self.assess("verifier", "judge", 1)
        self.assertEqual(self.call("status")["verification_usage"]["ordinary"], 2)

    def test_single_delivery_can_use_approved_reserve(self):
        self.personal.write_text(
            BASE.replace("rounds = 3", "rounds = 3\nverification_rounds = 1\nverification_reserve = 1")
        )
        self.start()
        self.enroll("judge", "verify")
        self.assign("one", 0)
        self.submit("one", 1, CANDIDATE)
        self.assess("verifier", "judge", 1, objections=["incorrect result"])
        self.assign("two", 1)
        self.act("grant-check", "main", 2, criterion="content", reason="changed control")
        self.assertEqual(self.call("status")["verification_usage"]["exceptional"], 0)
        self.submit("two", 2, CANDIDATE)
        self.assess("verifier", "judge", 2)
        self.assertEqual(self.call("status")["verification_usage"], {"ordinary": 1, "exceptional": 1})

    def test_one_remaining_reserve_cannot_be_promised_twice(self):
        self.begin("verification_rounds = 1\nverification_reserve = 1")
        for criterion in ("content", "custody"):
            ticket = self.signal("broken", criterion)
            self.start_check(ticket)
            self.finish(
                ticket,
                "wrong",
                failure="incorrect behavior",
                reproducer="open",
            )
            self.signal("replacement", criterion)

        def claim(criterion):
            try:
                return self.act("grant-check", "main", 1, criterion=criterion, reason="new control passed")[
                    "granted"
                ]
            except AssertionError as error:
                self.assertIn("reserve exhausted", str(error))
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(pool.map(claim, ("content", "custody")))
        self.assertEqual(claims.count(None), 1)
        self.assertEqual(self.call("status")["verification_usage"]["exceptional"], 0)

    def test_changed_base_can_charge_only_one_existing_obligation(self):
        self.begin()
        self.open("target")
        self.assign("two", 0, task="target", resource="target")
        self.act(
            "plan-check",
            "lead",
            1,
            task="target",
            criterion="content",
            verifier="judge",
            requires=[],
            repair=False,
            source="target input contract",
        )
        ticket = self.signal("combined")

        def route(reason, refusal=None):
            request = dict(ticket, task="target", obligation="content", reason=reason, source="changed input")
            self.call(
                "charge-check",
                dict(self.binding, actor="main", task="task", attempt=1, args=request),
                refusal,
            )

        route("movement", "ordinary recheck")
        route("rebase")
        self.assertEqual(self.start_check(ticket)["charged"], ["target", "content"])
        self.finish(ticket)
        rows = self.call("status")["verification"]
        self.assertEqual(
            {r["task"]: r["used"] for r in rows if r["criterion"] == "content"}, {"task": 0, "target": 1}
        )

    def test_class_of_failures_requires_a_discriminating_check(self):
        self.begin()
        for index in (1, 2):
            ticket = self.signal("wrong" + str(index))
            self.start_check(ticket)
            self.finish(ticket, "wrong", failure="unprotected input", reproducer="press key")
        fixed = self.signal("replacement")
        self.start_check(fixed, "strategy")
        self.act("strategy-proof", "judge", 1, "missing fields", criterion="content", source="file alone")
        self.act(
            "strategy-proof",
            "judge",
            1,
            criterion="content",
            cause="unprotected input",
            approach="one mutation guard",
            control="closed via every input",
            before="changes",
            after="matches",
        )
        self.start_check(fixed)
        self.finish(fixed)
        status = self.call("status")
        self.assertEqual(len(status["failure_summaries"]), 1)
        self.assertNotIn("press key", str(status["verification"]))

    def test_close_blocks_every_input_after_use_and_retirement(self):
        self.begin()
        early = """class Menu:
    def __init__(self):
        self.value=0
        self.actions=[]
        self.opened=False
    def render(self):
        return self.value,self.opened
    def open(self):
        self.opened=True
    def close(self):
        self.opened=False
"""
        final = (
            early
            + """    def change(self,route):
        if self.opened and route in ('mouse','keyboard','api'):
            self.value+=1
            self.actions.append(route)
"""
        )
        exercise = """
menu=Menu()
assert menu.render()==(0,False)
menu.open()
for route in ('mouse','keyboard','api'):
    menu.change(route)
assert menu.render()==(3,True)
assert menu.actions==['mouse','keyboard','api']
queued=lambda: menu.change('keyboard')
menu.close()
queued()
for route in ('mouse','keyboard','api'):
    menu.change(route)
    assert menu.render()==(3,False)
    assert len(menu.actions)==3
"""

        def render(code):
            return subprocess.run(
                [sys.executable, "-I", "-B", "-"],
                input=code + exercise,
                text=True,
                capture_output=True,
                cwd=self.coord,
            ).returncode

        history = Path(self.act("scratch", "lead", 1, lifetime="failure")["path"])
        (history / "profile").write_bytes(b"private failure")
        review = Path(self.act("scratch", "lead", 1, lifetime="review")["path"])
        (review / "report.html").write_bytes(b"private review")
        ticket = self.signal(early)
        running = self.start_check(ticket)
        current = self.signal(final)
        self.assertEqual(running["payload"], early)
        self.assertFalse(self.finish(ticket)["current"])
        self.assertNotEqual(render(final.replace("self.opened and ", "")), 0)
        self.assertNotEqual(render(final.replace("self.opened and ", "False and ")), 0)
        self.assertNotEqual(render(final.replace("            self.actions", "        self.actions")), 0)
        self.assertEqual(render(self.start_check(current)["payload"]), 0)
        self.finish(current)
        custody = self.signal(final, "custody")
        self.assertEqual(render(self.start_check(custody)["payload"]), 0)
        self.finish(custody, "contained")
        candidate = current["candidate"]
        result = self.act(
            "submit",
            "one",
            1,
            grant="task/one",
            candidate=candidate,
            payload=final,
            source="guarded all input",
        )
        self.assertFalse(history.exists())
        self.assertTrue(review.is_dir())
        self.assess(
            "verifier",
            "judge",
            1,
            candidate=candidate,
            cases={
                "content": dict(actual="matches", reference="exercise menu"),
                "custody": dict(actual="contained", reference="exercise menu"),
            },
        )
        self.assertTrue(all(r["proof"] for r in self.call("status")["verification"]))
        self.assess("reviewer", "reader", 1, candidate=candidate)
        self.act("accept", "lead", 1, candidate=candidate, source="clear")
        self.assertFalse(review.exists())
        self.assertTrue((self.coord / result["artifact"]).exists())
        live = self.coord / "integrated.py"
        live.write_text(self.act("integrate", "main", 1, candidate=candidate, source="integrated")["payload"])
        self.assertEqual(render(live.read_text()), 0)
        self.act("retire", "main", 1, candidate=candidate, source="confirmed")
        self.assertEqual(render(live.read_text()), 0)
        self.assertFalse(list(self.coord.glob("result-*")))
        self.assertFalse(self.call("status")["verification"])
