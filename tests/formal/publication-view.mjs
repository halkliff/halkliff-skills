export const title = "Can a moved target still get integration or retirement credit?"
export function state(v) {
  return [v.phase, v.moved ? "target advanced" : "same target",
          v.known ? "receipt retained" : "unconfirmed", v.unique ? "unique objects" : "preserved"].join(" · ")
}
export function step(action) {
  return {Land:"lose landing reply",Move:"advance target",Observe:"recover receipt",
    Hold:"invalidate stale work",Lock:"lock Git refs",Commit:"publish decision",
    LockRetirement:"lock current landing",FinishRetirement:"retire outcome",
    Inspect:"compare protected trees",Retire:"decide checkout custody"}[action] ?? action
}
