"""Authorization and evidence boundaries through the public workflow."""

import hashlib
import json

from test_workflow import BASE, CANDIDATE, READINESS, Caller, responsibilities


class Assurance(Caller):
    def test_missing_responsibility_blocks_work_before_reservation(self):
        self.start()
        criteria = {"recovery": "retrievable", "capacity": "assignable"}
        args = dict(owner="lead", authority="approved improvement", criteria=criteria)
        request = dict(self.binding, actor="main", task="improvement", attempt=0, args=args)
        self.call("open", request, "responsibilities")
        args["responsibilities"] = {
            "recovery": dict(failure="Git collects the earlier head", observe="read both commits after gc")
        }
        self.call("open", request, "capacity")
        self.assign("one", 0, "unknown outcome", task="improvement")
        args["responsibilities"]["capacity"] = dict(
            failure="one required pool is exhausted", observe="acquire all resources in the worker"
        )
        self.call("open", request)
        self.assertEqual(self.assign("one", 0, task="improvement")["state"], "active")

    def setup_delivery(self, *, custody=None, **extra):
        self.start()
        self.enroll("judge", "verify")
        self.enroll("reader", "review")
        criteria = {"content": "matches", "custody": "contained"}
        rules = responsibilities(criteria)
        rules["content"].update(extra)
        rules["custody"].update(custody or {})
        self.act(
            "open",
            "main",
            0,
            task="sample",
            owner="lead",
            criteria=criteria,
            authority="author",
            responsibilities=rules,
        )
        self.assign("one", 0, task="sample")

    def sample(self, action, actor, refusal=None, *, n=1, **args):
        return self.act(action, actor, n, refusal, task="sample", **args)

    def send(self, refusal=None, **changes):
        delivery = dict(candidate=CANDIDATE, payload="replacement", grant="sample/one", source="worker")
        return self.sample("submit", "one", refusal, **(delivery | changes))

    def test_preparation_is_private_and_failure_costs_no_start(self):
        self.setup_delivery(reconcile=True)
        self.send("perfect", readiness=READINESS | dict(changed_tests=["perfect"]))
        self.send(readiness=READINESS | dict(changed_tests=["perfect"], exercised={"perfect": "10 rejected"}))
        args = dict(self.binding, task="sample", actor="judge", attempt=1, args=dict(candidate=CANDIDATE))
        self.call("begin-assessment", args, "probe")
        self.sample("begin-assessment", "judge", "reconciliation", candidate=CANDIDATE)
        self.sample("confirm-readiness", "lead", criterion="", candidate=CANDIDATE, reference="changed suite")
        self.assertEqual(self.call("status")["verification_usage"]["ordinary"], 0)
        probe = dict(main="open", alternate="queued shortcut", expected="no action after closing")
        started = self.sample("begin-assessment", "judge", candidate=CANDIDATE, probe=probe)
        self.assertEqual(started["payload"], "replacement")
        status = self.call("status")
        self.assertNotIn("queued shortcut", json.dumps(status))
        self.assertEqual(status["verification_usage"]["ordinary"], 1)

    def test_validation_can_finish_after_review_but_cannot_be_skipped(self):
        self.setup_delivery(checks=["suite"], assumptions=["retained"], integration=["consumer"])
        self.send()
        self.assess("reviewer", "reader", 1, task="sample")
        self.assess("verifier", "judge", 1, task="sample")
        choice = dict(candidate=CANDIDATE, source="reconciled")
        self.sample("accept", "lead", "suite pending", **choice)
        result = dict(stage="checks", check="suite", passed=True, reference="tests passed")
        self.sample("validation", "lead", "wrong validation candidate", candidate="0" * 64, **result)
        self.sample(
            "validation",
            "lead",
            candidate=CANDIDATE,
            **(result | dict(passed=None, reference="runner offline")),
        )
        self.sample("accept", "lead", "suite unavailable", **choice)
        view = self.call("catch-up", dict(self.binding, actor="main", args={}))
        self.assertIn(
            "checks/suite unavailable", next(row["gaps"] for row in view["outcomes"] if row["id"] == "sample")
        )
        self.sample("validation", "lead", candidate=CANDIDATE, **result)
        self.sample("validation", "lead", "already recorded", candidate=CANDIDATE, **result)
        self.sample("accept", "lead", "retained pending", **choice)
        challenge = dict(
            model_author="judge",
            assumption="retained",
            counterexample="dangling commit",
            consumer="checkout",
            observed="read both commits after collection",
            limits="local repository",
        )
        check = dict(
            stage="assumptions",
            check="retained",
            passed=True,
            candidate=CANDIDATE,
            reference="gc exercise",
            challenge=challenge,
        )
        self.sample("validation", "judge", "independent challenger", **check)
        challenge["model_author"] = "one"
        self.sample("validation", "judge", **check)
        self.sample("accept", "lead", **choice)
        self.sample("integrate", "main", "consumer pending", **choice)
        self.sample(
            "validation",
            "lead",
            stage="integration",
            check="consumer",
            passed=True,
            candidate=CANDIDATE,
            reference="consumer reads preview",
        )
        self.assertEqual(self.sample("integrate", "main", **choice)["payload"], "replacement")

    @staticmethod
    def bundle(**parts):
        payload = json.dumps(parts, sort_keys=True, separators=(",", ":"))
        return dict(candidate=hashlib.sha256(payload.encode()).hexdigest(), payload=payload)

    def test_prerequisite_crosses_only_an_unrelated_increment(self):
        self.setup_delivery(inputs=["events"], custody=dict(inputs=["theme"]))
        for criterion in ("content", "custody"):
            self.sample(
                "plan-check",
                "lead",
                criterion=criterion,
                requires=[] if criterion == "content" else ["content"],
                verifier="judge",
                repair=False,
                source="menu",
            )
        first = self.bundle(events="ignore while closed")
        second = self.bundle(events="ignore while closed", theme="blue")
        changed = self.bundle(events="accept while closed", theme="blue")
        grant = dict(grant="sample/one", source="implementation")
        ticket = self.sample("ready", "one", criterion="content", **grant, **first)
        begin = dict(self.binding, actor="judge", task="sample", attempt=1, args=ticket)
        self.call("start-check", begin, "probe")
        self.sample("start-check", "judge", **ticket)
        self.sample(
            "finish-check", "judge", **ticket, actual="matches", reference="closed", challenge="keyboard"
        )
        self.sample("ready", "one", "dependency pending", criterion="custody", **grant, **second)
        comparison = dict(
            previous=first["candidate"],
            serial=ticket["serial"],
            criterion="content",
            source="reviewed inputs",
        )
        self.sample(
            "compare-check",
            "lead",
            "changed support",
            **comparison,
            **changed,
            impact={"events": "changed", "theme": "new"},
        )
        self.sample("compare-check", "lead", "theme", **comparison, **second, impact={})
        self.sample("compare-check", "lead", **comparison, **second, impact={"theme": "color only"})
        self.sample(
            "compare-check", "lead", "current completed", **comparison, **second, impact={"theme": "retry"}
        )
        style = self.sample("ready", "one", criterion="custody", **grant, **second)
        self.sample("start-check", "judge", **style)
        self.sample(
            "finish-check", "judge", **style, actual="contained", reference="appearance", challenge="contrast"
        )
        self.send(**second)
        self.assertEqual(self.call("status")["verification_usage"]["ordinary"], 2)
        observations = dict(
            content=dict(actual="matches", reference="closed"),
            custody=dict(actual="contained", reference="appearance"),
        )
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            self.assess(role, actor, 1, task="sample", candidate=second["candidate"], cases=observations)
        self.sample(
            "improve", "lead", candidate=second["candidate"], source="granted", finding="queue events"
        )
        self.assign("two", 1, task="sample")
        queued = self.bundle(events="queued dismissal", theme="blue")
        patch = dict(grant="sample/two", source="callback", **queued)
        for criterion, result in observations.items():
            ticket = self.sample("ready", "two", n=2, criterion=criterion, **patch)
            self.sample("start-check", "judge", n=2, **ticket)
            result["reference"] += " after callback"
            self.sample("finish-check", "judge", n=2, challenge="queue", **ticket, **result)
        self.sample("submit", "two", n=2, **patch)
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            self.sample(
                "compare-assessment",
                actor,
                "changed support for content",
                n=2,
                role=role,
                original=second["candidate"],
                candidate=queued["candidate"],
                impact={"events": "queued"},
                support={"custody": "theme unchanged"},
            )
            result = self.assess(
                role, actor, 2, task="sample", candidate=queued["candidate"], cases=observations
            )
            self.assertEqual(result["round"], 2)
        self.sample("accept", "lead", n=2, candidate=queued["candidate"], source="both rechecked")

    def test_late_fixture_correction_does_not_create_a_new_judgment(self):
        self.personal.write_text(BASE.replace("rounds = 3", "rounds = 1\nverification_rounds = 1"))
        self.setup_delivery(inputs=["controller"], checks=["suite"], custody=dict(inputs=["assertions"]))
        old = self.bundle(controller="requires ten", assertions="reject contradiction", fixture="9")
        new = self.bundle(controller="requires ten", assertions="reject contradiction", fixture="10")
        self.send(**old)
        for role, actor in [("reviewer", "reader"), ("verifier", "judge")]:
            self.assess(role, actor, 1, task="sample", candidate=old["candidate"])
        self.sample(
            "validation",
            "lead",
            candidate=old["candidate"],
            stage="checks",
            check="suite",
            passed=False,
            reference="wrong input",
        )
        original = dict(candidate=old["candidate"], source="approved fixture correction")
        self.sample("accept", "lead", "suite failed", **original)
        repair = dict(**original, worker="two", grant="sample/two", finding="wrong perfect score")
        self.sample("correct", "lead", "controller decision", paths=["fixture"], **repair)
        self.sample("correct", "main", "assessed inputs", paths=["assertions"], **repair)
        self.sample("correct", "main", paths=["fixture"], **repair)
        self.assign("one", 1, "correction grant", task="sample", grant="wrong")
        self.assign("two", 1, task="sample")
        edit = dict(grant="sample/two", source="restored perfect mark")
        weaker = self.bundle(controller="requires ten", assertions="always pass", fixture="10")
        self.sample("submit", "two", "changed support", n=2, **weaker, **edit)
        self.sample("submit", "two", n=2, **new, **edit)
        candidate = new["candidate"]
        self.sample("begin-assessment", "judge", "comparison", n=2, candidate=candidate)
        comparison = dict(
            original=old["candidate"],
            candidate=candidate,
            impact={"fixture": "test data only"},
            support={"content": "controller unchanged", "custody": "assertion unchanged"},
            overall="independent evidence still applies",
        )
        self.sample("compare-assessment", "two", "enrolled", n=2, role="reviewer", **comparison)
        self.sample("compare-assessment", "reader", n=2, role="reviewer", **comparison)
        choice = dict(candidate=candidate, source="approve")
        self.sample("accept", "lead", "verified required", n=2, **choice)
        self.sample("compare-assessment", "judge", n=2, role="verifier", **comparison)
        self.sample("accept", "lead", "suite pending", n=2, **choice)
        self.sample(
            "validation",
            "lead",
            n=2,
            candidate=candidate,
            stage="checks",
            check="suite",
            passed=True,
            reference="full rerun",
        )
        state = self.call("status")
        self.assertEqual(state["verification_usage"]["ordinary"], 1)
        self.assertEqual(next(r["rounds"] for r in state["outcomes"] if r["id"] == "sample"), 1)
        self.sample("accept", "lead", n=2, **choice)
        result = self.sample("integrate", "main", n=2, **choice)
        self.assertEqual(result["payload"], new["payload"])
        self.sample("retire", "main", n=2, **choice)
        self.assertFalse(list(self.coord.glob("result-*")))

    def improved_fixture(self, *, planned=False, validated=False):
        self.personal.write_text(BASE.replace("rounds = 3", "rounds = 2\nverification_rounds = 2"))
        self.setup_delivery(
            inputs=["handler"],
            role_inputs=dict(reviewer=["journey"], verifier=["probe"]),
            custody=dict(inputs=["guard"]),
            checks=["suite"],
        )
        shared = dict(guard="closed", journey="open then close", probe="keyboard")
        first = self.bundle(handler="sync", fixture="10", **shared)
        better = self.bundle(handler="queued", fixture="9", **shared)
        fixed = self.bundle(handler="queued", fixture="10", **shared)
        roles = (("reviewer", "reader"), ("verifier", "judge"))
        suite = dict(stage="checks", check="suite", reference="perfect-score input")

        def check_slices(n, worker, payload, content_ref):
            tickets = {}
            for criterion, actual, ref in (
                ("content", "matches", content_ref),
                ("custody", "contained", "judge/paths"),
            ):
                if n == 1:
                    self.sample(
                        "plan-check",
                        "lead",
                        criterion=criterion,
                        requires=[],
                        verifier="judge",
                        repair=False,
                        source="two slices",
                    )
                ticket = self.sample(
                    "ready",
                    worker,
                    n=n,
                    criterion=criterion,
                    source="complete",
                    grant="sample/" + worker,
                    **payload,
                )
                self.sample("start-check", "judge", n=n, **ticket)
                self.sample(
                    "finish-check",
                    "judge",
                    n=n,
                    actual=actual,
                    reference=ref,
                    challenge="queued event",
                    **ticket,
                )
                tickets[criterion] = ticket
            return tickets

        if planned:
            check_slices(1, "one", first, "judge/output")
        self.send(**first)
        for role, actor in roles:
            self.assess(role, actor, 1, task="sample", candidate=first["candidate"])
        self.sample("validation", "lead", candidate=first["candidate"], passed=True, **suite)
        self.sample("improve", "lead", candidate=first["candidate"], finding="queue", source="iteration")
        self.assign("two", 1, task="sample")
        if planned:
            tickets = check_slices(2, "two", better, "queue")
        self.sample("submit", "two", n=2, grant="sample/two", source="callback", **better)
        for role, actor in roles:
            self.sample(
                "compare-assessment",
                actor,
                n=2,
                role=role,
                original=first["candidate"],
                candidate=better["candidate"],
                support={"custody": "same guard"},
                impact={"handler": "new callback", "fixture": "test data only"},
            )
            result = self.assess(
                role,
                actor,
                2,
                task="sample",
                candidate=better["candidate"],
                scores=dict(content=9, overall=9),
                cases=dict(content=dict(actual="matches", reference="queue")),
            )
            self.assertEqual(result["round"], 2)
        self.sample("validation", "lead", n=2, candidate=better["candidate"], passed=validated, **suite)
        request = dict(
            candidate=better["candidate"],
            source="authorized",
            worker="one",
            grant="fix",
            finding="correct example input only",
        )
        self.sample("correct", "main", n=2, paths=["fixture"], **request)
        held = {r["candidate"] for r in self.call("status")["passing"]}
        self.assertEqual(held, {first["candidate"], better["candidate"]})
        self.assign("one", 2, task="sample", grant="fix")
        delivery = dict(grant="fix", source="restore fixture")
        if planned:
            for criterion, ticket in tickets.items():
                self.sample(
                    "compare-check",
                    "lead",
                    n=3,
                    criterion=criterion,
                    serial=ticket["serial"],
                    previous=better["candidate"],
                    source="correction",
                    impact={"fixture": "unrelated"},
                    **fixed,
                )
        else:
            for item in ("journey", "probe", "guard"):
                changed = json.loads(fixed["payload"])
                changed[item] = "weakened"
                self.sample("submit", "one", "changed support", n=3, **delivery, **self.bundle(**changed))
        self.sample("submit", "one", n=3, **delivery, **fixed)
        candidate = fixed["candidate"]
        self.sample("begin-assessment", "judge", "comparison", n=3, candidate=candidate)
        if validated:
            self.sample(
                "keep-pass", "lead", "stronger validated", n=3, candidate=first["candidate"], source="old"
            )
        else:
            self.sample(
                "keep-pass", "lead", "suite failed", n=3, candidate=better["candidate"], source="invalid"
            )
        for role, actor in roles:
            if role == "verifier":
                self.sample("accept", "lead", "verified required", n=3, candidate=candidate, source="early")
            result = self.sample(
                "compare-assessment",
                actor,
                n=3,
                role=role,
                original=better["candidate"],
                candidate=candidate,
                support=dict(content="same queue", custody="same guard"),
                overall="both observations apply",
                impact={"fixture": "outside support"},
            )
            self.assertEqual(result["round"], 2)
        self.sample(
            "correct",
            "main",
            "ordinary assessment",
            n=3,
            paths=["fixture"],
            **(request | dict(candidate=candidate)),
        )
        self.sample("accept", "lead", "suite pending", n=3, candidate=candidate, source="early")
        return first, better, fixed, suite

    def assert_delivery(self, expected, n, *, starts=2):
        status = self.call("status")
        self.assertEqual(status["passing"], [])
        self.assertEqual(status["verification_usage"]["ordinary"], starts)
        self.assertEqual(next(r["rounds"] for r in status["outcomes"] if r["id"] == "sample"), 2)
        selected = dict(candidate=expected["candidate"], source="validated")
        self.assertEqual(self.sample("integrate", "main", n=n, **selected)["payload"], expected["payload"])
        self.sample("retire", "main", n=n, **selected)
        self.assertFalse(list(self.coord.glob("result-*")))
        self.assertFalse(self.call("status")["cleanup_pending"])

    def test_correction_of_mixed_improvement_preserves_both_judgments(self):
        first, _, fixed, suite = self.improved_fixture()
        view = self.call("catch-up", dict(self.binding, actor="main", args={}))
        row = next(item for item in view["outcomes"] if item["id"] == "sample")
        self.assertEqual(row["fallback"]["candidate"], first["candidate"])
        self.enroll("peer", "lead")
        transfer = dict(owner="peer", receipt="ack", source="handoff")
        proof = dict(
            stage="delivery",
            candidate=fixed["candidate"],
            retained=row["passing"]["candidate"],
            verifier="judge",
            source="revalidated",
        )
        self.sample("transfer", "main", "fallback", n=3, revalidation=proof, **transfer)
        self.sample(
            "transfer",
            "main",
            "earlier fallback",
            n=3,
            revalidation=dict(proof, fallback=fixed["candidate"]),
            **transfer,
        )
        self.sample(
            "transfer", "main", n=3, revalidation=dict(proof, fallback=first["candidate"]), **transfer
        )
        self.sample("validation", "peer", n=3, candidate=fixed["candidate"], passed=True, **suite)
        self.sample("accept", "peer", n=3, candidate=fixed["candidate"], source="current suite")
        self.assert_delivery(fixed, 3)

    def test_rolled_up_correction_keeps_the_earlier_fallback_until_approval(self):
        first, _, fixed, suite = self.improved_fixture(planned=True)
        self.sample("validation", "lead", n=3, candidate=fixed["candidate"], passed=False, **suite)
        self.sample("keep-pass", "lead", n=3, candidate=first["candidate"], source="earlier proof")
        self.assert_delivery(first, 1, starts=4)

    def test_failed_correction_of_improvement_preserves_last_valid_delivery(self):
        first, _, fixed, suite = self.improved_fixture()
        self.sample("validation", "lead", n=3, candidate=fixed["candidate"], passed=False, **suite)
        self.sample("accept", "lead", "suite failed", n=3, candidate=fixed["candidate"], source="failed")
        outcome = self.sample(
            "reassess",
            "main",
            n=3,
            candidate=fixed["candidate"],
            reason="test needs redesign",
            source="new evidence",
        )
        self.assertEqual(outcome, dict(state="exhausted", round=2))
        self.sample("keep-pass", "lead", n=3, candidate=first["candidate"], source="independent control")
        self.assert_delivery(first, 1)

    def test_recovery_preserves_validated_improvement_when_only_correction_fails(self):
        first, better, fixed, suite = self.improved_fixture(validated=True)
        self.sample("validation", "lead", n=3, candidate=fixed["candidate"], passed=False, **suite)
        outcome = self.sample(
            "reassess",
            "main",
            n=3,
            candidate=fixed["candidate"],
            reason="only the correction failed",
            source="fixture control",
        )
        self.assertEqual(outcome, dict(state="exhausted", round=2))
        self.assertEqual([r["candidate"] for r in self.call("status")["passing"]], [better["candidate"]])
        self.sample(
            "keep-pass", "lead", "wrong decision candidate", n=3, candidate=first["candidate"], source="old"
        )
        self.sample("keep-pass", "lead", n=3, candidate=better["candidate"], source="last validated")
        self.assert_delivery(better, 2)

    def test_failed_validation_preserves_the_spent_round(self):
        self.personal.write_text(BASE.replace("rounds = 3", "rounds = 1"))
        self.setup_delivery(checks=["menu"])
        self.send()
        for role, actor in [("reviewer", "reader"), ("verifier", "judge")]:
            self.assess(role, actor, 1, task="sample")
        decision = dict(candidate=CANDIDATE, source="observed", reason="test never opened the menu")
        self.sample("reassess", "main", "failed validation", **decision)
        self.sample(
            "validation",
            "lead",
            stage="checks",
            check="menu",
            passed=False,
            candidate=CANDIDATE,
            reference="no change while open",
        )
        self.assertEqual(self.sample("reassess", "main", **decision), dict(round=1, state="exhausted"))
        self.assign("two", 1, "unavailable", task="sample")

    def test_assumption_needs_its_own_challenge(self):
        self.setup_delivery(assumptions=["retained", "capacity"])
        self.send()
        proof = dict(
            model_author="one",
            assumption="retained",
            counterexample="pruned",
            consumer="checkout",
            observed="read head and preview",
            limits="local",
        )
        result = dict(
            stage="assumptions",
            check="capacity",
            candidate=CANDIDATE,
            passed=True,
            reference="retention-control",
            challenge=proof,
        )
        self.sample("validation", "judge", "wrong assumption", **result)
        self.sample("validation", "judge", **(result | dict(check="retained")))
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            self.assess(role, actor, 1, task="sample")
        self.sample("accept", "lead", "capacity pending", candidate=CANDIDATE, source="challenge incomplete")

    def test_partial_comparison_requires_fresh_overall_and_changed_claim(self):
        self.setup_delivery(inputs=["logic"], custody=dict(inputs=["retention"]))
        old = self.bundle(logic="1", retention="pin")
        new = self.bundle(logic="2", retention="pin")
        self.send(**old)
        for role, actor in [("reviewer", "reader"), ("verifier", "judge")]:
            self.assess(role, actor, 1, task="sample", candidate=old["candidate"])
        self.sample("improve", "lead", candidate=old["candidate"], source="granted", finding="add alternate")
        self.assign("two", 1, task="sample")
        self.sample("submit", "two", n=2, grant="sample/two", source="revised", **new)
        partial = dict(
            original=old["candidate"],
            candidate=new["candidate"],
            impact={"logic": "new branch"},
            support={"custody": "same retention contract and evidence"},
        )
        for role, actor in [("reviewer", "reader"), ("verifier", "judge")]:
            self.sample(
                "compare-assessment",
                actor,
                "changed support",
                n=2,
                role=role,
                **(partial | dict(support={"content": "same"})),
            )
            response = self.sample("compare-assessment", actor, n=2, role=role, **partial)
            self.assertEqual(response["retained"], ["custody"])
        self.sample(
            "accept", "lead", "verified required", n=2, candidate=new["candidate"], source="premature"
        )
        for role, actor in [("reviewer", "reader"), ("verifier", "judge")]:
            result = self.assess(
                role,
                actor,
                2,
                task="sample",
                candidate=new["candidate"],
                scores={"overall": 9, "content": 9},
                cases={"content": dict(actual="matches", reference="new branch")},
                refinements=["check concurrent readers"],
            )
            self.assertEqual(result["round"], 2)
        self.assertTrue(result["improvement_available"])
        self.sample(
            "improve",
            "lead",
            n=2,
            candidate=new["candidate"],
            finding="try again",
            source="preserve mixed delivery",
        )
        self.assign("one", 2, task="sample", grant="third")
        third = self.bundle(logic="2", retention="discard")
        self.sample("submit", "one", n=3, grant="third", source="third", **third)
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            chain = dict(
                original=new["candidate"],
                candidate=third["candidate"],
                impact={"retention": "changed"},
                role=role,
            )
            self.sample(
                "compare-assessment",
                actor,
                "changed support",
                n=3,
                support={"custody": "still applies"},
                **chain,
            )
            self.sample("compare-assessment", actor, n=3, support={"content": "logic unchanged"}, **chain)
        result = self.assess(
            "reviewer",
            "reader",
            3,
            task="sample",
            candidate=third["candidate"],
            scores={"overall": 9, "custody": 8},
            cases={"custody": dict(actual="lost", reference="collected")},
        )
        self.assertEqual(result["round"], 3)
        self.assertFalse(result["passed"])
        choice = dict(candidate=new["candidate"], source="restore strongest supported delivery")
        self.sample("keep-pass", "lead", n=3, **choice)
        self.assertEqual(self.sample("integrate", "main", n=2, **choice)["payload"], new["payload"])

    def test_independent_bases_survive_multiple_disjoint_replacements(self):
        self.setup_delivery(
            inputs=["logic"],
            role_inputs=dict(verifier=["fixture"], reviewer=["consumer"]),
            custody=dict(inputs=["retention"]),
        )
        first = self.bundle(logic="guard", consumer="journey", fixture="9", retention="pin")
        self.send(**first)
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            self.assess(role, actor, 1, task="sample", candidate=first["candidate"])
        self.sample(
            "improve", "lead", candidate=first["candidate"], source="coverage", finding="correct fixture"
        )
        self.assign("two", 1, task="sample")
        second = self.bundle(logic="guard", consumer="journey", fixture="10", retention="pin")
        self.sample("submit", "two", n=2, grant="sample/two", source="fixture", **second)
        reasons = dict(content="consumer unchanged", custody="still pinned")
        info = dict(original=first["candidate"], candidate=second["candidate"], impact={"fixture": "input"})
        self.sample(
            "compare-assessment", "reader", n=2, role="reviewer", support=reasons, overall="consumer", **info
        )
        self.sample(
            "compare-assessment",
            "judge",
            "changed support",
            n=2,
            role="verifier",
            support=reasons,
            overall="fixture",
            **info,
        )
        self.sample(
            "compare-assessment", "judge", n=2, role="verifier", support={"custody": "pinned"}, **info
        )
        self.assess(
            "verifier",
            "judge",
            2,
            task="sample",
            candidate=second["candidate"],
            scores=dict(overall=9, content=9),
            cases=dict(content=dict(actual="matches", reference="correct fixture")),
        )
        self.sample(
            "improve", "lead", n=2, candidate=second["candidate"], source="grant", finding="explain result"
        )
        self.assign("one", 2, task="sample", grant="third")
        third = self.bundle(logic="guard", consumer="journey", fixture="10", retention="pin", note="usage")
        self.sample("submit", "one", n=3, grant="third", source="note", **third)
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            result = self.sample(
                "compare-assessment",
                actor,
                n=3,
                role=role,
                original=second["candidate"],
                candidate=third["candidate"],
                impact={"note": "guidance"},
                support=reasons,
                overall="intact",
            )
            self.assertEqual(result["round"], 2)
        choice = dict(candidate=third["candidate"], source="independent support")
        self.sample("accept", "lead", n=3, **choice)
        self.assertEqual(self.sample("integrate", "main", n=3, **choice)["payload"], third["payload"])
        self.assertEqual(self.call("status")["verification_usage"]["ordinary"], 2)
