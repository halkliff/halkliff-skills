export const title = "Which decision may the controller publish?"

export function state(v) {
  const recovery = v.interrupted ? (v.same ? "exact retry" : "different input") : "initial"
  return [v.phase, recovery, v.finding, v.proof, v.verdict, v.late, v.reportError ? "write failed" : "no write failure",
    v.old ? "obsolete" : "current", "claims " + (v.coverage.map(claim => Object.values(claim).join("/")).join(", ") || "none"),
    "support " + (String(v.backing) || "none"), v.assessed ? "assessed" : "withheld"].join(" · ")
}

export function step(action) {
  return {Prepare:"create database", Crash:"interrupt operation", Commit:"bind review", Judge:"reconcile",
    JudgeOverlap:"bind overlapping checks", Withdraw:"withdraw named support",
    Disclose:"recheck surviving evidence", WriteFailure:"retain both failures", Publish:"publish summary"}[action] ?? action
}
