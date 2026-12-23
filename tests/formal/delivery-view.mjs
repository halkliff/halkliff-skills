export const title = "Which result reaches retirement?"

export function state(v) {
  const owner = v.attempt === 1 ? "Original" : "Replacement"
  const stale = v.result > 0 && v.result !== v.attempt
  const result = stale ? "Old result" : owner
  const pending = v.request ? "Acceptance prepared" : "Both assessments passed"
  const labels = {
    active: owner + " working",
    stopping: "Waiting for stop",
    stopped: "Stop observed",
    rework: "Review failed",
    submitted: result + " awaiting " + (v.reviews.length ? "one assessment" : "both assessments"),
    verified: v.reviews.length < 2 ? (v.request ? "Prepared after one vote" : "Only one vote") : pending,
    accepted: result + " accepted",
    integrated: result + " integrated",
    retired: result + " retired",
  }
  const wrongAttempt = v.receipts.some(receipt => receipt[1] !== v.attempt)
  const wrongContent = v.receipts.some(receipt => receipt[2] !== v.candidate)
  return labels[v.phase] + (stale && v.phase === "verified" ? " for old result" : "") +
    (wrongAttempt ? " with old assessment" : "") +
    (wrongContent ? " with mismatched bytes" : "") +
    (!v.cleared ? " during hold" : v.hold === "held" ? " (held)" : "")
}

export function step(action) {
  return ({
    Interrupt: "Request stop", Confirm: "Confirm stop", Reject: "Fail review", Replace: "Reassign",
    Submit: "Submit", Assess: "Assess", Prepare: "Prepare decision",
    Hold: "Hold", Resume: "Resolve hold", Accept: "Accept",
    Integrate: "Integrate", Retire: "Retire",
  })[action] ?? action
}
