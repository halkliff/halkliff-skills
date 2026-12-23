export const title = "When the intermediate branch moves, who must refresh?"
export function state(v) {
  return [v.requester, v.event, v.phase, JSON.stringify(v.blocked)].join(" · ")
}
export function step(action) {
  return {Observe:"compare live inputs",Repeat:"reconcile duplicate"}[action] ?? action
}
