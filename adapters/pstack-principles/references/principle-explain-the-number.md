# Explain the Number

Before trusting a measurement, establish what limits it and confirm it measured the intended work.

- **Write the decision before you run.** Name the result that would change it, and the noise floor. Use a predefined stopping rule. Judge uncertainty in the estimated effect against the practical threshold.
- **Ask "why not double?"** Name the resource or code path that bounds the result, from a profile or counters taken during a run. A guess from reading the code is not a limiter.
- **List what else the number could be measuring** (errors, skipped or cached work, code that never ran, an untuned side, noise, a piece too small to matter) and rule out each one with evidence.
- **Keep the run count, the spread, and the limiter with the number.**

Only on explicit user request, run the [benchmark-checklist](../../benchmark-checklist/SKILL.md) skill. Its requested one-run ballpark exception still requires checking errors and actual work and labeling the run as a ballpark. For an eval result, ask whether every run did the task, whether the gap holds across trials and models, and whether the scenario matters.

Check that the claimed time saved fits within the time the changed part used to take. See [Prove it works](principle-prove-it-works.md) for direct verification of the artifact.
