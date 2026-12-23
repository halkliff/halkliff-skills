export const title = "Can a lost wake and a corrected prerequisite both recover?"

export function state(v) {
  return [v.stage, v.pause, v.result, "criteria " + v.expects,
    "cap " + v.allowed, v.accounted ? "settled" : "reserved", v.wake].join(" · ")
}

export function step(action) {
  return action
}
