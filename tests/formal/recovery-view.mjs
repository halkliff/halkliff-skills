export const title = "What happens when authority changes before delivery?"

export function state(v) {
  const what = {
    ready: "Ready",
    prepared: "Write prepared",
    denied: "Write refused",
    stopped: "Stop confirmed",
    committed: "Result and charge recorded",
    observed: "Reply received",
    lost: "Reply lost",
    recovered: "Receipt recovered",
  }[v.phase]
  const issue = !v.lawful ? "invalid effect"
    : v.charged > 1 ? "charged twice"
    : v.slot.length > 1 ? "double booking"
    : v.epoch === 2 && !v.blocked.includes("C") ? "missed consumer"
    : !v.grant ? "withdrawn"
    : v.basis !== v.epoch ? "superseded"
    : v.paused === "held" ? "paused" : ""
  return (v.owner === 1 ? "Original" : "Replacement") + " · " + what + (issue ? " · " + issue : "")
}

export function step(action) {
  return ({
    Reserve: "Prepare", Compete: "Compete", Free: "Release slot",
    Correct: "Correct premise", Withdraw: "Withdraw grant", Denied: "Refuse",
    Stopped: "Confirm stop", Replace: "Replace worker", Commit: "Commit",
    Respond: "Deliver or lose reply", Recover: "Reconcile", Other: "Independent work",
  })[action] ?? action
}
