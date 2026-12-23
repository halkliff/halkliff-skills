export const title = "Which claims can the reader rely on?"
export function state(v) {
  if (v.phase === "draft") return "Starting " + v.initial + " · " + v.amendment + (v.rated ? " · rated" : " · unrated")
  const [result, dimension, overall] = v.phase === "report"
    ? [v.published, v.shownDimension, v.shownOverall] : [v.row, v.dimension, v.overall]
  const [single, dependent] = v.phase === "report"
    ? [v.shownCase, v.shownDerived] : [v.caseScore, v.derived]
  const details = (v.neighbor !== "met" ? " · sibling lost" : "") +
    (dimension ? " · rated" : " · unrated") +
    (overall !== dimension ? " · inconsistent overall" : "") +
    (single ? " · case rated" : " · case unrated") +
    (dependent !== single ? " · inconsistent derived score" : "") +
    (!v.sibling ? " · independent case lost" : "")
  return v.phase + " · " + result + details
}
export function step(action) {
  return {Decide: "adjudicate evidence", Recheck: "check surviving evidence",
    Publish: "publish row and scores", Done: "retain"}[action] ?? action
}
