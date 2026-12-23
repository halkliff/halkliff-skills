------------------------- MODULE RequirementEvidence -------------------------
EXTENDS TLC
CONSTANTS Guard, Focus
VARIABLES phase, initial, amendment, rated, support, adverse, first, row,
          neighbor, dimension, overall, published, shownDimension, shownOverall,
          firstCase, caseScore, derived, sibling, shownCase, shownDerived
vars == <<phase,initial,amendment,rated,support,adverse,first,row,
          neighbor,dimension,overall,published,shownDimension,shownOverall,
          firstCase,caseScore,derived,sibling,shownCase,shownDerived>>

\* The whole requirement and one assigned case each support a score and a dependent score.
\* A receipt for the supported sibling case is present throughout. It cannot prove this case.
Needs == {"receipt","match","challenge","result"}
Statuses == {"met","unmet","unverified"}
Proposal == IF amendment = "keep" THEN initial ELSE amendment
Init == /\ phase = "draft" /\ initial \in Statuses
        /\ amendment \in IF Focus THEN {"keep"} ELSE Statuses \cup {"keep"}
        /\ rated \in IF Focus THEN {TRUE} ELSE BOOLEAN
        /\ support \in SUBSET Needs
        /\ adverse = (amendment = "unmet")
        /\ first = "none" /\ row = initial /\ neighbor = "met"
        /\ dimension = rated /\ overall = TRUE /\ published = "none" /\ shownDimension = FALSE /\ shownOverall = FALSE
        /\ firstCase = FALSE /\ caseScore = TRUE /\ derived = TRUE /\ sibling = TRUE
        /\ shownCase = FALSE /\ shownDerived = FALSE

CaseProof(s) == /\ "receipt" \in s /\ "match" \in s
                /\ "result" \in s /\ "challenge" \in s

\* Adverse proof comes from independent adjudication. A pending failure is not confirmed.
Credit(s, bad) ==
    IF bad THEN IF Guard = "hideFailure" THEN "unverified" ELSE "unmet"
    ELSE IF Proposal # "met" THEN "unverified"
    ELSE IF CaseProof(s)
         \/ (Guard = "waive" /\ Needs \ {"challenge"} \subseteq s)
         \/ (Guard = "borrow" /\ Needs \ {"receipt"} \subseteq s)
         THEN "met" ELSE "unverified"

Decide == /\ phase = "draft" /\ phase' = "decided"
          /\ row' = IF Guard = "freeze" THEN row ELSE Credit(support,adverse)
          /\ first' = row'
          /\ caseScore' = ((CaseProof(support) /\ (Guard # "dropNarrow" \/ row' = "met"))
                \/ (Guard = "unconfirmed" /\ Needs \ {"challenge"} \subseteq support))
          /\ firstCase' = caseScore'
          /\ derived' = (caseScore' \/ Guard = "caseLink")
          /\ sibling' = (Guard # "spillCase" \/ caseScore')
          /\ UNCHANGED <<shownCase,shownDerived>>
          /\ dimension' = (rated /\ (row' # "unverified" \/ Guard = "dependent"
                 \/ (Guard = "transition" /\ row = "unverified" /\ amendment = "keep")))
          /\ overall' = (dimension' \/ Guard = "indirect")
          /\ neighbor' = IF Guard = "spill" THEN row' ELSE neighbor
          /\ UNCHANGED <<initial,amendment,rated,adverse,support,published,shownDimension,shownOverall>>

Recheck == /\ phase = "decided" /\ phase' = "updated"
           /\ support' \in SUBSET support
           /\ adverse' \in IF adverse THEN BOOLEAN ELSE {FALSE}
           /\ row' = IF Guard = "stale" THEN row ELSE Credit(support',adverse')
           /\ dimension' = (dimension /\ (row' # "unverified" \/ Guard = "standing"))
           /\ overall' = dimension'
           /\ caseScore' = (caseScore /\ (CaseProof(support') \/ Guard = "retainCase"))
           /\ derived' = IF Guard = "retainLink" THEN derived ELSE caseScore'
           /\ UNCHANGED <<firstCase,sibling,shownCase,shownDerived>>
           /\ UNCHANGED <<initial,amendment,rated,first,neighbor,published,shownDimension,shownOverall>>

Publish == /\ phase \in {"decided","updated"} /\ phase' = "report"
           /\ published' = IF Guard = "old" THEN first ELSE row
           /\ shownDimension' = dimension /\ shownOverall' = overall
           /\ shownCase' = IF Guard = "oldCase" THEN firstCase ELSE caseScore
           /\ shownDerived' = derived
           /\ UNCHANGED <<firstCase,caseScore,derived,sibling>>
           /\ UNCHANGED <<initial,amendment,rated,support,adverse,first,row,neighbor,dimension,overall>>
Done == phase = "report" /\ UNCHANGED vars
Next == Decide \/ Recheck \/ Publish \/ Done
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

Positive == (amendment = "met" \/ (amendment = "keep" /\ initial = "met")) /\ support = Needs
Exact == phase # "draft" =>
    /\ (row = "met") = Positive
    /\ (row = "unmet") = adverse
    /\ (row = "unverified") = (~adverse /\ ~Positive)
Current == phase # "draft" =>
    /\ neighbor = "met"
    /\ dimension = (rated /\ (adverse \/ Positive))
    /\ overall = dimension
    /\ (phase = "report" => (published = row /\ shownDimension = dimension /\ shownOverall = overall))
CaseCredit == phase # "draft" =>
    /\ caseScore = (support = Needs)
    /\ derived = caseScore
    /\ sibling
    /\ (phase = "report" => (shownCase = caseScore /\ shownDerived = derived))
Settles == <>(phase = "report")
Narrow == ~(phase = "report" /\ row = "unverified" /\ caseScore /\ derived /\ ~overall)
Unchallenged == ~(phase = "report" /\ ~firstCase /\ support = Needs \ {"challenge"} /\ ~shownCase)
LostChallenge == ~(phase = "report" /\ firstCase /\ support = Needs \ {"challenge"}
                   /\ ~shownCase /\ ~shownDerived /\ sibling)
SeparateFailure == ~(phase = "report" /\ firstCase /\ adverse /\ ~shownCase /\ overall)
Missing == ~(phase = "report" /\ support = {} /\ row = "unverified" /\ first = row)
Lost == ~(phase = "report" /\ first = "met" /\ row = "unverified" /\ support = {})
Adverse == ~(phase = "report" /\ support = {} /\ row = "unmet" /\ overall)
InitiallyUnknown == ~(phase = "report" /\ initial = "unverified" /\ amendment = "keep"
                      /\ rated /\ support = {} /\ ~overall)
Corrected == ~(phase = "report" /\ initial = "unverified" /\ amendment = "met" /\ overall)
Retracted == ~(phase = "report" /\ first = "unmet" /\ row = "unverified" /\ rated /\ ~overall)
Unscored == ~(phase = "report" /\ row = "met" /\ ~rated /\ ~overall)
=============================================================================
