---
name: no-prose
description: Explicit-only audit of agent instructions. Propose checks, formal invariants or a controlled comparison before changing prose.
---

# Audit agent instructions

Run only when the user explicitly requests no-prose, including a bounded assignment relaying that request. A general review, a formal verification task or a request for concise writing does not trigger this skill.

The first pass is read-only. Return a proposal in chat. Do not edit, run trials, start verification, delegate new work, schedule tasks, publish or remove anything. Stay inside the named scope or the current repository. Use only supplied or explicitly scoped session records. Never infer permission to inspect private transcripts.

## Trace each rule

1. Identify the target role, task and failure the instruction should prevent. Read applicable guidance and its callers. Separate commands from rationale, examples and public contracts.
2. Cite each claim by file and line. Find the existing owner and evidence of enforcement. Check whether the relevant path actually runs the check, what can bypass it and how failure is surfaced.
3. Keep judgment, authority, stop conditions, exceptions and essential context visible. For mechanical rules, propose the smallest existing type, interface, lint, test or runtime guard that can enforce the rule. Flag duplicates and contradictions. A passing check elsewhere does not establish redundancy.
4. For each proposed change give the current risk, exact replacement or retained text, affected agents, verification, residual gaps and rollback. Rank by likely benefit. Mark uncertain effects as hypotheses. End with decisions for the author. No pruning by default.

## When a rule spans several actors or steps

Propose a model only if ordering, concurrency or recovery matters. Identify actors, states, transitions, initial conditions, safety properties, progress assumptions, bounds and a counterexample to try. Map each modeled event to a real observation and enforcement point.

For example, a coordinator may accept only a result bound to the active assignment, candidate and run, with all required checks and approvals present and no active hold. Try a late success after reassignment, a revoked approval and a stale retry. Require an independent check of the evidence at acceptance. A model cannot establish that a worker ran a command or that the implementation follows the model.

If separately requested, route creation or maintenance to create-formal-verification-skill or maintain-formal-verification-skill. Report assumptions, explored bounds and implementation tests separately. Preserve human authority.

## Optional experiment proposal

Freeze representative tasks, model, tools, permissions, inputs, time budget, failure criteria and scoring before comparing variants. Compare full instructions with a single change first. For broader questions compare full, domain-only and minimal guidance. Use isolated disposable copies and at least three fresh trials per condition. Randomize presentation and blind graders where possible. Score actual actions, changed files, failed attempts, outputs and unsupported claims against independent evidence. Report costs, regressions and uncertainty. Require separate authorization for execution and adoption.
