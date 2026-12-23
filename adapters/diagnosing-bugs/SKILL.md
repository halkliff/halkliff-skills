---
name: diagnosing-bugs
description: Investigate a difficult failure or regression within a stated scope. Use when explicitly requested or deliberately commissioned by an authorized owner.
---

# Diagnose a failure

A diagnosis request allows investigation. Confirm separate authority for
fixes, installations, permanent instrumentation, external actions, history
changes and publication. Follow the repository's glossary and applicable
decisions. Preserve user changes. Redact secrets before sharing commands,
traces, headers or artifacts. Use existing credentials only within the
approved environment and scope.

## Set the boundary

Ordinary debugging stays with the worker. For a specialist assignment,
record the author, coordinator or orchestrator who commissioned it, issue
owner, investigator, permitted resources, remaining experiments and time,
stop conditions and escalation route. Check holds before each observation.
Replacement, a new hypothesis or a different strategy consumes the same
allowance. Keep negative and inconclusive results. A repeated failure or
coordinator request calls for an independent strategy check. Stop on an
exhausted limit or missing guarantee and report the smallest unresolved gap.

## Test a mechanism

1. Separate the observed symptom from a possible cause. Before reproduction,
   offer provisional explanations. For each, predict what changes under a
   specific test and what stays fixed in a control. Include an alternative
   capable of explaining the same symptom. Give the cheapest discriminating
   check first. Use the design workflow's `diagnose` operation for an
   optional consistency check.
2. Work through the real boundary. Start with a focused test, local CLI,
   authorized service call, browser interaction or captured input. Minimize
   unrelated input without changing the failure. For an intermittent bug,
   keep seeds, attempts, environment and timing. Preserve both passing and
   failing observations. A quiet run alone settles no cause.
3. Change one relevant factor. Check the primary failure, the reporter,
   cancellation and the completeness of the evidence independently. Preserve
   both errors on the same attempt. A truncated reporter establishes only
   its observed records. Call a cause supported only where the observation
   distinguishes it from alternatives. Explain what could still disprove it.
   Without that evidence, hand off a provisional result and the next check.
4. If correction is authorized, show the regression failing before the
   change and passing afterward through the same consumer. Check an
   unaffected control, realistic variants and the integrated revision.
   Separate the confirmed mechanism, proposed correction and verified result.
5. Remove owned temporary probes when authority, custody and recovery
   permit. Retain relevant evidence and report remaining work or cleanup
   holds to the named owner. Do not infer a production result from a
   simulation.

Request `benchmark-checklist`, `unslop` or `no-prose` only on an explicit
author request for that skill. Relay the exact request when delegating.
