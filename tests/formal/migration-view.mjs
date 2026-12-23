export const title = "Which runtime can act after interruption?"
export function state(v) {
  const detail = [
    v.broken !== "none" ? v.broken + " changed" : "",
    v.approval ? "verified" : "",
    v.stopped ? "paused" : "separate resume",
    v.awakened ? "withdrawn grant restored" : "",
    v.charges !== 1 ? "duplicate charge" : "",
  ]
  return [v.phase, v.owner, "epoch " + v.epoch, ...detail].filter(Boolean).join(" · ")
}
export function step(action) {
  return {Stage:"stage transfer", Verify:"independently verify", Change:"alter checkpoint evidence",
    Apply:"switch once", Abort:"cancel transfer", Retry:"recover lost response",
    Return:"prepare rollback", Remain:"keep the pause", Resume:"approve resumption"}[action] ?? action
}
