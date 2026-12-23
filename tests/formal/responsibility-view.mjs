export const title = "Who can resolve the next decision?"
export function state(v) {
  return [v.state, v.viewer, v.request, v.hold ? "held" : "free", v.issue ? "invalidated" : "unchanged",
    v.author ? "author needed" : "delegated", v.projected].join(" · ")
}
export function step(action) {
  return {Ask:"request review", Reply:"answer challenge", Retire:"retire work", Correct:"change premise",
    Project:"read current state"}[action] ?? action
}
