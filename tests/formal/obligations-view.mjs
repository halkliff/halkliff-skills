export const title = "Can a receiver retire with a notification still outstanding?"

export function state(v) {
  return [
    v.phase, v.pause, "update " + v.latest, "pending " + v.pending,
    "awaiting " + (v.owed.join(", ") || "none"), "sample " + v.measured,
  ].join(" · ")
}

export function step(action) {
  return action
}
