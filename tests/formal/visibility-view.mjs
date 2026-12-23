export const title = "What can a reader see after an input changes?"
export function state(v) {
  return [v.actor,v.event,v.phase,v.details?"owner detail":"limited",v.shown?"demonstrated":"no proof",
    v.recalled?"memory":"no recall",v.stale?"refresh":"",v.starts?"started work":""].filter(Boolean).join(" · ")
}
export function step(action) {
  return {Move:"change input", Read:"read current records", Repeat:"repeat without dispatch"}[action] ?? action
}
