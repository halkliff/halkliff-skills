export const title = "Can an older preview still land?"

export function state(v) {
  const detail = v.phase === "refused" && v.receipt ? "receipt dismissed"
    : v.phase === "observed" && v.tip !== v.basis ? "wrong revision"
    : !v.valid ? "unlawful" : v.count > 1 ? "repeated"
    : !v.permission ? "revoked" : !v.alive ? "held"
    : v.target === "obsolete" ? "superseded"
    : v.tip !== v.basis ? "moved" : v.vote ? "approved" : "awaiting review"
  return [v.phase, detail, v.receipt ? "receipt" : "no receipt"].join(" · ")
}

export function step(action) {
  return action
}
