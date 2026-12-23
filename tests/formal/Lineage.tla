----------------------------- MODULE Lineage -----------------------------
EXTENDS Naturals, FiniteSets
CONSTANT Guard
\* Start with a pass. Revise twice. "events" depends on "dismiss".
Roles == {"reviewer","verifier"}
Cases == {"dismiss","events","style"}
Keys == Roles \X Cases
Inputs == {"state","handler","fixture","consumer","css","notes"}
Direct(k) == CASE k[2] = "dismiss" -> {"state"}
               [] k[2] = "events" -> {"handler", IF k[1] = "reviewer" THEN "consumer" ELSE "fixture"}
               [] OTHER -> {"css"}
Uses(k) == Direct(k) \cup (IF k[2] = "events" THEN {"state"} ELSE {})
Initial == [k \in Keys |-> 1]
VARIABLES delta, attempt, best, origin, spent, starts, stopped
vars == <<delta,attempt,best,origin,spent,starts,stopped>>
Init == /\ delta \in [2..3 -> Inputs]
        /\ attempt = 1 /\ best = 1 /\ origin = Initial
        /\ spent = 1 /\ starts = 1 /\ stopped = FALSE

\* The decision uses the previous compact basis. The oracle below checks
\* the entire edit sequence independently, including a rejected third attempt.
Relevant(k) == CASE Guard = "parent" -> Direct(k)
                 [] Guard = "foreign" -> Uses(<<"reviewer",k[2]>>)
                 [] OTHER -> Uses(k)
Fresh(i) == {k \in Keys : delta[i] \in Relevant(k)}
Mixed == \E k \in Keys : origin[k] < best
Advance(ok) ==
    LET i == attempt+1
        changed == Fresh(i)
        charge == IF changed = {} THEN 0 ELSE 1
        examine == IF \E k \in changed : k[1] = "verifier" THEN 1 ELSE 0
    IN /\ ~stopped /\ attempt < 3 /\ (ok \/ (i = 3 /\ changed # {}))
       /\ ~(Guard = "stall" /\ Mixed)
       /\ attempt' = i /\ stopped' = (i = 3)
       /\ best' = IF ok THEN i ELSE IF Guard = "forget" THEN 1 ELSE best
       /\ spent' = IF ~ok /\ Guard = "refund" THEN spent ELSE spent + charge
       /\ starts' = starts + examine
       /\ origin' = IF ~ok THEN origin ELSE
             [k \in Keys |-> IF k \in changed THEN i ELSE
                             IF Guard = "rewrite" THEN i ELSE origin[k]]
       /\ UNCHANGED delta

Expected(k) == IF best = 3 /\ delta[3] \in Uses(k) THEN 3 ELSE
               IF best >= 2 /\ delta[2] \in Uses(k) THEN 2 ELSE 1
Triggered(i,roles) == \E k \in Keys : k[1] \in roles /\ delta[i] \in Uses(k)
Cost(roles) == 1 + Cardinality({i \in 2..attempt : Triggered(i,roles)})
Next == Advance(TRUE) \/ Advance(FALSE)
Safe == /\ best = attempt \/ (attempt = 3 /\ best = 2)
        /\ \A k \in Keys : origin[k] = Expected(k)
        /\ spent = Cost(Roles) /\ starts = Cost({"verifier"})
        /\ starts <= spent /\ spent <= 3
        /\ (~stopped => ENABLED Advance(TRUE))
Spec == Init /\ [][Next \/ UNCHANGED vars]_vars /\ WF_vars(Next)
Completes == <>stopped
============================================================================
