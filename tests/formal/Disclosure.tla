--------------------------- MODULE Disclosure -----------------------------
EXTENDS Naturals
CONSTANT Guard
VARIABLES phase, staged, targeted, prior, fresh, compared, leak, stale,
          proof, defect, scope, verdict
vars == <<phase,staged,targeted,prior,fresh,compared,leak,stale,
          proof,defect,scope,verdict>>

Init == /\ phase = "order" /\ staged \in BOOLEAN /\ targeted \in BOOLEAN
        /\ prior \in BOOLEAN /\ fresh \in BOOLEAN
        /\ compared = FALSE /\ leak = FALSE /\ stale = FALSE
        /\ proof = FALSE /\ defect = FALSE /\ verdict = "open" /\ scope = "none"

Assign == /\ phase = "order" /\ (~prior \/ fresh \/ Guard = "reuse")
          /\ phase' = "inspect"
          /\ UNCHANGED <<staged,targeted,prior,fresh,compared,leak,stale,proof,defect,scope,verdict>>
Freeze == /\ phase = "inspect" /\ ~stale
          /\ phase' = "frozen" /\ proof' \in BOOLEAN /\ defect' \in BOOLEAN
          /\ UNCHANGED <<staged,targeted,prior,fresh,compared,leak,stale,scope,verdict>>
Compare == /\ staged \/ Guard = "blind"
           /\ phase = "frozen" \/ (Guard = "early" /\ phase = "inspect")
           /\ ~compared /\ ~stale
           /\ compared' = TRUE
           /\ UNCHANGED <<phase,staged,targeted,prior,fresh,leak,stale,proof,defect,scope,verdict>>
Exposure == /\ phase \in {"inspect","frozen"} /\ ~leak /\ leak' = TRUE
            /\ UNCHANGED <<phase,staged,targeted,prior,fresh,compared,stale,proof,defect,scope,verdict>>
Move == /\ phase \in {"inspect","frozen","decision"} /\ ~stale /\ stale' = TRUE
        /\ UNCHANGED <<phase,staged,targeted,prior,fresh,compared,leak,proof,defect,scope,verdict>>
Judge == /\ phase = "frozen" /\ ~stale /\ (compared = staged \/ Guard = "skip")
         /\ phase' = "decision"
         /\ verdict' = IF leak /\ Guard # "exposure" THEN "incomplete"
                 ELSE IF defect THEN "changes"
                 ELSE IF proof \/ Guard = "gap" THEN "ready" ELSE "incomplete"
         /\ scope' = IF targeted /\ Guard # "promote" THEN "narrow" ELSE "all"
         /\ UNCHANGED <<staged,targeted,prior,fresh,compared,leak,stale,proof,defect>>
Publish == /\ phase = "decision" /\ (~stale \/ Guard = "drift")
           /\ phase' = "report"
           /\ UNCHANGED <<staged,targeted,prior,fresh,compared,leak,stale,proof,defect,scope,verdict>>
Next == Assign \/ Freeze \/ Compare \/ Exposure \/ Move \/ Judge \/ Publish
Blocked == stale \/ (phase = "order" /\ prior /\ ~fresh)
Spec == Init /\ [][Next \/ UNCHANGED vars]_vars /\ WF_vars(Next)

Separation == phase # "order" /\ prior => fresh
Order == compared => staged /\ phase \in {"frozen","decision","report"}
Adequate == verdict = "ready" => ~leak /\ ~defect /\ proof
Limited == targeted => scope # "all"
Challenge == phase \in {"decision","report"} => compared = staged
Current == phase = "report" => ~stale
Settles == <>(Blocked \/ phase = "report")
Narrow == ~(phase = "report" /\ prior /\ fresh /\ ~staged /\ targeted /\ verdict = "ready")
Broad == ~(phase = "report" /\ staged /\ ~targeted /\ verdict = "changes")
Adverse == ~(phase = "report" /\ leak /\ verdict = "incomplete" /\ proof)
=============================================================================
