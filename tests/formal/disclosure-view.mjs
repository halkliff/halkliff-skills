export const title = "Who has seen earlier assessments?"

export function state(v) {
  if (v.stale) return "candidate changed · custody hold"
  if (v.phase === "order") return "new request"
  const audience = v.staged ? "staged" : "blind"
  const result = v.verdict === "open" ? v.phase : v.phase + " · " + v.scope + " · " + v.verdict
  return [audience, result, v.leak ? "independence lost" : v.compared ? "compared" : "filtered"].join(" · ")
}

export function step(action) {
  return {Assign:"assign readers", Freeze:"freeze independent findings", Compare:"compare later evidence",
    Exposure:"discover prior opinion", Move:"observe drift", Judge:"challenge findings", Publish:"publish summary"}[action] ?? action
}
