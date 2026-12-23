"""Exercise the independent design and configuration entry points through their actual process boundary."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import test_workflow as workflow

SKILLS = Path(__file__).resolve().parents[1] / "skills"
DESIGN = SKILLS / "design-work/scripts/design.py"
CONFIG = SKILLS / "configure-orchestration/scripts/configure.py"


class Independent(workflow.Caller):
    def entry(self, path, action, args, refusal=None):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(path), action],
            input=json.dumps(args).encode(),
            cwd=self.coord,
            capture_output=True,
            timeout=20,
        )
        self.assertEqual(result.returncode, 0 if refusal is None else 2, result.stdout + result.stderr)
        outcome = json.loads(result.stdout)
        if refusal is not None:
            self.assertIn(refusal, outcome["refused"])
        return outcome

    def test_proposal_preserves_human_text_and_does_not_activate(self):
        raw = (
            workflow.BASE.replace("threshold = 9", "threshold  =  9   # preserve 9 on this line")
            .replace("\n", "\r\n")
            .encode()
        )
        self.personal.write_bytes(raw)
        data = dict(
            path=str(self.personal),
            before=hashlib.sha256(raw).hexdigest(),
            request="Require a ten for this run",
            key="threshold",
            value=10,
        )
        self.entry(CONFIG, "propose", data | {"value": 9.5}, "integer")
        self.entry(CONFIG, "propose", data | {"before": "0" * 64}, "settings file changed")
        result = self.entry(CONFIG, "propose", data)
        self.assertFalse(result["applied"])
        self.assertEqual(result["toml"].encode(), raw.replace(b"  9 ", b"  10 "))
        self.assertEqual(self.personal.read_bytes(), raw)
        run = self.coord / "proposed.toml"
        run.write_bytes(result["toml"].encode())
        setup = self.settings | dict(layers={"personal": str(self.personal), "run": str(run)})
        preview = self.entry(CONFIG, "preview", setup)
        self.assertEqual(preview, self.call("preview", setup))
        self.assertEqual(preview["config"]["limits"]["threshold"], 10)
        self.assertEqual(preview["config"]["origins"]["limits.threshold"], "run")
        self.assertFalse((self.coord / "workflow.sqlite3").exists())

    def test_approved_change_uses_one_current_impact_and_replays_only_the_receipt(self):
        self.start()
        self.assign("one", 0)
        run = self.coord / "active.toml"
        run.write_text("version=1\n[limits]\nthreshold=10\n")
        settings = self.settings | dict(layers={"personal": str(self.personal), "run": str(run)})

        def command(**args):
            return dict(coord=str(self.coord), command=dict(self.binding, actor="main", args=args))

        proposal = self.entry(CONFIG, "impact", command(settings=settings))
        self.assertEqual(proposal["owners"], ["lead"])
        self.assertEqual(proposal["affected"], ["task"])
        self.assertEqual(proposal["limits"], ["threshold"])
        apply = command(settings=settings, expected=proposal["expected"], approval="approval/1")
        apply["command"]["operation"] = "config.1"
        denied = apply | dict(command=apply["command"] | dict(actor="lead"))
        self.entry(CONFIG, "configure", denied, "controller required")
        self.assertEqual(self.call("status")["revision"], self.binding["revision"])
        result = self.entry(CONFIG, "configure", apply)
        self.assertEqual(result["revision"], proposal["revision"])
        self.assertEqual(self.entry(CONFIG, "configure", apply)["replayed"], "config.1")
        status = self.call("status")
        self.assertEqual(status["outcomes"][0]["state"], "stopping")
        self.assertEqual(len(status["corrections"]), 1)
        self.submit("one", 1, "x" * 64, "wrong run or revision")

    def test_scoped_design_requires_evidence_and_preserves_thread_obligations(self):
        thread: dict = dict(
            substantial=True, grant=None, related=None, pending=[], handoff=None, acceptance=None
        )
        request = dict(
            question="Do we need another incident store?",
            owner="design",
            scope="reporter",
            consulted={"runtime": "runtime/1", "reporter": "reporter/2"},
            sources=["request/1"],
            existing="independent terminal recovery on attempt one",
            new_burden=False,
            gap=None,
            options={"retain": "one set of receipts", "split": "two writes to reconcile"},
            recommendation="retain",
            decision="tradeoff",
            thread=thread,
        )

        def check(**changes):
            return self.entry(DESIGN, "consult", request | dict(thread=thread | changes))

        self.assertEqual(check()["thread"], "local")
        self.entry(DESIGN, "consult", request | dict(new_burden=True, recommendation="split"), "bounded text")
        thread.update(grant="issue/1")
        self.assertEqual(check()["thread"], "check placement")
        thread.update(related="existing")
        self.assertEqual(check()["thread"], "reuse")
        self.assertEqual(check(grant=None)["thread"], "hold")
        thread.update(handoff="origin/1")
        self.assertEqual(check()["thread"], "retain")
        thread.update(acceptance="lead/1")
        self.assertEqual(check(pending=["author decision"])["thread"], "retain")
        self.assertEqual(check()["thread"], "check retirement")
        self.assertEqual(check()["decision"], "author")
        self.assertFalse(check()["authority"])
        inferred = self.entry(DESIGN, "consult", request | dict(decision="proposal"))
        self.assertEqual(inferred["decision"], "author")
        self.assertFalse(inferred["authority"])
        self.assertFalse((self.coord / "workflow.sqlite3").exists())

    def test_provisional_without_reproduction_and_no_limit_reset(self):
        hypotheses = dict(
            coupled=dict(mechanism="reporter blocks persistence", test="empty", control="saved"),
            reply=dict(mechanism="response lost", test="saved", control="saved"),
        )
        request: dict = dict(
            issue="receipt",
            symptom="no response",
            owner="lead",
            limit=2,
            hypotheses=hypotheses,
            observations=[],
            regression=None,
            commission=None,
        )

        def classify(**changes):
            return self.entry(DESIGN, "diagnose", request | changes)

        self.assertEqual(classify()["status"], "provisional")
        inconclusive = dict(
            number=1, investigator="one", source="first", test=None, control=None, strategy=None
        )
        request["observations"] = [inconclusive]
        handoff = dict(role="coordinator", scope="local", source="lead/2", escalate="main")
        request["commission"] = handoff
        self.assertEqual(classify()["remaining"], 1)
        changed = inconclusive | dict(
            number=2, investigator="two", source="followup", test="saved", control="saved"
        )
        request["observations"].append(changed)
        self.assertEqual(classify()["supported"], "reply")
        # The second observation is missing its control here. Exhaustion alone gives no answer.
        changed["control"] = None
        result = classify()
        self.assertEqual(
            (result["status"], result["remaining"], result["action"]), ("provisional", 0, "escalate")
        )
        self.entry(
            DESIGN, "diagnose", request | dict(observations=[inconclusive, changed, changed]), "exhausted"
        )
        self.entry(DESIGN, "diagnose", request | dict(regression={}), "no discriminating evidence")
        changed.update(test="empty", control="saved")
        self.assertEqual(classify()["supported"], "coupled")
        fix = dict(
            correction="isolate submission",
            authorization="approval/1",
            before="empty",
            after="saved",
            unchanged="saved",
            expected="saved",
            source="regression/1",
        )
        self.entry(DESIGN, "diagnose", request | dict(regression=fix | dict(after="empty")), "unverified")
        self.assertEqual(classify(regression=fix)["status"], "verified in named regression")
        for a, b in (("saved", "empty"), ("empty", "saved"), ("empty", "unpredicted")):
            request["observations"] = [inconclusive | dict(test=a, control="saved"), changed | dict(test=b)]
            conflict = classify()
            self.assertEqual(
                (conflict["supported"], conflict["action"], conflict["status"]),
                (None, "escalate", "provisional"),
            )
            self.entry(DESIGN, "diagnose", request | dict(regression=fix), "no discriminating evidence")
        request["observations"] = [inconclusive | dict(test="saved", control="saved")]
        request["hypotheses"] = hypotheses | dict(duplicate=hypotheses["reply"])
        self.assertIsNone(classify()["supported"])
        self.assertFalse((self.coord / "workflow.sqlite3").exists())

    def test_explanation_keeps_limits_visible_and_escapes_inputs(self):
        chart = self.entry(
            DESIGN,
            "explain",
            dict(
                question="Was the terminal record lost?",
                symptom="<script>untrusted()</script>",
                boundary="one attempt",
                unproved=["production cause"],
                assumptions=["caller can reopen the run"],
                steps=[
                    dict(action="Submit", state="committed"),
                    dict(action="Lose response", state="unknown"),
                    dict(action="Recover", state="committed"),
                ],
                details="Trace <1, 2, 3>",
                evidence=["controller/1"],
            ),
        )["html"]
        self.assertNotIn("<script>", chart)
        self.assertIn("&lt;script&gt;", chart)
        self.assertLess(chart.index("production cause"), chart.index("<details>"))
        self.assertEqual(chart.count("<strong>committed</strong>"), 2)
        self.assertFalse((self.coord / "workflow.sqlite3").exists())

    def test_conflicting_evidence_and_expired_authority(self):
        pairs = dict(
            coupled=dict(mechanism="reporter disrupts write", test="empty", control="saved"),
            lost=dict(mechanism="reply dropped", test="silent receipt", control="saved"),
        )
        first = dict(
            investigator="one", number=1, source="probe/1", test="empty", control="saved", strategy=None
        )
        second = first | dict(investigator="two", number=2, source="probe/2", test="silent receipt")
        data = dict(
            issue="reporter",
            symptom="no reply",
            owner="lead",
            limit=2,
            commission=None,
            regression=None,
            hypotheses=pairs,
            observations=[first, second],
        )
        outcome = self.entry(DESIGN, "diagnose", data)
        self.assertEqual(outcome["remaining"], 0)
        self.assertIsNone(outcome["supported"])
        self.assertEqual(outcome["action"], "escalate")
        correction = dict(
            before="empty",
            after="saved",
            expected="saved",
            unchanged="saved",
            authorization="grant",
            source="test/3",
            correction="isolate reporter",
        )
        self.entry(DESIGN, "diagnose", data | dict(regression=correction), "no discriminating evidence")
        self.entry(DESIGN, "diagnose", data | dict(observations=[second]), "incomplete investigation history")
        self.entry(
            DESIGN,
            "diagnose",
            data | dict(observations=[first, second | dict(source="probe/1")]),
            "duplicate observation",
        )
        single = self.entry(DESIGN, "diagnose", data | dict(observations=[first]))
        self.assertEqual((single["supported"], single["remaining"]), ("coupled", 1))
        blocked = data | dict(
            limit=3, observations=[first, second, second | dict(number=3, source="probe/3")]
        )
        self.entry(DESIGN, "diagnose", blocked, "bounded text")
        self.assertFalse(outcome["authority"])
