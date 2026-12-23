"""Exercise the workflow CLI and a disconnected, private Git ref transaction."""

import hashlib
import json
import os
import sqlite3
from contextlib import closing
import subprocess
import sys

import test_workflow as fixture


class LocalGit:
    def __init__(self, coord, *, protected=False):
        self.repo = coord / "sample.git"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="Fixture",
            GIT_COMMITTER_NAME="Fixture",
            GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_EMAIL="fixture@example.invalid",
            TMP=str(coord),
            TEMP=str(coord),
            TMPDIR=str(coord),
        )
        template = coord / "template"
        template.mkdir()
        if protected:
            hook = template / "hooks" / "reference-transaction"
            hook.parent.mkdir()
            hook.write_bytes(
                b'#!/bin/sh\nif test "$1" = prepared && grep -q " refs/workflow/receipts/"; then echo "fixture protection refused" >&2; exit 1; fi\nexit 0\n'
            )
            hook.chmod(0o755)
        self.git("init", "--bare", "--quiet", "--template=" + str(template))
        self.rules = dict(
            version=1, pattern="refs/workflow/heads/*", methods=["merge", "squash"], signers=None
        )
        self.rule()
        self.initial = self.commit({"model.py": "def value(): return 1\n", "screen.py": "print(value())\n"})
        self.set("heads/main", self.initial)

    def git(self, *args, data=None):
        return (
            subprocess.run(
                ["git", "--no-optional-locks", "-C", str(self.repo), *args],
                env=self.env,
                input=data,
                capture_output=True,
                check=True,
            )
            .stdout.decode()
            .strip()
        )

    def set(self, ref, oid):
        self.git("update-ref", "refs/workflow/" + ref, oid)
        return oid

    def get(self, ref):
        return self.git("rev-parse", "refs/workflow/" + ref)

    def blob(self, body):
        return self.git("hash-object", "-w", "--stdin", data=body.encode())

    def rule(self):
        self.set("rules", self.blob(json.dumps(self.rules)))

    def commit(self, files, parents=()):
        lines = "".join(f"100644 blob {self.blob(v)}\t{k}\n" for k, v in sorted(files.items()))
        tree = self.git("mktree", data=lines.encode())
        return self.revision(tree, parents)

    def revision(self, tree, parents):
        return self.git("commit-tree", tree, *[v for p in parents for v in ("-p", p)], "-m", "fixture")

    def prepare(self, target, change, method="merge"):
        parent = self.get("heads/" + target)
        child = self.get("heads/" + change)
        tree = self.git("merge-tree", "--write-tree", parent, child)
        return self.set(
            "previews/" + change, self.revision(tree, [parent, child] if method == "merge" else [parent])
        )

    def consumer(self, oid):
        code = "\n".join(self.git("show", oid + ":" + name) for name in ("model.py", "screen.py"))
        return (
            subprocess.run(
                [sys.executable, "-I", "-B", "-c", code],
                env=self.env,
                cwd=self.repo,
                capture_output=True,
                check=True,
            )
            .stdout.decode()
            .strip()
        )


class Landing(fixture.Caller):
    def setUp(self):
        super().setUp()
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        self.repo = LocalGit(
            self.coord, protected=self._testMethodName == "test_existing_protection_vetoes_atomic_transaction"
        )
        self.child = self.repo.set(
            "heads/rate",
            self.repo.commit(
                {"model.py": "def value(): return 7\n", "screen.py": "print(value())\n"}, [self.repo.initial]
            ),
        )
        self.spec = dict(
            repo="sample",
            change="rate",
            target="main",
            stream="totals",
            method="merge",
            consumer="screen.py",
            maintainer="one",
        )

    def request(self, action, actor="main", task="task", n=0, refusal=None, **args):
        return self.act(action, actor, n, refusal, task=task, **args)

    def bind(self, spec=None, task="task", n=0, source="authorized"):
        spec = spec or self.spec
        plan = self.request("inspect-delivery", task=task, n=n, spec=spec)
        self.assertEqual(plan["permissions"], ["preview", "request-landing"])
        self.assertFalse(plan["changes_to_protections"])
        return self.request(
            "bind-change", task=task, n=n, spec=spec, expected=plan["expected"], authority=source
        )

    def prepare(self, spec=None, task="task", n=1):
        spec = spec or self.spec
        worker = spec["maintainer"]
        self.assign(worker, n - 1, task=task, resource=spec["change"])
        commit = self.repo.prepare(spec["target"], spec["change"], spec["method"])
        preview = self.request(
            "preview-change", worker, task, n, grant=task + "/" + worker, source="preparation"
        )
        self.assertEqual(json.loads(preview["payload"])["preview"], commit)
        self.assertEqual(hashlib.sha256(preview["payload"].encode()).hexdigest(), preview["candidate"])
        self.request("submit", worker, task, n, grant=task + "/" + worker, source="submission", **preview)
        return preview["candidate"]

    def checked(self, candidate, task="task", n=1):
        for role, actor in [("reviewer", "reader"), ("verifier", "judge")]:
            result = self.request(
                "assess",
                actor,
                task,
                n,
                role=role,
                candidate=candidate,
                scores={"content": 9, "custody": 9, "overall": 9},
                objections=[],
                cases=self.cases(),
            )
            self.assertTrue(result["passed"])
        self.request("accept", "lead", task, n, candidate=candidate, source="reviewed")

    def cases(self):
        return dict(
            content=dict(actual="matches", reference="case/output"),
            custody=dict(actual="contained", reference="case/custody"),
        )

    def order(self, candidate, task="task", n=1):
        fields = dict(candidate=candidate, permit=f"permit/{task}/{n}")
        self.request("authorize-land", "main", task, n, source="delegation", **fields)
        return fields

    def verify(self, candidate, commit, task="task", n=1):
        tree = self.repo.git("rev-parse", commit + "^{tree}")
        result = self.request(
            "check-landed",
            "judge",
            task,
            n,
            candidate=candidate,
            commit=commit,
            tree=tree,
            boundary="local-git",
            consumer="screen.py",
            cases=self.cases(),
            source="actual",
        )
        self.assertEqual(result, dict(verified=candidate, boundary="local-git", commit=commit))
        self.request("integrate", "main", task, n, candidate=candidate, source="real consumer")

    def improve_preview(self, method):
        self.spec["method"] = method
        self.bind()
        original = self.prepare()
        tip = self.repo.get("previews/rate")
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            self.assess(role, actor, 1, candidate=original)
        self.act("improve", "lead", 1, candidate=original, source="iteration", finding="test key repeat")
        pins = self.call("status")["passing"][0]["refs"]
        self.assertEqual(set(pins.values()), {tip, self.child})
        self.assign("one", 1, grant="rival")
        self.repo.set(
            "heads/rate",
            self.repo.commit(
                {"model.py": "def value(): return 8\n", "screen.py": "print(value())\n"}, [self.repo.initial]
            ),
        )
        self.repo.prepare("main", "rate", method)
        rival = self.request("preview-change", "one", n=2, grant="rival", source="try")
        self.request("submit", "one", n=2, grant="rival", source="revision", **rival)
        self.assess("verifier", "judge", 2, candidate=rival["candidate"])
        return original, tip, rival["candidate"], pins

    def open_scoped(self):
        criteria = dict(content="matches", custody="contained")
        brief = fixture.responsibilities(criteria)
        brief["content"].update(inputs=["model.py"], checks=["suite"])
        brief["custody"].update(inputs=["screen.py"])
        self.request(
            "open",
            task="scoped",
            owner="lead",
            authority="fixture",
            criteria=criteria,
            responsibilities=brief,
        )

    def scoped_correction(self):
        self.open_scoped()
        files = {"model.py": "def value(): return 7\n", "screen.py": "print(value())\n"}

        def revise(mark):
            return self.repo.set(
                "heads/rate", self.repo.commit(dict(files, fixture=mark), [self.repo.initial])
            )

        self.spec["method"] = "squash"
        head = revise("9")
        self.bind(task="scoped")
        original = self.prepare(task="scoped")
        preview = self.repo.get("previews/rate")
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            self.assess(role, actor, 1, task="scoped", candidate=original)
        suite = dict(stage="checks", check="suite", reference="fixture check")
        self.request("validation", "lead", "scoped", 1, candidate=original, passed=False, **suite)
        repair = dict(
            candidate=original, source="limited", grant="fix", paths=["fixture"], finding="wrong mark"
        )
        self.request("correct", "main", "scoped", 1, "wrong maintainer", worker="two", **repair)
        self.request("correct", "main", "scoped", 1, worker="one", **repair)
        self.assertEqual(set(self.call("status")["passing"][0]["refs"].values()), {head, preview})
        self.assign("one", 1, task="scoped", grant="fix")
        revised = revise("10")
        joined = self.repo.prepare("main", "rate", "squash")
        new = self.request("preview-change", "one", "scoped", 2, grant="fix", source="prepare")
        self.request("submit", "one", "scoped", 2, grant="fix", source="correction", **new)
        self.request(
            "keep-pass", "lead", "scoped", 2, "suite failed", candidate=original, source="invalid fallback"
        )
        self.repo.git("reflog", "expire", "--expire=now", "--all")
        self.repo.git("gc", "--prune=now", "--quiet")
        for commit in (head, preview, revised, joined):
            self.assertEqual(self.repo.consumer(commit), "7")
        candidate = new["candidate"]
        comparison = dict(
            original=original,
            candidate=candidate,
            impact={"fixture": "only input data"},
            support=dict(content="model unchanged", custody="screen unchanged"),
            overall="independent support",
        )
        return head, joined, suite, comparison

    def test_scoped_correction_detects_drift_before_preserving_a_judgment(self):
        head, _, _, comparison = self.scoped_correction()
        self.repo.set("heads/rate", head)
        self.request(
            "compare-assessment", "reader", "scoped", 2, "stale delivery pair", role="reviewer", **comparison
        )
        self.assertTrue(
            next(row["blocked"] for row in self.call("status")["outcomes"] if row["id"] == "scoped")
        )

    def test_scoped_correction_compares_protected_contribution_and_preview(self):
        _, joined, suite, comparison = self.scoped_correction()
        candidate = comparison["candidate"]
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            result = self.request("compare-assessment", actor, "scoped", 2, role=role, **comparison)
            self.assertEqual(result["round"], 1)
        self.assertEqual(self.repo.git("show", joined + ":fixture"), "10")
        self.request("validation", "lead", "scoped", 2, candidate=candidate, passed=True, **suite)
        self.request("accept", "lead", "scoped", 2, candidate=candidate, source="confirmed")
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/passing/"))
        self.order(candidate, task="scoped", n=2)

    def test_correction_of_squash_improvement_can_restore_original_after_collection(self):
        self.recover_squash_improvement(validated=False)

    def test_failed_correction_retains_validated_squash_after_collection(self):
        self.recover_squash_improvement(validated=True)

    def recover_squash_improvement(self, *, validated):
        self.open_scoped()
        self.spec["method"] = "squash"
        self.bind(task="scoped")
        first = self.prepare(task="scoped")
        tip = self.repo.get("previews/rate")
        suite = dict(stage="checks", check="suite", reference="score input")
        roles = (("reviewer", "reader"), ("verifier", "judge"))
        for role, actor in roles:
            self.assess(role, actor, 1, task="scoped", candidate=first)
        self.request("validation", "lead", "scoped", 1, candidate=first, passed=True, **suite)
        self.request("improve", "lead", "scoped", 1, candidate=first, source="authorized", finding="rounding")

        def revision(number, grant, mark):
            self.assign("one", number - 1, task="scoped", grant=grant)
            files = {"model.py": "def value(): return 8\n", "screen.py": "print(value())\n", "fixture": mark}
            head = self.repo.set("heads/rate", self.repo.commit(files, [self.repo.initial]))
            merged = self.repo.prepare("main", "rate", "squash")
            target = self.request("preview-change", "one", "scoped", number, grant=grant, source="preview")
            self.request("submit", "one", "scoped", number, grant=grant, source="input", **target)
            return target["candidate"], head, merged

        better, head, preview = revision(2, "better", "9")
        for role, actor in roles:
            self.assess(role, actor, 2, task="scoped", candidate=better)
        self.request("validation", "lead", "scoped", 2, candidate=better, passed=validated, **suite)
        self.request(
            "correct",
            "main",
            "scoped",
            2,
            candidate=better,
            source="scope",
            worker="one",
            grant="correct",
            paths=["fixture"],
            finding="input",
        )
        fixed, _, _ = revision(3, "correct", "10")
        self.repo.git("reflog", "expire", "--expire=now", "--all")
        self.repo.git("gc", "--prune=now", "--quiet")
        pins = {row["candidate"]: set(row["refs"].values()) for row in self.call("status")["passing"]}
        self.assertEqual(pins, {first: {self.child, tip}, better: {head, preview}})
        for commit in (self.child, tip, head, preview):
            self.assertEqual(self.repo.consumer(commit), "7" if commit in (self.child, tip) else "8")
        self.request("validation", "lead", "scoped", 3, candidate=fixed, passed=False, **suite)
        if validated:
            self.request(
                "reassess",
                "main",
                "scoped",
                3,
                candidate=fixed,
                reason="correction failed alone",
                source="fixture",
            )
            self.repo.git("reflog", "expire", "--expire=now", "--all")
            self.repo.git("gc", "--prune=now", "--quiet")
            remaining = {
                row["candidate"]: set(row["refs"].values()) for row in self.call("status")["passing"]
            }
            self.assertEqual(remaining, {better: {head, preview}})
            self.assertEqual(self.repo.consumer(head), "8")
            self.assertEqual(self.repo.consumer(preview), "8")
        number, candidate, branch, result = (
            (2, better, head, preview) if validated else (1, first, self.child, tip)
        )
        restore = dict(candidate=candidate, source="restore validated pair")
        self.request("keep-pass", "lead", "scoped", 3, "restore the retained", **restore)
        self.repo.set("heads/rate", branch)
        self.repo.set("previews/rate", result)
        self.request("keep-pass", "lead", "scoped", 3, **restore)
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/passing/"))
        self.assertFalse(self.call("status")["cleanup_pending"])
        self.order(candidate, task="scoped", n=number)

    def test_failed_squash_improvement_preserves_both_commits_through_git_cleanup(self):
        original, tip, rival, pins = self.improve_preview("squash")
        verdict = self.assess(
            "reviewer", "reader", 2, candidate=rival, scores=dict(overall=9, content=8, custody=9)
        )
        self.assertFalse(verdict["passed"])
        choice = dict(candidate=original, source="rejected revision only")
        self.act("keep-pass", "lead", 2, "restore the retained", **choice)
        self.assertEqual(self.call("status")["passing"][0]["refs"], pins)
        self.repo.git("reflog", "expire", "--expire=now", "--all")
        self.repo.git("gc", "--prune=now", "--quiet")
        self.assertEqual(self.repo.consumer(tip), "7")
        self.assertEqual(self.repo.consumer(self.child), "7")
        for ref, oid in pins.items():
            self.assertEqual(self.repo.git("rev-parse", ref), oid)
        # Only the authorized maintainer changes the working refs.
        self.repo.set("heads/rate", self.child)
        self.repo.set("previews/rate", tip)
        self.assertEqual(self.act("keep-pass", "lead", 2, **choice)["attempt"], 1)
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/passing/"))
        self.assertEqual(self.repo.get("previews/rate"), tip)
        self.order(original)

    def test_accepted_git_improvement_releases_only_the_earlier_pins(self):
        original, tip, rival, pins = self.improve_preview("merge")
        self.assess("reviewer", "reader", 2, candidate=rival)
        self.assertTrue(self.repo.git("for-each-ref", "refs/workflow/passing/"))
        neighbor = self.repo.set("passing/other/head", self.child)
        self.act("accept", "lead", 2, candidate=rival, source="better")
        self.assertEqual(
            self.repo.git("for-each-ref", "--format=%(refname)", "refs/workflow/passing/"),
            "refs/workflow/passing/other/head",
        )
        self.assertEqual(self.repo.get("passing/other/head"), neighbor)
        self.assertEqual(self.repo.consumer(self.repo.get("previews/rate")), "8")
        self.assertFalse(self.call("status")["cleanup_pending"])
        self.order(rival, n=2)

    def test_interrupted_pin_creation_leaves_only_recoverable_private_refs(self):
        self.bind()
        original = self.prepare()
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            self.assess(role, actor, 1, candidate=original)
        args = dict(candidate=original, source="iteration", finding="test key repeat")
        request = dict(self.binding, actor="lead", task="task", attempt=1, args=args)
        code = """
import os,runpy,sys
from pathlib import Path
sys.argv=sys.argv[1:]
scripts=Path(sys.argv[0]).resolve().parent
sys.path.insert(0,str(scripts))
def trace(frame,event,arg):
    if event=="return" and frame.f_code.co_name=="pin" and Path(frame.f_code.co_filename)==scripts/"workcore/git_port.py":
        os._exit(79)
    return trace
sys.settrace(trace)
runpy.run_path(sys.argv[0],run_name="__main__")
"""
        result = subprocess.run(
            [sys.executable, "-B", "-c", code, str(fixture.CLI), "improve", "--coord", str(self.coord)],
            cwd=self.coord,
            input=json.dumps(request).encode(),
            capture_output=True,
        )
        self.assertEqual(result.returncode, 79, result.stderr)
        status = self.call("status")
        self.assertEqual(status["outcomes"][0]["state"], "verified")
        self.assertFalse(status["passing"])
        self.assertEqual(len(status["cleanup_pending"]), 2)
        refs = self.repo.git("for-each-ref", "--format=%(refname)", "refs/workflow/passing/").splitlines()
        self.assertEqual(len(refs), 2)
        self.repo.git("update-ref", refs[0], self.repo.initial)
        cleaned = self.act("cleanup", "main", 0)
        self.assertEqual([item["name"] for item in cleaned["cleanup_pending"]], [refs[0]])
        self.assertEqual(self.repo.git("rev-parse", refs[0]), self.repo.initial)
        self.assertEqual(self.repo.consumer(self.repo.get("previews/rate")), "7")

    def test_retained_approval_still_requires_the_exact_git_preview(self):
        self.bind()
        candidate = self.prepare()
        for role, actor in (("reviewer", "reader"), ("verifier", "judge")):
            self.assess(role, actor, 1, candidate=candidate)
        choice = dict(candidate=candidate, source="recorded")
        self.act("improve", "lead", 1, **choice, finding="cover keyboard input")
        self.assign("one", 1, grant="revision")
        self.act("interrupt", "lead", 2, source="withdraw")
        self.act("stopped", "lead", 2, source="acknowledged")
        self.repo.set("heads/main", self.child)
        self.act("keep-pass", "lead", 2, "stale delivery pair", **choice)
        self.assertNotEqual(self.call("status")["outcomes"][0]["state"], "accepted")

    def test_explicit_landing_order_and_real_consumer(self):
        self.assertEqual(self.request("inspect-delivery", mode="local"), dict(mode="local", actions=[]))
        self.bind()
        candidate = self.prepare()
        self.request("accept", "one", n=1, refusal="wrong decision owner", candidate=candidate, source="self")
        self.request("land", "one", n=1, refusal="acceptance", candidate=candidate, permit="no")
        self.assertEqual(self.repo.consumer(self.repo.get("previews/rate")), "7")
        self.checked(candidate)
        args = self.order(candidate)
        self.request("land", "two", n=1, refusal="maintainer", **args)
        self.request(
            "land", "one", n=1, refusal="wrong landing candidate", **(args | dict(candidate=fixture.OLD))
        )
        self.request(
            "integrate", n=1, refusal="landed verification", candidate=candidate, source="preview only"
        )
        self.assertEqual(self.repo.get("heads/main"), self.repo.initial)
        commit = self.request("land", "one", n=1, **args)["landed"]
        self.assertEqual(self.repo.get("heads/main"), commit)
        self.assertEqual(self.repo.get("receipts/" + candidate), commit)
        self.assertEqual(self.repo.consumer(self.repo.initial), "1")
        self.assertEqual(self.repo.consumer(commit), "7")
        self.request("integrate", n=1, refusal="landed verification", candidate=candidate, source="no check")
        evidence = dict(
            candidate=candidate,
            commit=commit,
            tree=self.repo.git("rev-parse", commit + "^{tree}"),
            boundary="local-git",
            consumer="screen.py",
            cases=self.cases(),
            source="observed output 7",
        )
        for change, reason in [
            (dict(commit=self.child), "wrong landed identity"),
            (dict(tree=self.repo.initial), "wrong landed tree"),
            (dict(consumer="other.py"), "unsupported assurance"),
            (dict(cases={}), "missing fields"),
            (
                dict(cases=self.cases() | dict(content=dict(actual="wrong", reference="observed"))),
                "landed assertion failed",
            ),
            *(
                (dict(boundary=claim), "unsupported assurance")
                for claim in ("build", "coverage", "private", "installed", "registry")
            ),
        ]:
            with self.subTest(change=change):
                self.request("check-landed", "judge", n=1, refusal=reason, **(evidence | change))
        self.assertIsNone(self.call("status")["landings"][0]["results"])
        self.verify(candidate, commit)
        self.assertFalse(self.repo.git("for-each-ref", "refs/heads"))

    def test_sibling_movement_reuses_only_a_proven_independent_result(self):
        self.spec["dependencies"] = ["focus.txt"]
        self.bind()
        candidate = self.prepare()
        self.checked(candidate)
        old = self.order(candidate)
        for index in (1, 2):
            prior = self.repo.get("heads/main")
            new = self.repo.commit(
                {
                    "model.py": "def value(): return 1\n",
                    "screen.py": "print(value())\n",
                    "style.css": str(index),
                },
                [prior],
            )
            self.repo.set("heads/main", new)
            self.assertTrue(self.request("sync-target", n=1, source="sibling")["stale"])
        self.repo.prepare("main", "rate")
        self.request("withdraw-land", n=1, source="refresh", **old)

        def impact():
            return dict(
                base=self.repo.get("heads/main"),
                head=self.repo.get("heads/rate"),
                independent=True,
                criteria={"content": "consumer inputs unchanged", "custody": "same publishing route"},
                evidence="explicit imports, no plugin discovery or dynamic resources",
            )

        self.request(
            "refresh-preview",
            n=1,
            candidate=candidate,
            source="unknown",
            impact=impact() | {"independent": False},
            refusal="unresolved dependency",
        )
        updated = self.request(
            "refresh-preview", n=1, candidate=candidate, source="current dependency audit", impact=impact()
        )
        self.assertNotEqual(updated["candidate"], candidate)
        status = self.call("status")
        self.assertEqual(status["outcomes"][0]["rounds"], 1)
        self.assertEqual(status["verification_usage"]["ordinary"], 1)
        self.request("land", "one", n=1, refusal="wrong landing candidate", **old)
        self.repo.set(
            "heads/main",
            self.repo.commit(
                {
                    "model.py": "def value(): return 1\n",
                    "screen.py": "print(value())\n",
                    "style.css": "2",
                    "focus.txt": "closes",
                },
                [new],
            ),
        )
        self.repo.prepare("main", "rate")
        self.request("sync-target", n=1, source="new dependency")
        self.request(
            "refresh-preview",
            n=1,
            candidate=updated["candidate"],
            source="check",
            impact=impact(),
            refusal="dependency changed",
        )
        self.assertTrue(self.call("status")["outcomes"][0]["blocked"])

    def test_parent_moves_coalesce_and_post_acceptance_refuses_old_preview(self):
        self.bind()
        candidate = self.prepare()
        self.checked(candidate)
        args = self.order(candidate)
        self.open("total")
        self.repo.set(
            "heads/total",
            self.repo.commit(
                {"model.py": "def value(): return 3\n", "screen.py": "print(value())\n"}, [self.repo.initial]
            ),
        )
        sibling = self.spec | dict(change="total", maintainer="two")
        self.bind(sibling, "total")
        other = self.prepare(sibling, "total")
        (old_path,) = self.coord.glob("result-*-" + other + ".txt")
        self.assertEqual(hashlib.sha256(old_path.read_bytes()).hexdigest(), other)
        for i in (1, 2):
            previous = self.repo.get("heads/main")
            revised = self.repo.commit(
                {"model.py": "def value(): return 1\n", "screen.py": f"print(value()+{i})\n"}, [previous]
            )
            self.repo.set("heads/main", revised)
            obs = self.request("sync-target", n=1, source="observed/" + str(i))
            self.assertTrue(obs["stale"])
            self.assertEqual(obs["observed"]["refs/workflow/heads/main"], revised)
        state = self.call("status")
        self.assertEqual((len(state["target_changes"]), len(state["corrections"])), (2, 2))
        self.assertEqual({r["id"]: r["generation"] for r in state["outcomes"]}, {"task": 1, "total": 1})
        self.request("assess", "reader", "total", 1, "invalidated", candidate=other)
        self.request("resolve", task="total", n=1, generation=1, source="refresh both to P2")
        sibling = sibling | dict(maintainer="one")
        self.bind(sibling, "total", 1, "sibling replacement")
        self.assertTrue(old_path.exists())
        latest = self.prepare(sibling, "total", 2)
        self.assertFalse(old_path.exists())
        with closing(sqlite3.connect(self.coord / "workflow.sqlite3")) as db:
            self.assertIsNone(db.execute("SELECT proof FROM snapshot WHERE candidate=?", (other,)).fetchone())
            self.assertIsNone(db.execute("SELECT 1 FROM owned WHERE filename=?", (old_path.name,)).fetchone())
        after = self.call("status")
        self.assertEqual({r["candidate"] for r in after["previews"]}, {candidate, latest})
        self.assertEqual(after["verification_usage"]["ordinary"], 1)
        self.assertEqual(self.repo.consumer(self.repo.get("previews/total")), "5")
        self.assertEqual(state["outcomes"][0]["rounds"], 1)
        self.request("land", "one", n=1, refusal="invalidated", **args)
        self.request("resolve", n=1, generation=1, source="refresh")
        updated = self.spec | {"maintainer": "two"}
        self.bind(updated, n=1, source="replacement")
        fresh = self.prepare(updated, n=2)
        self.assertNotEqual(candidate, fresh)
        self.assertEqual(self.repo.consumer(self.repo.get("previews/rate")), "9")
        self.checked(fresh, n=2)
        refreshed = self.order(fresh, n=2)
        moved = self.repo.commit(
            {"model.py": "def value(): return 1\n", "screen.py": "print(value()+4)\n"}, [revised]
        )
        self.repo.set("heads/main", moved)
        self.request("land", "two", n=2, refusal="stale delivery pair", **refreshed)
        self.assertEqual(self.repo.get("heads/main"), moved)
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/receipts"))
        state = self.call("status")
        self.assertEqual(state["outcomes"][0]["rounds"], 2)
        self.assertEqual(state["outcomes"][0]["blocked"], 1)
        self.assertEqual(len(state["previews"]), 2)
        self.assertEqual({row["candidate"] for row in state["previews"]}, {fresh, latest})
        self.assertTrue(all(row["blocked"] for row in state["outcomes"]), "stale sibling before sync")
        self.assertTrue(self.request("sync-target", n=2, source="observe last movement")["stale"])
        self.assertTrue(all(r["blocked"] for r in self.call("status")["outcomes"]))

    def test_withdraw_and_changed_protection(self):
        plan = self.request("inspect-delivery", spec=self.spec)
        self.repo.rules["methods"] = ["merge"]
        self.repo.rule()
        self.request(
            "bind-change",
            refusal="impact changed",
            spec=self.spec,
            expected=plan["expected"],
            authority="stale",
        )
        self.request("inspect-delivery", refusal="prohibited", spec=self.spec | dict(method="squash"))
        self.bind()
        self.open("other")
        self.request(
            "bind-change",
            task="other",
            refusal="UNIQUE",
            spec=self.spec,
            expected=self.request("inspect-delivery", task="other", spec=self.spec)["expected"],
            authority="duplicate",
        )
        candidate = self.prepare()
        self.checked(candidate)
        args = self.order(candidate)
        self.request("withdraw-land", n=1, **args, source="withdrawn")
        self.request("land", "one", n=1, refusal="invalidated", **args)
        self.request("authorize-land", n=1, refusal="invalidated", source="new", **args)
        self.assertEqual(self.repo.get("heads/main"), self.repo.initial)
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/receipts"))
        self.request("resolve", n=1, generation=1, source="authorized rework")
        updated = self.spec | dict(maintainer="two")
        self.bind(updated, n=1, source="fresh authority")
        fresh = self.prepare(updated, n=2)
        self.checked(fresh, n=2)
        self.request(
            "authorize-land", n=2, refusal="UNIQUE", candidate=fresh, permit=args["permit"], source="reuse"
        )
        order = self.order(fresh, n=2)
        self.request("land", "two", n=2, refusal="wrong landing candidate", **args)
        current = self.request("land", "two", n=2, **order)
        self.verify(fresh, current["landed"], n=2)
        rounds = {o["id"]: o["rounds"] for o in self.call("status")["outcomes"]}
        self.assertEqual(rounds, {"other": 0, "task": 2})

    def nested(self):
        request = self.ordered()
        for task, target, basis in (("screen", "rate", self.child), ("parallel", "main", self.repo.initial)):
            self.open(task)
            spec = self.spec | dict(change=task, target=target, maintainer="two", consumer=task + ".py")
            child = self.repo.commit(
                {"model.py": "def value(): return 7\n", "screen.py": "print(value()*2)\n"}, [basis]
            )
            self.repo.set("heads/" + task, child)
            self.bind(spec, task)
            self.checked(self.prepare(spec, task), task)
        before = self.call("status")
        self.assertTrue(all(r["state"] == "accepted" and not r["blocked"] for r in before["outcomes"]))
        return request

    def test_nested_target_propagates_without_manual_dependency_or_second_sync(self):
        request = self.nested()
        moved = self.repo.commit(
            {"model.py": "def value(): return 10\n", "screen.py": "print(value())\n"}, [self.child]
        )
        self.repo.set("heads/rate", moved)
        self.call("land", request, "stale delivery pair")
        state = self.call("status")
        self.assertEqual(
            {r["id"]: r["blocked"] for r in state["outcomes"]},
            {"task": 1, "screen": 1, "parallel": 0},
            "nested target escaped invalidation",
        )
        self.assertTrue(all(r["rounds"] == 1 for r in state["outcomes"]))
        self.assertEqual(self.repo.get("heads/main"), self.repo.initial)
        self.assertEqual(len(state["previews"]), 3)
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/receipts"))

    def test_repository_rules_apply_across_targets(self):
        request = self.nested()
        rule = self.repo.blob(json.dumps(self.repo.rules | dict(methods=["merge"])))
        self.repo.set("rules", rule)
        self.call("land", request, "stale delivery pair")
        state = self.call("status")
        self.assertEqual(
            {r["id"]: r["blocked"] for r in state["outcomes"]},
            {"task": 1, "screen": 1, "parallel": 1},
            "cross-target rules not applied",
        )
        self.assertTrue(all(r["rounds"] == 1 for r in state["outcomes"]))

    def test_current_parent_synchronization_checks_nested_inputs(self):
        self.nested()
        self.repo.set("previews/screen", self.repo.initial)
        self.assertFalse(self.request("sync-target", n=1, source="sampled all refs")["stale"])
        state = self.call("status")
        self.assertEqual(
            {r["id"]: r["blocked"] for r in state["outcomes"]},
            {"task": 0, "screen": 1, "parallel": 0},
            "changed nested preview remains usable",
        )
        self.assertTrue(all(r["rounds"] == 1 for r in state["outcomes"]))

    def test_nested_sync_tracks_the_landed_receipt_before_rechecking_the_tip(self):
        request = self.nested()
        candidate = request["args"]["candidate"]
        self.landing_process("after", request)
        commit = self.repo.get("receipts/" + candidate)
        self.assertFalse(self.request("sync-target", task="screen", n=1, source="nested check")["stale"])
        state = self.call("status")
        self.assertTrue(state["landings"][0]["observed"], "lost sibling receipt")
        self.assertEqual(
            {r["id"]: r["blocked"] for r in state["outcomes"]},
            {"task": 0, "screen": 0, "parallel": 1},
            "landed tip considered stale",
        )
        latest = self.repo.set("heads/main", self.repo.commit({"new": "next"}, [commit]))
        for _ in range(2):
            self.assertFalse(self.request("sync-target", task="screen", n=1, source="next")["stale"])
        state = self.call("status")
        self.assertEqual(
            {r["id"]: r["blocked"] for r in state["outcomes"]},
            {"task": 1, "screen": 0, "parallel": 1},
            "unverified landing left open",
        )
        self.assertEqual((len(state["target_changes"]), len(state["corrections"])), (2, 2))
        self.assertEqual(self.repo.get("receipts/" + candidate), commit)
        self.assertEqual(self.repo.get("heads/main"), latest)
        self.call("land", request, "invalidated")

    def test_squash_leaves_old_target_and_requires_retargeted_sibling(self):
        parent = self.spec | dict(method="squash")
        self.bind(parent)
        pc = self.prepare(parent)
        self.checked(pc)
        permit = self.order(pc)
        survivors = {}
        for i, task in enumerate(("screen", "report"), 1):
            self.open(task)
            spec = self.spec | dict(change=task, target="rate", maintainer="two", consumer=task + ".py")
            child = self.repo.commit(
                {"model.py": "def value(): return 7\n", "screen.py": f"print(value()*{i + 1})\n"},
                [self.child],
            )
            self.repo.set("heads/" + task, child)
            self.bind(spec, task)
            cand = self.prepare(spec, task)
            self.checked(cand, task)
            survivors[task] = self.order(cand, task)
        landed = self.request("land", "one", n=1, **permit)["landed"]
        self.assertEqual(self.repo.get("heads/rate"), self.child)
        self.assertEqual(self.repo.get("superseded/rate"), landed)
        self.assertEqual(self.repo.git("show", "-s", "--format=%P", landed), self.repo.initial)
        self.assertEqual(self.repo.consumer(landed), "7")
        self.verify(pc, landed)
        for task, args in survivors.items():
            self.request("land", "two", task, 1, "invalidated", **args)
            self.request("resolve", task=task, n=1, generation=1, source="move to parent")
            self.request(
                "inspect-delivery",
                task=task,
                n=1,
                refusal="superseded target",
                spec=self.spec | dict(change=task, target="rate"),
            )
        spec = self.spec | dict(change="screen", target="main", maintainer="one")
        self.request("inspect-delivery", "one", "screen", 1, "controller required", spec=spec)
        self.bind(spec, "screen", 1, "retarget and replace")
        candidate = self.prepare(spec, "screen", 2)
        self.request("land", "one", "screen", 2, "wrong landing candidate", **survivors["screen"])
        self.checked(candidate, "screen", 2)
        fresh = self.order(candidate, "screen", 2)
        result = self.request("land", "one", "screen", 2, **fresh)
        joined = self.repo.get("heads/main")
        self.assertEqual(result["landed"], joined)
        self.assertEqual(
            self.repo.git("show", "-s", "--format=%P", joined).split(),
            [landed, self.repo.get("heads/screen")],
        )
        self.assertEqual(self.repo.consumer(joined), "14")
        other_only = self.repo.commit(
            {"model.py": "def value(): return 1\n", "screen.py": "print(value()*2)\n"}, [self.repo.initial]
        )
        self.assertEqual(self.repo.consumer(other_only), "2")
        self.verify(candidate, joined, "screen", 2)
        self.assertEqual(self.repo.get("heads/rate"), self.child)
        state = self.call("status")
        history = next(r for r in state["outcomes"] if r["id"] == "task")
        self.assertEqual(
            (history["state"], history["rounds"], history["blocked"]),
            ("integrated", 1, 0),
            "superseded history reopened",
        )
        self.assertEqual(len(state["landings"]), 3)
        self.assertNotIn(survivors["screen"]["candidate"], {r["candidate"] for r in state["landings"]})
        self.assertEqual(sum(bool(r["observed"]) for r in state["landings"]), 2)
        self.assertEqual(next(r["rounds"] for r in state["outcomes"] if r["id"] == "screen"), 2)

    def landing_process(self, point, request, compete=None, expected=2, *, publication="integrate"):
        # Interrupt the unmodified CLI on the actual call to Git or its successful return.
        program = """import sys,runpy,time,os
from pathlib import Path
point=sys.argv[1]
sys.argv=sys.argv[2:]
scripts=Path(sys.argv[0]).parent
sys.path.insert(0,str(scripts))
def trace(frame,event,result):
    if point=='disposing' and event=='call' and frame.f_code.co_name=='finish_writes' and Path(frame.f_code.co_filename)==scripts/'workcore/retirement.py':
        os._exit(79)
    if frame.f_code.co_name=='git' and Path(frame.f_code.co_filename)==scripts/'workcore/git_port.py' and frame.f_locals.get('args',())[:1]==('update-ref',):
        if point=='after' and event=='return' and result is not None:
            os._exit(79)
        if point=='before' and event=='call':
            Path('ready').write_text('guard already checked')
            timeout=time.monotonic()+45
            while not Path('release').exists():
                if time.monotonic()>timeout:raise TimeoutError()
                time.sleep(0.02)
    before_lock=point=='publication' and frame.f_code.co_name=='require_tip' and Path(frame.f_code.co_filename)==scripts/'workcore/landing.py'
    if point=='locked' and event=='line' and Path(frame.f_code.co_filename)==scripts/'workcore/runtime.py' and 'db' in frame.f_locals and not hasattr(at_commit,'installed'):
        frame.f_locals['db'].set_trace_callback(at_commit)
        at_commit.installed=True
    if event=='return' and before_lock and not Path('ready').exists():
        Path('ready').write_text('landed verification checked')
        timeout=time.monotonic()+45
        while not Path('release').exists():
            if time.monotonic()>timeout:raise TimeoutError()
            time.sleep(0.02)
    return trace
def at_commit(sql):
    if sql=='COMMIT' and not Path('ready').exists():
        Path('ready').write_text('SQLite is about to commit')
        timeout=time.monotonic()+45
        while not Path('release').exists():
            if time.monotonic()>timeout:os._exit(78)
            time.sleep(0.02)
sys.settrace(trace)
runpy.run_path(sys.argv[0],run_name='__main__')
"""
        with subprocess.Popen(
            [
                sys.executable,
                "-B",
                "-c",
                program,
                point,
                str(fixture.CLI),
                publication if point in ("publication", "locked", "disposing") else "land",
                "--coord",
                str(self.coord),
            ],
            cwd=self.coord,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as p:
            try:
                assert p.stdin is not None
                p.stdin.write(json.dumps(request).encode())
                p.stdin.close()
                if point in ("before", "publication", "locked"):
                    import time

                    deadline = time.monotonic() + 50
                    while not (self.coord / "ready").exists() and p.poll() is None:
                        if time.monotonic() > deadline:
                            self.fail("no execution barrier")
                        time.sleep(0.02)
                    self.assertTrue((self.coord / "ready").is_file())
                    if compete:
                        compete()
                    else:
                        self.repo.set(
                            "heads/main", self.repo.commit({"late": "another change"}, [self.repo.initial])
                        )
                    (self.coord / "release").write_text("go")
                p.wait(timeout=60)
                assert p.stderr is not None and p.stdout is not None
                out, err = p.stdout.read(), p.stderr.read()
                self.assertEqual(
                    p.returncode, 79 if point in ("after", "disposing") else expected, (out, err)
                )
                return out
            finally:
                if p.poll() is None:
                    p.kill()

    def test_atomic_race_after_validation(self):
        self.bind()
        candidate = self.prepare()
        self.checked(candidate)
        args = self.order(candidate)
        request = dict(self.binding, actor="one", task="task", attempt=1, operation="land.1", args=args)
        output = self.landing_process("before", request)
        self.assertIn("stale delivery pair", json.loads(output)["refused"])
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/receipts"))
        self.assertEqual(self.repo.git("show", "refs/workflow/heads/main:late"), "another change")
        self.assertEqual(self.call("status")["outcomes"][0]["blocked"], 1)

    def test_git_effect_survives_interrupted_database_commit(self):
        self.bind()
        candidate = self.prepare()
        self.checked(candidate)
        args = self.order(candidate)
        request = dict(self.binding, actor="one", task="task", attempt=1, operation="land.1", args=args)
        self.assertEqual(self.landing_process("after", request), b"")
        before = self.repo.git("for-each-ref", "refs/workflow")
        commit = self.repo.get("receipts/" + candidate)
        self.assertEqual(self.repo.get("heads/main"), commit)
        self.assertFalse(self.call("status")["landings"][0]["observed"])
        self.request("hold", n=1, hold="freeze", source="pause")
        self.call("land", request, "held")
        self.request("sync-target", n=1, refusal="held", source="monitor")
        self.request("withdraw-land", n=1, refusal="already executed", source="unknown", **args)
        observed = self.request("observe-landing", n=1, candidate=candidate, source="readback")
        self.assertEqual(observed["landed"], commit)
        self.assertEqual(self.call("status")["outcomes"][0]["hold"], "freeze")
        self.request("resume", n=1, hold="freeze", source="author")
        self.assertEqual(self.request("sync-target", n=1, source="monitor"), {"stale": False})
        self.assertEqual(self.call("land", request), observed)
        self.assertEqual(self.call("land", request), dict(replayed="land.1", receipt=observed))
        self.assertEqual(self.repo.git("for-each-ref", "refs/workflow"), before)
        self.assertEqual(len(self.call("status")["landings"]), 1)
        self.assertEqual(self.repo.consumer(commit), "7")
        self.verify(candidate, commit)

    def test_required_signatures_on_actual_child_and_preview(self):
        key = self.coord / "fixture-signer"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "fixture@example.invalid", "-f", str(key)],
            check=True,
            env=self.repo.env,
            cwd=self.coord,
            capture_output=True,
        )
        allowed = self.repo.repo / "allowed_signers"
        allowed.write_bytes(b"fixture@example.invalid " + key.with_suffix(".pub").read_bytes())
        self.repo.rules["signers"] = hashlib.sha256(allowed.read_bytes()).hexdigest()
        self.repo.rule()
        self.bind()
        self.assign("one", 0)
        self.repo.prepare("main", "rate")
        self.request(
            "preview-change", "one", n=1, grant="task/one", source="unsigned", refusal="Git operation refused"
        )

        def signed(tree, parents):
            return self.repo.git(
                "-c",
                "gpg.format=ssh",
                "-c",
                "user.signingkey=" + str(key),
                "commit-tree",
                "-S",
                tree,
                *[v for p in parents for v in ("-p", p)],
                "-m",
                "scoped signature",
            )

        tree = self.repo.git("rev-parse", self.child + "^{tree}")
        child = self.repo.set("heads/rate", signed(tree, [self.repo.initial]))
        self.repo.prepare("main", "rate")
        self.request(
            "preview-change",
            "one",
            n=1,
            grant="task/one",
            source="one signature",
            refusal="Git operation refused",
        )
        wrong = signed(tree, [child, self.repo.initial])
        self.repo.set("previews/rate", wrong)
        self.request(
            "preview-change", "one", n=1, grant="task/one", source="reversed", refusal="wrong preview parents"
        )
        commit = self.repo.set("previews/rate", signed(tree, [self.repo.initial, child]))
        preview = self.request("preview-change", "one", n=1, grant="task/one", source="signed")
        self.request("submit", "one", n=1, grant="task/one", source="delivery", **preview)
        candidate = preview["candidate"]
        self.checked(candidate)
        order = self.order(candidate)
        original = allowed.read_bytes()
        allowed.write_bytes(b"")
        self.request("land", "one", n=1, refusal="signer policy changed", **order)
        self.assertEqual(self.repo.get("heads/main"), self.repo.initial)
        allowed.write_bytes(original)
        self.assertEqual(self.request("land", "one", n=1, **order)["landed"], commit)
        self.assertEqual(self.repo.consumer(commit), "7")
        self.verify(candidate, commit)

    def ordered(self):
        self.bind()
        candidate = self.prepare()
        self.checked(candidate)
        args = self.order(candidate)
        return dict(self.binding, actor="one", task="task", attempt=1, operation="land.race", args=args)

    def test_direct_retry_recovers_before_later_motion(self):
        request = self.ordered()
        candidate = request["args"]["candidate"]
        self.landing_process("after", request)
        commit = self.repo.get("receipts/" + candidate)
        latest = self.repo.set("heads/main", self.repo.commit({"next": "new"}, [commit]))
        self.assertFalse(self.call("status")["landings"][0]["observed"])
        self.call("land", request, "landed target changed")
        state = self.call("status")
        self.assertTrue(state["landings"][0]["observed"], "lost historical effect")
        self.assertEqual(state["outcomes"][0]["blocked"], 1)
        self.assertEqual(self.repo.get("heads/main"), latest)
        self.assertEqual(self.repo.get("receipts/" + candidate), commit)

        self.request("resolve", n=1, generation=1, source="new change on the moved parent")
        self.repo.set("heads/rate", self.repo.commit({"next": "corrected"}, [latest]))
        replacement = self.spec | dict(maintainer="two")
        self.bind(replacement, n=1, source="replacement at current tip")
        updated = self.prepare(replacement, n=2)
        self.assertEqual(self.repo.get("receipts/" + candidate), commit)
        preview = self.repo.get("previews/rate")
        status = self.call("status")
        self.assertEqual([item["candidate"] for item in status["previews"]], [updated])
        self.assertTrue(
            any(item["candidate"] == candidate and item["observed"] for item in status["landings"])
        )
        self.checked(updated, n=2)
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/receipts/" + candidate))
        self.assertEqual(self.repo.get("previews/rate"), preview)

    def integration_request(self):
        request = self.ordered()
        candidate = request["args"]["candidate"]
        commit = self.call("land", request)["landed"]
        self.assertEqual(self.repo.consumer(commit), "7")
        self.request(
            "check-landed",
            "judge",
            n=1,
            candidate=candidate,
            commit=commit,
            tree=self.repo.git("rev-parse", commit + "^{tree}"),
            boundary="local-git",
            consumer="screen.py",
            cases=self.cases(),
            source="actual",
        )
        return dict(
            self.binding,
            actor="main",
            task="task",
            attempt=1,
            operation="publish.1",
            args=dict(candidate=candidate, source="integration under changing parent"),
        )

    def retirement_request(self):
        request = self.integration_request()
        self.assertEqual(self.call("integrate", request)["state"], "integrated")
        candidate = request["args"]["candidate"]
        return request | dict(operation="retire.1", args=dict(candidate=candidate, source="custody retained"))

    def test_preview_reservation_survives_interrupted_release(self):
        self.open("waiting")
        request = self.retirement_request()
        self.landing_process("disposing", request, publication="retire")
        ref = "refs/workflow/previews/rate"
        self.assertIn(ref, [r.get("name") for r in self.call("status")["cleanup_pending"]])
        self.request("inspect-delivery", task="waiting", refusal="preview cleanup pending", spec=self.spec)
        self.request("cleanup")
        self.assertFalse(self.repo.git("for-each-ref", ref))
        self.bind(task="waiting")

    def test_retirement_rechecks_the_target_before_publishing(self):
        request = self.retirement_request()
        original = self.repo.get("heads/main")
        latest = self.repo.commit({"next": "moved"}, [original])
        output = self.landing_process(
            "publication", request, lambda: self.repo.set("heads/main", latest), publication="retire"
        )
        self.assertIn("landed target changed", json.loads(output)["refused"])
        state = self.call("status")
        task = state["outcomes"][0]
        self.assertEqual((task["state"], task["blocked"], task["rounds"]), ("integrated", 1, 1))
        self.assertEqual(self.repo.get("heads/main"), latest)
        self.assertEqual(self.repo.get("receipts/" + task["candidate"]), original)
        self.assertNotIn("retire.1", {row["id"] for row in state["effects"]})

    def test_retirement_protects_current_proof_until_commit(self):
        request = self.retirement_request()
        old = self.repo.get("heads/main")
        latest = self.repo.commit({"next": "competing"}, [old])

        def compete():
            with self.assertRaises(subprocess.CalledProcessError) as caught:
                self.repo.git(
                    "-c", "core.filesRefLockTimeout=0", "update-ref", "refs/workflow/heads/main", latest, old
                )
            self.assertIn(b"lock", caught.exception.stderr.lower())

        output = self.landing_process("locked", request, compete, expected=0, publication="retire")
        self.assertEqual(json.loads(output)["state"], "retired")
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/receipts", "refs/workflow/previews"))
        self.assertEqual(self.repo.get("heads/main"), old)
        self.repo.set("heads/main", latest)
        self.call("retire", request, "retired")
        view = self.call("catch-up", dict(self.binding, actor="main", args={}))
        self.assertEqual(view["progress"]["demonstrated"], 0)
        self.assertFalse(view["outcomes"])
        self.assertEqual(self.repo.get("heads/main"), latest)

    def test_integration_rechecks_the_landed_target_under_lock(self):
        request = self.integration_request()
        old = self.repo.get("heads/main")
        latest = self.repo.commit({"next": "moved"}, [old])
        output = self.landing_process("publication", request, lambda: self.repo.set("heads/main", latest))
        self.assertIn("landed target changed", json.loads(output)["refused"])
        state = self.call("status")
        self.assertEqual(state["outcomes"][0]["blocked"], 1)
        self.assertNotEqual(state["outcomes"][0]["state"], "integrated")
        self.assertEqual(self.repo.get("heads/main"), latest)

    def test_publication_owns_git_references_until_sqlite_commit(self):
        request = self.integration_request()
        old = self.repo.get("heads/main")
        latest = self.repo.commit({"next": "competing"}, [old])

        def compete():
            with self.assertRaises(subprocess.CalledProcessError) as caught:
                self.repo.git(
                    "-c", "core.filesRefLockTimeout=0", "update-ref", "refs/workflow/heads/main", latest, old
                )
            self.assertIn(b"lock", caught.exception.stderr.lower())

        output = self.landing_process("locked", request, compete, expected=0)
        self.assertEqual(json.loads(output)["state"], "integrated")
        self.assertEqual(self.repo.get("heads/main"), old)
        self.repo.set("heads/main", latest)
        self.assertTrue(self.request("sync-target", n=1, source="subsequent movement")["stale"])
        self.assertTrue(self.call("status")["outcomes"][0]["blocked"])

    def test_sync_recovers_response_before_later_revision(self):
        request = self.ordered()
        candidate = request["args"]["candidate"]
        self.landing_process("after", request)
        commit = self.repo.get("receipts/" + candidate)
        latest = self.repo.set("heads/main", self.repo.commit({"next": "new"}, [commit]))
        self.open("next")
        self.repo.set("heads/next", self.repo.commit({"next": "newer"}, [latest]))
        other = self.spec | dict(change="next", maintainer="two")
        self.bind(other, "next")
        fresh = self.prepare(other, "next")
        self.assertTrue(self.request("sync-target", n=1, source="recovered after another change")["stale"])
        state = self.call("status")
        self.assertEqual(state["landings"][0]["observed"], "recovered after another change")
        self.assertEqual({r["id"]: r["blocked"] for r in state["outcomes"]}, {"task": 1, "next": 0})
        self.assertEqual(
            self.request("observe-landing", n=1, candidate=candidate, source="confirm")["landed"], commit
        )
        self.assertEqual(self.repo.get("heads/main"), latest)
        self.call("land", request, "invalidated")
        self.request("integrate", n=1, refusal="invalidated", candidate=candidate, source="stale")
        self.checked(fresh, "next")
        self.assertEqual(self.repo.get("receipts/" + candidate), commit)

    def test_sync_recovers_response_at_current_revision(self):
        request = self.ordered()
        candidate = request["args"]["candidate"]
        self.landing_process("after", request)
        commit = self.repo.get("receipts/" + candidate)
        self.assertFalse(self.request("sync-target", n=1, source="same tip")["stale"])
        self.assertEqual(self.call("status")["landings"][0]["observed"], "same tip")
        self.assertEqual(self.repo.consumer(commit), "7")
        self.verify(candidate, commit)

    def changed_before_commit(self, ref, value):
        request = self.ordered()

        def compete():
            self.repo.set(ref, value)

        output = self.landing_process("before", request, compete)
        self.assertIn("refused", json.loads(output))
        self.assertEqual(self.repo.get(ref), value)
        self.assertEqual(self.repo.get("heads/main"), self.repo.initial)
        self.assertFalse(self.repo.git("for-each-ref", "refs/workflow/receipts"))
        self.assertEqual(self.call("status")["outcomes"][0]["blocked"], 1)

    def test_supersession_after_validation_unchanged_parent_tip(self):
        self.changed_before_commit("superseded/main", self.child)

    def test_change_after_validation(self):
        self.changed_before_commit("heads/rate", self.repo.initial)

    def test_artifact_after_validation(self):
        self.changed_before_commit("previews/rate", self.repo.initial)

    def test_rules_after_validation(self):
        rule = self.repo.blob(json.dumps(self.repo.rules | dict(methods=["merge"])))
        self.changed_before_commit("rules", rule)

    def test_authority_and_effect_serialize(self):
        request = self.ordered()
        with subprocess.Popen(
            [sys.executable, "-B", str(fixture.CLI), "withdraw-land", "--coord", str(self.coord)],
            cwd=self.coord,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as revoke:

            def compete():
                assert revoke.stdin is not None
                withdrawal = dict(
                    self.binding,
                    actor="main",
                    task="task",
                    attempt=1,
                    args=dict(request["args"], source="concurrent revocation"),
                )
                revoke.stdin.write(json.dumps(withdrawal).encode())
                revoke.stdin.close()
                import time

                time.sleep(0.4)
                self.assertIsNone(revoke.poll())

            try:
                landed = json.loads(self.landing_process("before", request, compete, expected=0))
                self.assertEqual(self.repo.get("heads/main"), landed["landed"])
                revoke.wait(timeout=15)
                assert revoke.stdout is not None
                self.assertEqual(revoke.returncode, 2)
                self.assertIn("already executed", json.loads(revoke.stdout.read())["refused"])
                self.assertIsNone(self.call("status")["landings"][0]["withdrawn"])
            finally:
                if revoke.poll() is None:
                    revoke.kill()

    def test_existing_protection_vetoes_atomic_transaction(self):
        hook = self.repo.repo / "hooks/reference-transaction"
        before = hook.read_bytes()
        request = self.ordered()
        refs = self.repo.git("for-each-ref", "refs/workflow")
        self.call("land", request, "fixture protection refused")
        self.assertEqual(self.repo.git("for-each-ref", "refs/workflow"), refs)
        self.assertEqual(hook.read_bytes(), before)
        self.assertIsNone(self.call("status")["landings"][0]["observed"])
