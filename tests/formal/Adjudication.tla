-------------------------- MODULE Adjudication ---------------------------
EXTENDS Naturals
CONSTANT Guard
VARIABLES phase, interrupted, same, finding, proof, verdict, late, old, reportError, assessed, coverage, backing
vars == <<phase, interrupted, same, finding, proof, verdict, late, old, reportError,assessed,coverage,backing>>

Cases == {"two","refusal","quantity"}
Single == {<<"A","R","two">>,<<"A","R","refusal">>,<<"B","S","quantity">>}
CasesNow == {claim[3] : claim \in coverage}
Init == /\ coverage = Single /\ backing = {"original","extra"}
        /\ phase = "receipt"
        /\ interrupted = FALSE /\ same = TRUE
        /\ finding \in {"rejected","confirmed","disputed","introduced","clean"}
        /\ proof \in {"direct","reused","stale","missing","extra","wrongKind",
                      "resolved","pending","openObjection","lostCases"}
        /\ verdict = "open" /\ late = "clear" /\ old = FALSE /\ reportError = FALSE /\ assessed = TRUE

Prepare == /\ phase = "receipt" /\ phase' = "uncommitted"
           /\ UNCHANGED <<interrupted,same,finding,proof,verdict,late,old,reportError,assessed,coverage,backing>>
Crash == /\ phase \in {"uncommitted","bound"} /\ ~interrupted
         /\ interrupted' = TRUE /\ same' \in BOOLEAN /\ phase' = "retry"
         /\ UNCHANGED <<finding,proof,verdict,late,old,reportError,assessed,coverage,backing>>
Commit == /\ phase \in {"retry","uncommitted"}
          /\ same \/ Guard = "adopt"
          /\ phase' = "bound"
          /\ UNCHANGED <<interrupted,same,finding,proof,verdict,late,old,reportError,assessed,coverage,backing>>
Defect == finding \in {"confirmed","introduced"}
Covered == proof \in {"direct","reused","extra","resolved","pending"}
Expected == IF Defect THEN "changes"
            ELSE IF finding = "disputed" \/ ~Covered THEN "incomplete" ELSE "ready"
\* Each proof class describes the independent response to the original freeze.
\* A refused substitution leaves the original incomplete proof in force.
Judge == /\ phase = "bound" /\ phase' = "decision"
         /\ verdict' = CASE Guard = "reject" /\ finding = "rejected" -> "incomplete"
                        [] Guard = "ignore" /\ finding = "introduced" -> "ready"
                        [] Guard = "assume" /\ finding = "disputed" -> "changes"
                        [] Guard = "identity" /\ proof = "stale" -> "ready"
                        [] Guard = "skip" /\ proof = "reused" -> "incomplete"
                        [] Guard = "downgrade" /\ proof = "wrongKind" -> "ready"
                        [] Guard = "thin" /\ proof = "lostCases" -> "ready"
                        [] Guard = "forget" /\ proof = "openObjection" -> "ready"
                        [] Guard = "retain" /\ proof = "resolved" -> "incomplete"
                        [] Guard = "provisional" /\ proof = "pending" -> "incomplete"
                        [] Guard = "exact" /\ proof = "extra" -> "incomplete"
                        [] OTHER -> Expected
         /\ UNCHANGED <<interrupted,same,finding,proof,late,old,reportError,assessed,coverage,backing>>
\* A demonstrated failure and a favorable judgment can use the same or
\* different receipts. Losing a prerequisite also removes the dependent score.
\* Track a direct passing check with two cases and a separate requirement.
\* "a" alone suffices for two. Refusal requires both receipts unless the
\* adjudicator has established an independently sufficient case-specific basis.
\* The original receipt can support an unchanged fact, never its replacement.
\* Independent confirmation permits a subset. The second withdrawal starts
\* with the actual survivors and cannot restore either historical receipt.
EvidencePair == {"original","extra"}
Corrections == {"supplement","different","joint","oldFirst","addedReuse","newTarget"}
LastReceipt == {"retireOriginal","retireExtra"}
ApplicableReceipts(e) ==
    CASE e = "different" /\ Guard # "substitution" -> {}
      [] e = "newTarget" /\ Guard # "mapping" -> {}
      [] e = "supplement" /\ Guard = "wholeRow" -> {}
      [] e = "oldFirst" -> {"extra"}
      [] e = "retireExtra" -> {"original"}
      [] e = "retireOriginal" -> {"extra"}
      [] e \in Corrections -> {"original"}
      [] OTHER -> EvidencePair
Remainder(e) ==
    LET current == IF Guard = "revive" /\ e \in LastReceipt THEN EvidencePair ELSE backing
        active == current \cap ApplicableReceipts(e)
    IN IF e = "joint" /\ active # current /\ Guard # "infer" THEN {} ELSE active
Scoped == IF proof = "direct" /\ finding = "clean"
          THEN {"repair","repeat","narrowed","sufficient","reuseLost","alsoDirect"} \cup Corrections
          ELSE {}
Receipts(e) == IF e \in {"narrowed","sufficient"} THEN {"a"} ELSE {"a","b"}
Needs(c,e) == IF c = "refusal" /\ e # "sufficient" THEN {"a","b"} ELSE {"a"}
Sufficient(c,e) == IF Guard = "intersect"
                   THEN Needs(c,e) \cap Receipts(e) # {}
                   ELSE Needs(c,e) \subseteq Receipts(e)
Applicable(c,e) == CASE e = "repair" -> c # "refusal" /\ Guard # "global"
                      [] e = "repeat" -> FALSE
                      [] e = "reuseLost" -> c = "quantity"
                      [] e = "alsoDirect" -> Guard # "indirect" \/ c = "quantity"
                      [] e = "againLost" -> c # "two"
                      [] OTHER -> TRUE
Revise(e) == {claim \in (IF Guard = "recall" /\ e = "againLost" THEN Single ELSE coverage):
                LET c == claim[3] IN
                Applicable(c,e) /\ Sufficient(c,e) /\ (c # "refusal" \/ Remainder(e) # {})}
\* The independently observed refusal and A's corrected overlap have distinct
\* receipts. A also covers the same case name on another requirement.
Panel == <<"A","R","two">>
Extra == <<"A","R","refusal">>
Observed == <<"refusal-check","R","refusal">>
Sibling == <<"A","S","refusal">>
Joint == <<"pair","R","refusal">>
Mapped == <<"archive","R","refusal">>
Named == {Panel, Extra, Observed, Sibling, Joint, Mapped}
Proofs == {"old","repair","fresh","independent","left","right","run","mapping"}
ClaimNeeds(c) == CASE c = Extra -> {"old","repair","fresh"}
                   [] c = Observed -> {"independent"}
                   [] c = Joint -> {"left","right"}
                   [] c = Mapped -> {"run","mapping"}
                   [] OTHER -> {"old"}
ClaimStages == {"overlap","firstLoss","nextLoss"}
JudgeOverlap == /\ phase = "bound" /\ finding = "clean" /\ proof = "direct"
                /\ phase' = "decision" /\ verdict' = "ready" /\ late' = "overlap"
                /\ coverage' = Named /\ backing' = Proofs
                /\ UNCHANGED <<interrupted,same,finding,proof,old,reportError,assessed>>
Supported(c,remaining) ==
    CASE Guard = "orphan" /\ c = Extra -> "old" \in remaining
      [] Guard = "subset" /\ c = Joint -> ClaimNeeds(c) \cap remaining # {}
      [] Guard = "conflate" /\ c = Sibling -> ClaimNeeds(Extra) \subseteq remaining
      [] Guard = "detached" /\ c = Extra -> {"old","fresh"} \subseteq remaining
      [] Guard = "peer" /\ c = Observed -> ClaimNeeds(Extra) \subseteq remaining /\ "independent" \in remaining
      [] OTHER -> ClaimNeeds(c) \subseteq remaining
Withdraw == /\ phase = "decision" /\ late \in {"overlap","firstLoss"}
            /\ late' = IF late = "overlap" THEN "firstLoss" ELSE "nextLoss"
            /\ \E drop \in ({{r} : r \in backing} \cup {{"repair","fresh"}}):
                /\ drop \subseteq backing
                /\ backing' = backing \ drop
                /\ LET reset == Guard = "rewind" /\ late = "firstLoss"
                       claims == IF reset THEN Named ELSE coverage
                       refs == IF reset THEN Proofs \ drop ELSE backing'
                   IN coverage' = {c \in claims: Supported(c,refs)}
            /\ verdict' = "incomplete"
            /\ UNCHANGED <<phase,interrupted,same,finding,proof,old,reportError,assessed>>
\* Test every named claim in both directions, independently of the union.
ClaimFidelity == late \in ClaimStages =>
    /\ coverage \subseteq Named
    /\ (Panel \in coverage) = ("old" \in backing)
    /\ (Extra \in coverage) = ({"old","repair","fresh"} \subseteq backing)
    /\ (Observed \in coverage) = ("independent" \in backing)
    /\ (Sibling \in coverage) = ("old" \in backing)
    /\ (Joint \in coverage) = ({"left","right"} \subseteq backing)
    /\ (Mapped \in coverage) = ({"run","mapping"} \subseteq backing)
    /\ verdict = (IF late = "overlap" THEN "ready" ELSE "incomplete")
CoveredCases(k) == {c[3] : c \in {claim \in coverage : claim[2] = k}}
PanelMet == {"two","refusal"} \subseteq CoveredCases("R")
            /\ (Observed \in coverage \/ Guard = "borrow")
ObservationRequired == late \in ClaimStages => PanelMet = ({"old","independent"} \subseteq backing)
Inputs == CASE late = "clear" -> {"gap","exposure","corroborated","withdrawn","unspecified",
                                  "separate","other","linked","cumulative"} \cup Scoped
            [] late \in {"repair","narrowed"} -> {"againLost"}
            [] late \in {"supplement","addedReuse"} -> {"retireOriginal"}
            [] late = "oldFirst" -> {"retireExtra"}
            [] late = "gap" -> {"exposure","withdrawn","corroborated"}
            [] late = "corroborated" -> {"exposure","withdrawn","last"}
            [] late \in {"withdrawn","unspecified","last"} -> {"exposure","retryOld"}
            [] OTHER -> {}
Disclose == /\ phase = "decision"
            /\ late' \in Inputs
            /\ backing' = Remainder(late')
            /\ coverage' = Revise(late')
            /\ verdict' = CASE late' = "exposure" -> IF Guard = "leak" THEN verdict ELSE "incomplete"
                             [] late' = "retryOld" -> IF Guard = "restore" THEN Expected ELSE "incomplete"
                             [] late' = "withdrawn" -> IF Guard = "persist" THEN verdict ELSE "incomplete"
                             [] late' = "unspecified" -> IF Guard = "guess" THEN verdict ELSE "incomplete"
                             [] late' = "corroborated" /\ Guard = "blanket" -> "incomplete"
                             [] late' = "gap" /\ Guard = "discard" -> "incomplete"
                             [] late' = "separate" /\ Guard = "promote" -> "changes"
                             [] late' \in {"last","separate"} -> "incomplete"
                             [] OTHER -> IF verdict = "changes" THEN "changes" ELSE "incomplete"
            /\ assessed' = CASE late' \in {"withdrawn","other"} -> Guard = "stale"
                              [] late' = "linked" -> Guard = "bypass"
                              [] late' = "cumulative" -> Guard = "fragment"
                              [] late' = "separate" -> Guard # "collateral"
                              [] late' = "corroborated" -> Guard # "erase"
                              [] late' = "retryOld" -> Guard = "resurrect"
                              [] late' \in {"exposure","unspecified","last"} -> FALSE
                              [] OTHER -> assessed
            /\ UNCHANGED <<phase,interrupted,same,finding,proof,old,reportError>>
WriteFailure == /\ phase = "decision" /\ ~reportError
                /\ reportError' = TRUE
                /\ verdict' = IF Guard = "overwrite" THEN "open" ELSE verdict
                /\ UNCHANGED <<phase,interrupted,same,finding,proof,late,old,assessed,coverage,backing>>
Publish == /\ phase = "decision" /\ phase' = "report"
           /\ old' = (late # "clear" /\ Guard = "obsolete")
           /\ UNCHANGED <<interrupted,same,finding,proof,verdict,late,reportError,assessed,coverage,backing>>
Next == JudgeOverlap \/ Withdraw \/ Prepare \/ Crash \/ Commit \/ Judge \/ Disclose \/ WriteFailure \/ Publish
Spec == Init /\ [][Next \/ UNCHANGED vars]_vars /\ WF_vars(Next)
Binding == phase \in {"bound","decision","report"} => same
Disposition == phase \in {"decision","report"} /\ late = "clear" => verdict = Expected
Exposure == late = "exposure" => verdict = "incomplete"
Additional == late = "gap" => verdict = (IF Defect THEN "changes" ELSE "incomplete")
Evidence == late \in {"withdrawn","unspecified","retryOld"} => verdict = "incomplete"
Corroboration == late = "corroborated" => verdict = (IF Defect THEN "changes" ELSE "incomplete")
Independent == late \in {"other","linked","cumulative"} => verdict = (IF Defect THEN "changes" ELSE "incomplete")
Narrow == late \in {"separate","last"} => verdict = "incomplete"
Support == assessed = (late \in ({"clear","gap","corroborated","separate","againLost"} \cup Scoped \cup LastReceipt \cup ClaimStages))
ExpectedCases == CASE late \in ({"repair","narrowed","different","joint","newTarget"} \cup LastReceipt) -> {"two","quantity"}
                    [] late = "repeat" -> {}
                    [] late \in {"againLost","reuseLost"} -> {"quantity"}
                    [] OTHER -> Cases
Attribution == CASE late \in {"supplement","addedReuse"} -> backing = {"original"}
                 [] late = "oldFirst" -> backing = {"extra"}
                 [] late \in Corrections \cup LastReceipt -> backing = {}
                 [] OTHER -> TRUE
CaseFidelity == late \in (Scoped \cup {"againLost"} \cup LastReceipt) => CasesNow = ExpectedCases
CaseVerdict == late \in (Scoped \cup {"againLost"} \cup LastReceipt) => verdict = "incomplete"
Retained == reportError => verdict # "open"
Current == ~old
Settles == <>(phase = "report" \/ (phase = "retry" /\ ~same))
Recover == ~(interrupted /\ phase = "report" /\ late = "clear" /\ verdict = "ready" /\ proof = "reused" /\ finding = "rejected")
Negative == ~(phase = "report" /\ verdict = "changes" /\ finding = "introduced" /\ proof = "missing" /\ reportError /\ late = "gap")
Revoke == ~(phase = "report" /\ late = "withdrawn" /\ finding = "introduced" /\ proof = "direct")
Survive == ~(phase = "report" /\ late = "corroborated" /\ verdict = "changes" /\ finding = "confirmed")
Shared == ~(phase = "report" /\ late = "withdrawn" /\ Defect /\ ~assessed)
Remaining == ~(phase = "report" /\ late = "other" /\ verdict = "changes" /\ ~assessed)
Distinct == ~(phase = "report" /\ late = "separate" /\ Defect /\ assessed)
Chain == ~(phase = "report" /\ late = "linked" /\ ~assessed /\ proof = "reused")
Last == ~(phase = "report" /\ late = "last" /\ Defect /\ ~assessed)
Partial == ~(phase = "report" /\ late = "repair" /\ "quantity" \in CasesNow)
Narrowed == ~(phase = "report" /\ late = "narrowed" /\ "refusal" \notin CasesNow)
Attested == ~(phase = "report" /\ late = "sufficient" /\ "refusal" \in CasesNow)
Repeated == ~(phase = "report" /\ late = "againLost" /\ CasesNow = {"quantity"})
Supplement == ~(phase = "report" /\ late = "supplement" /\ "refusal" \in CasesNow)
Changed == ~(phase = "report" /\ late = "different" /\ "refusal" \notin CasesNow)
First == ~(phase = "report" /\ late = "oldFirst" /\ "refusal" \in CasesNow)
Second == ~(phase = "report" /\ late = "retireOriginal" /\ "refusal" \notin CasesNow)
Reverse == ~(phase = "report" /\ late = "retireExtra" /\ "refusal" \notin CasesNow)
Overlap == ~(phase = "report" /\ late = "firstLoss" /\ backing = Proofs \ {"repair","fresh"}
             /\ Extra \notin coverage /\ Sibling \in coverage /\ PanelMet)
Alternate == ~(phase = "report" /\ late = "firstLoss" /\ Extra \in coverage /\ ~PanelMet)
Successive == ~(phase = "report" /\ late = "nextLoss" /\ Extra \notin coverage
                /\ Observed \notin coverage /\ Sibling \in coverage /\ ~PanelMet)
Blanket == ~(phase = "report" /\ late = "firstLoss" /\ "left" \in backing
             /\ Joint \notin coverage /\ Mapped \in coverage /\ PanelMet)
Late == ~(phase = "report" /\ late = "exposure" /\ finding = "clean" /\ proof = "direct")
=============================================================================
