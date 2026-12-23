# Requests

The caller supplies observations from the named owners. Share only
authorized, redacted evidence. A refusal leaves the owner in control.

## Compare alternatives

```json
{
  "question": "Does a lost response require another incident store?",
  "owner": "design", "scope": "terminal receipts",
  "consulted": {"runtime": "reply/1", "reporter": "reply/2"},
  "sources": ["decision/42"],
  "existing": "The independent reader recovered the original receipt.",
  "options": {"retain": "One receipt to reconcile", "split": "Reconcile two writes"},
  "recommendation": "retain", "decision": "tradeoff",
  "new_burden": false, "gap": null,
  "thread": {"substantial": true, "grant": "approval/1", "related": "issue-42",
             "handoff": null, "acceptance": null, "pending": []}
}
```

Use `fact` for a checkable question, `tradeoff` for a choice or `proposal`
for a possible principle. A new operating burden needs an observed `gap`
and an author decision. A related authorized conversation returns `reuse`.
This output never creates, contacts or archives a conversation.

## Compare mechanisms

```json
{
  "issue": "response", "owner": "runtime", "symptom": "No terminal response",
  "commission": {"role": "coordinator", "scope": "disposable caller",
                 "source": "request/1", "escalate": "main"},
  "limit": 2,
  "hypotheses": {
    "coupled": {"mechanism": "Reporter prevented submission", "test": "empty", "control": "saved"},
    "reply": {"mechanism": "Acknowledgement dropped after submission", "test": "saved without acknowledgement", "control": "saved"}
  },
  "observations": [
    {"number": 1, "investigator": "one", "test": null, "control": null,
     "source": "receipt/1", "strategy": null}
  ],
  "regression": null
}
```

This remains provisional with one observation left. Set `commission` to
`null` for ordinary investigation. Record distinct observation sources,
including inconclusive attempts. A matching test and control across competing
mechanisms cannot identify a cause. After repeated failed attempts obtain
an independent strategy check and cite it before continuing. Keep the
remaining limit across investigator changes. For an authorized correction
supply `regression` with `correction`, `authorization`, `before`, `after`,
`expected`, the `unchanged` control and a distinct result `source`.
Independently verify the recorded behavior and limits before relying on it.

## Explain a transition

```json
{
  "question": "Did the change land?",
  "symptom": "The caller received no reply.",
  "boundary": "One local ref transaction",
  "steps": [{"action": "Land", "state": "Receipt committed"},
            {"action": "Lose reply", "state": "Outcome unknown to caller"},
            {"action": "Observe", "state": "Receipt recovered"}],
  "assumptions": ["Independent receipt read is available"],
  "unproved": ["Hosted provider enforcement"],
  "details": "One operation, one durable receipt",
  "evidence": ["trace/1", "caller/1"]
}
```

The result's `html` field contains a self-contained transition trace.
Place it in the approved output directory. Verify the trace against the
actual model and caller records before distribution.
