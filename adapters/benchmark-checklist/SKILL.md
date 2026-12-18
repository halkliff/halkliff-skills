---
name: benchmark-checklist
description: Explicit-only review of performance measurements. Use only when the user requests benchmark-checklist.
---

# Benchmark checklist

Only run on explicit user request for benchmark-checklist, including a delegation relaying that request. Applicable work includes a PR's before and after, a regression claim, an optimization harness, or a library or config choice. [Explain the number](../pstack-principles/references/principle-explain-the-number.md) says why. Answer each question with evidence from a run, not a guess about the code.

Respect the user's measurement scope and frozen baselines. Do not modify a frozen harness or golden expectation without approval. Use companion instrumentation or narrow the claim when a required count is missing. Do not install profilers, stop unrelated processes, change production settings, or publish results without authorization.

For a quick ballpark the user asked for, one run is enough. Still check questions 4 and 7, and say that it is one run. Skip the rest unless that run looks wrong. A choice between options is never a ballpark.

## Before you run anything

- Write down the claim you expect to make, in the words you would ship ("export is 30% faster at p50 on the 60k-row dataset"). The questions test that sentence.
- Read the measurement script. Note what it times, counts, and ignores.
- Check core count and current CPU, memory, disk, and network load with tools available on the host. On Linux, `uptime` and `nproc` are useful; on Windows, use native process/resource counters and the runtime's profiler. If the machine is busy, identify the competing work without stopping it. Interleave the sides so both see the same noise, and say so in the report.

## The questions

1. **Why not double?** Name the limiter. Profile in a run you do not report, because profilers and tracers slow the work down. Use CPU per process (`top`, `pidstat`), a runtime profiler (`node --cpu-prof`, `py-spy`, `perf`), I/O wait, and syscall counts (`strace -c` on Linux), then map the hot spot to source. Watch the load generator too: if it saturates first, you measured the load generator. If a change did not move the number, the limiter explains why, so find it before you call the change useless.
2. **Was it tuned?** Run every side the way production runs it: release builds, production flags and env, batching and transaction settings, connection pools, caches as warm or cold as production sees them, and the same versions and data. If one side runs on defaults, you compared configurations, not implementations. A limiter that is a setting (a commit per row, a debug build, a missing index) means that side is untuned. Keep defaults when they are the subject of the decision. If tuning is in scope, report tuned comparisons separately.
3. **Did it break limits?** Do the arithmetic. Compare bytes per second with disk and network bandwidth, operations per second times cost per operation with your cores, and the time saved with the time the changed piece took. Removing a piece that takes 10% of the run can make the run at most about 11% faster. A result past a limit measured something other than the work, such as a cache, a no-op, or a bug.
4. **Did it error?** Count failures and non-success responses, and check that outputs are correct, not just present. Rejections are often fast, and timeouts and retries are slow. Collect missing counts within scope or disclose the gap.
5. **Does it reproduce?** Before measuring, define the metric, independent sampling unit, practical threshold, warmup, sample budget and stopping rule. Randomize or balance order within comparable blocks. Preserve genuine pairs. Account for drift, autocorrelation and shared machines. Report raw counts, spread, paired differences or ratios where applicable, and an uncertainty interval appropriate to the design. Avoid treating inner iterations as independent trials. Overlapping ranges alone cannot settle the comparison. If the interval spans practically different outcomes, report inconclusive. Claim practical equivalence only with adequate precision inside the prespecified bounds.
6. **Does it matter?** Next to any micro result, measure the end-to-end path a user waits on, with realistic data sizes and concurrency, and report the micro result as a share of the whole. A helper that takes 1% of a request can make the request at most 1% faster, however fast the helper gets.
7. **Did it even happen?** Confirm the work ran inside the timed region: the request reached the server, the rows were written, the bytes were read, and the code used the result. Lazy code (generators nobody iterates, promises nobody awaits, results the JIT can discard) and timeouts produce numbers for work that never happened.

## Report

- Give the estimated effect, uncertainty, practical threshold and verdict. Separate observed differences from causal explanations. Use faster, slower, practically equivalent within stated bounds, or inconclusive.
- Give the number with its unit, the run count, the range, and the limiter. For example, "p50 41 ms → 33 ms, median of 7 runs per side, range 32 to 35 ms after, bound by JSON parsing on one core."
- With unverified correctness or work counts, withhold the performance verdict. Restrict comparisons to the tested configurations. Report an unknown limiter as a limit on explanation and extrapolation.
- Keep a PR body focused on the primary claim. Put the runs, the range, and the limiter evidence in a linked artifact or a notes file. Drafting this evidence does not authorize creating a PR or committing.

## Use during diagnosis and optimization

Vet the baseline before planning from it, and vet each measured result afterward. During an optimization loop, validate the harness before freezing it. Include error and work counts so each comparison can check questions 4 and 7 without changing the frozen harness.
