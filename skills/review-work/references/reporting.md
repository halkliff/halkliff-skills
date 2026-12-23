# Evidence and report contract

Read this when consolidating findings, rendering the report, or preparing the
work-thread handoff. The reviewers establish claims. The helper validates recorded
consistency and renders escaped content with validated source navigation; it cannot prove evidence, coverage, scores,
agent independence, calibration, or ownership.

## Retain one assessment

Keep one contract at `<reviewer-checkout>/.orchestration/<review-id>/` outside
the author's checkout. Retain the controller's immutable JSON records and
one offline `review.html`. Keep the summary, native source pointers, probes,
browser output and handoff under this root. Protect each audience separately.
Retain the checkout while any result depends on it. A separately requested
re-review has its own contract and retains its predecessor by private reference.

## Record the evidence

Every evidence string names its claim, source or receipt, relevant candidate,
environment, observed result, and limits as needed. Use exact file paths and line
numbers or immutable source links. To make a source navigable, supply an explicit
HTTP(S) URL or a local `file:///` URI as the complete source or evidence string.
The helper validates supported destinations and escapes the link text and
attribute. Ordinary paths and unsupported destinations remain copyable text.
Remote file shares and executable URI schemes are not source links.
Retain a verified report's supporting reproduction commands in the handoff.

Map every in-scope functional and non-functional requirement. State each adopted
criterion's authority in its description or evidence. Explicitly scoped exclusions
belong in the contract and decisions, not as unverified in-scope requirements.
Account for changed artifacts and relevant ownership/runtime paths in the change
summary and coverage evidence. Keep unrelated findings marked out of scope.

New assessments use schema version 2. Keep frozen schema 1 records and their
historical pinned renderer unchanged. The current renderer rejects schema 1;
changing a version number does not supply the missing scope and coverage facts.
This is a prospective report contract, not an installation or migration step.
Every field below is required unless marked
optional. Strings are nonblank. Lists may be empty except `change_summary`,
`requirements`, and `dimensions`. Unknown keys, duplicate keys/IDs/names, dangling
requirement references, nonfinite scores, and boolean scores are rejected.

| Top-level field | Value |
| --- | --- |
| `schema_version` | Integer `2` |
| `title`, `candidate`, `baseline` | Strings. Candidate identifies the actual reviewed inputs, including dirty edits. |
| `change_summary` | List of strings describing introduced changes, affected owners, relevant runtime paths, and scope. Explain unavailable information. |
| `calibration` | Object with `status`: `uncalibrated`, `passed`, or `failed`; and `evidence`: list of record pointers. Passed/failed status needs evidence. |
| `verdict` | `Ready`, `Changes required`, or `Incomplete` |
| `overall_score` | Integer from 0 to 10, or `null` for not assessed |
| `threshold` | Optional integer from 0 to 10; default `9` |
| `requirements`, `dimensions`, `findings`, `checks` | Lists defined below |
| `verification` | Object defined below |
| `limitations`, `decisions` | Lists of strings. Include partial coverage, authority decisions, exceptions, and resource/reliance limits. |

Each requirement has `id`, `description`, `status` (`met`, `unmet`, or `unverified`),
`evidence` (list of strings), `scope`, `entry_point`, `required_cases`, and
`identity`. Declare the scope and owning public entry point in the brief. Use
unique case strings to name each consequential required transition or variant,
including its expected result and forbidden effects. Keep ordinary edits in
their existing batch. A met requirement needs evidence and matching passed check
coverage for every declared case. Multiple checks can cover those cases together.

An identity has `candidate` and optional `tree` and `package` strings. The
requirement's candidate must equal the report's top-level candidate. Declare the
tree or package facts relevant to that boundary when supplied; record unavailable
facts in limitations. Check identities must contain and match every declared
requirement identity fact. Extra actual facts are allowed. A genuinely unknown
boundary can remain `unverified` with explicit `null` scope/entry point and empty
cases. These keys still exist, and the unverified requirement prevents Ready.
Known met/unmet requirements need nonblank scope/entry point and nonempty cases.

Each quality dimension has `name`, `critical` (boolean), `score` (integer from 0 to 10 or
`null`), `rationale`, and `evidence`. Optional `threshold` overrides the review
threshold for that agreed dimension. A numeric score needs evidence. An unassessed
dimension needs an explanation; it may have an empty evidence list. Every critical
dimension must meet its threshold. Advisory dimensions do not gate acceptance.
Explain the overall score in `verification.summary`, linking its rationale to the
dimension assessments and evidence. Scores are judgments, not measured accuracy.

Each finding has:

- `id`, `title`, `expected`, `observed`, `source`, `fix`, and `validation`: strings.
  Describe the minimum responsible fix outcome without implementing it.
- `kind`: `defect`, `plan_gap`, `risk`, `missing_verification`, `quality`, or
  `advisory`.
- `severity`: `critical`, `high`, `medium`, `low`, or `info`. Explain impact in the
  finding evidence; severity does not determine confidence.
- `confidence`: `confirmed`, `supported`, `provisional`, or `unknown`.
- `in_scope`, `blocking`, and `verified`: booleans. Confirmed confidence requires
  verification and evidence. Record the independent verifier's result and source.
- `requirement_ids`, `evidence`, and `counterevidence`: lists of strings. Refer only
  to existing requirements. Use evidence to retain the causal proof and rejected
  alternatives. An unrelated finding may have no requirement references.

Advisory and unrelated findings cannot be blocking. A risk is not a confirmed
defect. An unverified material concern prevents Ready while required evidence is
missing. Record rejected claims and resolved disagreements in verification
evidence or decisions; do not relabel them as confirmed findings.

Each check has `name`, `status`, `required` (boolean), `evidence`, `kind`, and
`coverage`. `kind` is `assertion`, `source_proof`, or `measurement`. Assertions and
source proofs use `passed`, `failed`, or `not_run`. Measurements use `recorded` or
`not_run`. A measurement records observations only. A checkpoint marks a
check `unverified` when its supporting evidence no longer stands. Completed checks need evidence identifying their target,
environment, observed result, and limits. Keep local, browser, hosted, and release
claims separate. A required measurement completes with `recorded`, while required
assertions/source proofs must pass. Use source proofs where actual source decides
a static claim.

Each coverage row has `requirement_id`, `scope`, `entry_point`, `cases` (unique
strings), and `identity`. Use at most one row per requirement within a check.
The scope and entry point must match the requirement; cases identify the declared
behavior actually covered. Only passed assertions/source proofs contribute
coverage. Keep findings, measured observations, and asserted passing outcomes
distinct. A nonqualifying receipt does not prevent Ready when other matching
passed receipts cover every case and all required checks complete successfully.

An optional coverage-row `reuse` object records `verified` (boolean),
`target_identity`, and `evidence`. Reuse qualifies a different actual identity
only when independent verification is recorded as true, evidence is nonempty,
and the target contains every required identity fact with matching values.
Preserve the actual identity and the verified reuse basis. A bare approval flag
or an unverified equivalence claim supplies no coverage.

For example, one legitimate narrow criterion and its check can use these rows
inside the otherwise complete schema 2 dataset. The enclosing report candidate
is `candidate SHA`:

```json
{
  "requirements": [{
    "id": "U1", "description": "Recheck authority after the authored key getter",
    "status": "met", "evidence": ["u1-controls.txt:1-30"],
    "scope": "Authored getter interval", "entry_point": "Public binding transfer",
    "required_cases": ["getter revokes authority; returned function is not called"],
    "identity": {"candidate": "candidate SHA", "tree": "tree SHA", "package": "archive SHA-256"}
  }],
  "checks": [{
    "name": "Getter revocation control", "kind": "assertion", "status": "passed",
    "required": true, "evidence": ["u1-controls.txt:1-30"],
    "coverage": [{
      "requirement_id": "U1", "scope": "Authored getter interval",
      "entry_point": "Public binding transfer",
      "cases": ["getter revokes authority; returned function is not called"],
      "identity": {"candidate": "candidate SHA", "tree": "tree SHA", "package": "archive SHA-256"}
    }]
  }]
}
```

This receipt establishes only its declared getter case. A broader SDK criterion
must declare and cover its other required cases. Leave absent proof unverified
and resolve it at the already authorized integration checkpoint.

Execution receipts follow the [isolation gate](workflow.md#execution-isolation),
including effective-path evidence and limits. Keep review-process noncompliance
separate from product findings and identify required proof it makes unusable.

`verification` has `complete` (boolean), `summary`, `evidence` (list of strings),
and `unresolved_material_objections` (list of strings). Optional `environment`
adds the actual verification environment. Complete verification needs evidence of
the independent blocker, coverage, score, and missed-problem challenges. Preserve
each material disagreement and the evidence for its resolution.

Record calibration honestly. A new installation is `uncalibrated`. A passed record
must cover the profile, models, runtime, and scope actually used. Renderer and
package checks do not establish calibration. Uncalibrated/failed reports require
the author's detailed re-review before reliance, including when the recorded
candidate verdict is Ready.

## Operation fields

The controller supplies the following fields to `open`. All evidence and
authority references must resolve inside the permitted review boundary or
through an approved read-only reference.

| Fields | Meaning |
| --- | --- |
| `id`, `origin`, `assessor`, `adjudicator` | Directory name and three distinct participant IDs |
| `request`, `authority` | Separate request ID and object with `by` equal to `author`, matching `request`, `scope`, `disclosure` and original `source` |
| `scope`, `disclosure` | Optional. Default full and blind. For targeted scope add a nonempty `targets` array. Staged disclosure needs explicit approval. |
| `placement`, `isolation` | Placement reference and object with `source`, boolean `separated` and verified `contained` set to true. Failure to establish separation keeps the verdict Incomplete. |
| `author_checkout`, `baseline`, `paths` | Exact absolute author root, full commit ID and relative file names with forward slashes. Add `package` for an applicable artifact identity. |
| `standards`, `dimensions`, `criteria` | Nonempty lists of original procedures and critical dimension names, plus a map keyed by requirement ID. Each value has `source`, `description`, `scope`, `entry_point` and `cases` mapping case names to expected strings. By default only assertions count. For source-determined facts permit `proof` equal to `source_proof`. |
| `threshold` | Optional agreed integer. Defaults to 9. |
| `previous` | Required on re-review. Controller verifies original `origin`, prior `request`, all previous `participants` and original `receipt`. Retain it privately. |

Every later operation takes the returned `binding`, the original controller
as `actor` and an `args` object. Keep native provenance for all entries.

| Operation | Fields in args |
| --- | --- |
| packet | `recipient` |
| freeze | `assessor`, `source`, `exposure` list, `report` using the schema below, `observations` keyed by criterion then case. Each observation has `actual`, `check` name and `source` matching the check evidence. Optional `corroboration` lists additional receipts for that case on the same check. Supply `overall_evidence` on the freeze for a separately supported score. Otherwise the inherited score depends on the frozen verification evidence and needs at least one receipt. |
| compare | `frozen` digest, `authorized_input`, `comparison` text |
| adjudicate | `adjudicator`, `source`, `frozen` digest, `comparison` digest or null, `challenge` object |
| checkpoint | Current `decision`, `summary_source`, new `source`, lists of `objections` and `exposure` with at least one new item. Supply `impact` to identify withdrawals and retain independently supported judgments. |
| report | Latest `decision` digest and `summary_source` for the published verification summary |
| status | Empty object |

Apply the same rule when first deciding and when updating a review. Mark
a requirement met only when each required case has a matching observation,
applicable check evidence and independent challenge. Missing or disputed
proof leaves it unverified. Record an independently established violation as
unmet. Reconcile dependent judgments and retain supported neighbors. Inspect
the published rows as well as the overall verdict.

A challenge supplies `summary`, boolean `complete`, lists of `evidence`,
`objections` and `exposure`, a `challenged` map from criterion to case to
a reference to the independent reasoning, and `findings` keyed by finding ID. Each blocking
finding needs an independent `source` and boolean `upheld` disposition.
Unknown scores stay null. Failed claims and missing evidence remain visible
together. Judge the truth of all observations independently. For prior evidence
record applicability and a fresh independent assertion on the exact target
before granting credit. The verifier's completion supersedes the provisional
assessment's pending flag. Each case still needs its independent challenge.

Use only these optional challenge fields when correcting the assessment.
Each correction needs a nonempty `reason` and list of `evidence`.

| Field | Structure |
|---|---|
| `resolutions` | List of corrections with `objection` set to a unique zero-based index in the frozen objection list. Omitted objections stay unresolved. |
| `requirements` | Map from criterion to a correction with `status`. Confirm any unmet criterion explicitly. |
| `dimensions` and `overall` | Map from dimension to a correction with `score`, and a single such correction for the overall score. Confirm low scores explicitly. An explicit overall correction replaces the inherited score and its evidence. |
| `proof` | Correction with full `checks` and `observations`. Preserve each required check's name, kind, criterion, scope, entry point and cases. |
| `additions` | New confirmed, verified blocking finding records of kind `defect`, `plan_gap` or `quality`. Use distinct IDs, in-scope requirements and the finding format above. |

An answer in `findings` can include a correction to establish a provisional
finding or disprove a blocker. A bare negative answer leaves it unresolved.
The final dataset retains the reasons and references alongside the original
freeze digest. Send a fresh summary after each checkpoint. Only its latest
digest can publish.

### Late evidence

Use the latest decision's `judgments` to trace each current claim to its
receipts. Only the subset in `grounds` establishes Changes required. A
favorable score may share a receipt with a blocker. Losing that receipt
affects both, even when a different defect still requires changes.

Each entry identifies a judgment by `kind` and `id` and lists its `evidence`.
Copy the exact pair from the summary, including punctuation and case.

| Kind | ID |
| --- | --- |
| `finding`, `requirement`, `rejection` | Finding ID, criterion ID or rejected finding ID respectively |
| `dimension`, `check` | Dimension or check name |
| `overall`, `calibration` | Same as the kind |
| `observation`, `challenge` | A compact JSON pair of criterion ID and case name, encoded as a string |
| `reuse` | The same encoding for check name and criterion ID |
| `resolution` | Original zero-based objection index as a string |
| `verification`, `proof` | `frozen` or `challenge` for verification, `correction` for replacement proof |

At adjudication, declare any further dependency in `challenge.dependencies`.
Each entry names a judgment and a prerequisite, both with evidence. For
example, include this edge if the score depends on a separate dimension.

```json
{
  "judgment": {"kind": "overall", "id": "overall"},
  "requires": {"kind": "dimension", "id": "Correctness"}
}
```

A receipt alone cannot establish a prerequisite. Evaluate each prerequisite
after adjudicating corrections and again after every withdrawal. A partial
review can start with an unverified requirement. In that case a dimension
that depends on the whole requirement must remain unassessed, as must an
overall score that depends on that dimension. A score for one demonstrated case
can stand while a different case remains open. Declare the observation
of that specific case as the prerequisite.

Use the cases and expected results in the original task packet. In an
orchestrated run the coordinator derives them from the assigned workload
and supplies them to the worker and verifier. A later score cannot change
the assignment. Ask the coordinator to clarify missing expectations.

A case supports a judgment only while the applicable observation matches
the expected result and the independent challenge for that same case
remains current. Naming either half as a prerequisite requires both.
For example, a check might show that changing one panel leaves the other
untouched. If its independent challenge is missing or withdrawn, keep
the execution record and withhold any score based on that case, including
optional scores and judgments that depend on them. A challenge for a
different case cannot fill the gap. Apply the same rule to corrected proof.

Use the current result for each judgment. Requirements need a supported
pass or an independently established failure. Scores need a number, including
zero. Findings need verification and blocking findings need an independent
disposition. Checks need a completed execution on the applicable boundary.
A failed assertion or a recorded measurement supports its actual result.
Reuse needs a verified mapping to the required identity. Calibration needs
a recorded pass or failure. Partial notes can remain on a row without
appearing as support in `judgments`. A confirmed failure can support a low
score even when other evidence is missing.

A prerequisite can itself depend on another judgment. Omit redundant edges.
Cycles, duplicates and unknown judgments are refused. The controller already
checks observation sources, case challenges, corrected checks and applicable
reuse when reconciling met requirements. Losing a reuse receipt does not
erase a direct match on the current identity.

A proof correction resubmits the complete table. The controller compares it
with the freeze by check, boundary, observation and reuse record. When
every row and observation is identical, supplying the table as a new proof
records a full rerun. Its receipt covers the whole table. For a mixed
table, declare any additional dependence on the rerun with an edge to
`proof` / `correction` for each dependent judgment.

A repair can introduce a fact or add evidence to a fact already established.
If the repair fails, a new observation, changed result or changed identity
loses credit. Unchanged cases keep their own proof. For a supplemented
observation, the original receipt can still qualify on the same check,
case, boundary and result. Identify the sufficient surviving receipts in
`standing` for each affected judgment, including the check. Reordering
references or switching which one is primary does not change the fact.
The same rule applies to reuse on the same source and target identities.

An added receipt relies on its correction. If the original receipt fails
first, explicitly confirm the added evidence for the case and the check.
If the correction later fails too, the earlier receipt cannot return.
A withdrawn reuse mapping removes current credit where applicability
depended on it. The historical check remains recorded on its actual target.

Narrowing a check also narrows its coverage. Every receipt still supporting
a case must belong to the current check. If an observation depends on two
receipts and the check keeps only one, the case loses credit unless the
adjudicator separately establishes that the one receipt suffices for that
observation. Use a `standing` entry for the observation as well as the
check. Other supported cases stay covered. The requirement still needs
all its original cases.

Track each coverage claim by check, requirement and case. Two checks can
cover the same case. Each needs its own receipts on the declared boundary.
The observation identifies the check that established the expected result.
An overlapping check can retain its coverage if that observation is lost,
but coverage alone cannot replace the missing observation.

For a claim without its own observation, the check's full set of receipts
supports the claim together. A partial set cannot establish which cases
survived. An unchanged claim keeps its original complete support, including
any case-specific receipts from the freeze that remain on the same check.
A newly added claim also depends on the correction, even if it reuses
receipt names. Withdrawing that correction removes the added claim.

For example, A proves `two` and B proves `refusal`. A correction adds
`refusal` to A. If the correction is withdrawn, A still covers `two`,
B still covers `refusal`, and the requirement can remain met. If B then
loses its evidence, A cannot regain the withdrawn coverage.

At each checkpoint, record the designated adjudicator's response in
`impact`. Verify its author and the sufficiency of the surviving evidence
on the exact candidate. The controller checks references and identity
fields. It cannot authenticate a speaker, infer dependencies from free
text or decide whether receipts really are independent.

For example, a replay used the wrong revision but another run demonstrated
the same defect. Include this object as `impact` if both receipts were
already on the current finding.

```json
{
  "adjudicator": "challenger",
  "withdrawn": ["reproduction/1"],
  "standing": [
    {
      "kind": "finding",
      "id": "F1",
      "evidence": ["reproduction/2"],
      "reason": "The independent second replay failed on the exact candidate."
    }
  ]
}
```

List each invalidated receipt in `withdrawn`. This removes the reference
from every judgment that used it. Use an empty list for an unrelated gap.

In `standing`, explain **each** shortfall that still stands and **each**
affected judgment that retains enough proof. Supply its exact kind, ID,
reason and a nonempty subset of its own remaining references. If two
receipts jointly establish a claim, one remaining fragment is insufficient.
Omit the claim. An unaffected favorable judgment retains its support.
Loss of a prerequisite overrides a standing entry.

Withheld scores become unassessed, affected cases lose coverage, and
unsupported dispositions lose verification. Losing a resolution or
rebuttal reopens uncertainty. It cannot establish a defect. Exposure
requires empty `standing`. If impact is unknown, omit `impact`. Both
withhold assurance and yield Incomplete. The checkpoint cannot add
proof, restore a withdrawn judgment or convert a hold into Ready.

Preserve the earlier decisions and original execution records. Publish the
current summary, then check the HTML and the handoff's `decision`, `verdict`
and `overall` against it. The handoff conveys no change authority.

Check `status` after an interrupted response. An output failure recorded as
`report-failure-N` binds the error and publication inputs to the existing
decision. Preserve that receipt and the original result. If local custody
or storage also failed, stop and reconcile what actually persisted.
Retry unchanged only after the owner resolves any collision. Never overwrite
a different report.

## Validate and render

Use the [controller](workflow.md#use-the-controller) to produce `review.html`
under the bound root. Existing different bytes block publication. Use
`python -I -B <core>/scripts/render_report.py FILE --check` for consistency
of an archived record. Use `--preview` for an unbound preview on standard
output. Neither operation writes a file or confers a current verdict. Legacy
workspace and output options cannot publish reports.

The helper refuses Ready when recorded requirements, scope/case/identity coverage,
scores, required checks, verification, objections, or blocking findings contradict
it. It preserves either negative verdict and displays recorded gaps. The join
matches recorded fields; it does not infer semantics from case labels, execute
checks, authenticate receipts or reuse, detect omitted requirements, or establish
evidence truth. Main and independent verifiers establish those facts and check
the actual entry points. A typed handle or a coverage table cannot establish an
unexercised lifetime or ordering outcome.

The HTML author renders the accepted dataset and checks report fidelity in a
browser. Check the overview and candidate identity, three verdict labels,
calibration limit, requirement evidence, quality dimensions, findings and possible
fixes, unrelated findings, filters, keyboard access, light/dark appearance, narrow
layout, and print output. Escape
all source content. The included template has no remote resources. Verify the
actual output after changing it; renderer tests alone do not establish usability.

## Hand off once

After the verification summary and any requested author checkpoint, finalize the
dataset and report. Write one handoff containing the candidate/baseline, verdict
and scores, covered/uncovered requirements, verified findings and responsible
owners, smallest useful outcomes, focused validation, dependencies, unresolved
decisions, calibration status, and retained resources. Link the report and evidence.

Send the handoff to a work chat only with established author authorization. The
handoff proposes fixes. It does not authorize edits, commits, merge, publication,
or an automatic re-review. The summarizer preserves the settled assessment. A
negative verdict still produces the report and handoff.
