export const title = "Does the control distinguish a cause?"

export function state(v) {
  const label = v.claim ? "regression verified" : v.conclusion
  return [v.phase, label, v.remaining + " checks left", "owner " + v.owner].join(" · ")
}

export function step(action) {
  return action
}
