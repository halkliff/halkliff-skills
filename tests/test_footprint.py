"""Measure quiescent storage after completing the same workload repeatedly."""

from contextlib import closing
import os
import sqlite3
import sys

from test_workflow import Caller, CANDIDATE, CLI, PROBE, READINESS, responsibilities


def allocated(path):
    if os.name == "nt":
        import ctypes

        size = ctypes.windll.kernel32.GetCompressedFileSizeW(str(path), None)
        return size if size >= 0 else None
    return path.stat().st_blocks * 512


class Footprint(Caller):
    def test_quiescent_bytes_do_not_grow_with_closed_work(self):
        self.start()
        self.enroll("reader", "review")
        self.enroll("judge", "verify")
        sys.path.insert(0, str(CLI.parent))
        try:
            from workcore.runtime import execute
            from workcore.custody import protected_root
        finally:
            sys.path.pop(0)
        results = {}
        with protected_root(str(self.coord)):
            for cycle in range(100):

                def act(action, actor, attempt=1, **args):
                    request = dict(
                        self.binding,
                        cycle=cycle,
                        task="task",
                        actor=actor,
                        attempt=attempt,
                        args=args,
                        operation=f"step.{cycle}.{action}.{actor}",
                    )
                    return execute(str(self.coord), action, request)

                if cycle:
                    act(
                        "open",
                        "main",
                        0,
                        owner="lead",
                        criteria={"content": "matches", "custody": "contained"},
                        responsibilities=responsibilities(["content", "custody"]),
                        cycle=cycle,
                        authority="distinct accepted workload",
                    )
                act(
                    "assign",
                    "lead",
                    0,
                    grant="same-label",
                    worker="one",
                    resource="owned",
                    mode="native",
                    observation=self.observation("one", "code"),
                    memory=0,
                )
                act("scratch", "lead", lifetime="review")
                act(
                    "submit",
                    "one",
                    source="worker",
                    readiness=READINESS,
                    candidate=CANDIDATE,
                    grant="same-label",
                    payload="replacement",
                )
                started = act("begin-assessment", "judge", candidate=CANDIDATE, probe=PROBE)
                for actor, role in [("reader", "reviewer"), ("judge", "verifier")]:
                    act(
                        "assess",
                        actor,
                        role=role,
                        **({"examination": started["examination"]} if role == "verifier" else {}),
                        candidate=CANDIDATE,
                        objections=[],
                        cases={
                            "content": {"actual": "matches", "reference": "worked"},
                            "custody": {"actual": "contained", "reference": "owned"},
                        },
                        scores={"content": 9, "custody": 9, "overall": 9},
                    )
                for action, actor in [("accept", "lead"), ("integrate", "main"), ("retire", "main")]:
                    act(action, actor, candidate=CANDIDATE, source="verified")
                dbfile = self.coord / "workflow.sqlite3"
                with closing(sqlite3.connect(dbfile)) as db:
                    for table in (
                        "outcome",
                        "owned",
                        "pending_write",
                        "pending_ref",
                        "pending_removal",
                        "attempt",
                        "effect",
                        "refusal",
                        "assessment",
                        "evidence",
                        "decision",
                        "failure_summary",
                        "verification",
                        "clearance",
                    ):
                        self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0, table)
                self.assertEqual(set(self.coord.iterdir()), {dbfile, self.personal})
                if cycle in (0, 9, 99):
                    results[cycle + 1] = (dbfile.stat().st_size, allocated(dbfile))
        print("Closed workloads, logical and allocated bytes", results)
        self.assertEqual(len({entry[0] for entry in results.values()}), 1)
        self.act("open", "main", 0, "expired open", owner="lead", criteria={"x": "x"}, authority="expired")
