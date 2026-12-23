------------------------ MODULE Improvement ------------------------
EXTENDS Naturals, FiniteSets
CONSTANT Guard
\* One earlier delivery and one rival. Each role scores overall and one criterion.
Roles == {"review", "verification"}
Marks == [1..2 -> 8..9]
Prior == [r \in Roles |-> IF r="review" THEN <<8,9>> ELSE <<9,8>>]
VARIABLES stage, assessments, scores, held, checks, objection, spent, budget, capacity, live, pins
vars == <<stage, assessments, scores, held, checks, objection, spent, budget, capacity, live, pins>>
Original == {"head","preview"}
Init == /\ stage="passed" /\ assessments={} /\ held=TRUE
        /\ scores=Prior /\ checks \in BOOLEAN /\ objection \in BOOLEAN
        /\ spent={} /\ budget \in SUBSET Roles
        /\ capacity \in SUBSET {"time","units"} /\ live=Original /\ pins={}
Start == /\ stage="passed" /\ (budget=Roles \/ Guard="overspend")
         /\ (capacity={"time","units"} \/ Guard="emptyPool")
         /\ pins'=CASE Guard="unreachable" -> {} [] Guard="squash" -> {"preview"} [] OTHER -> Original
         /\ live'={}
         /\ stage'="trying" /\ held'=(Guard # "early")
         /\ UNCHANGED <<checks,objection,spent,budget,scores,assessments,capacity>>
Judge == /\ stage="trying"
         /\ \E r \in Roles \ assessments, m \in Marks :
             /\ scores'=[scores EXCEPT ![r]=m]
             /\ assessments'=assessments \cup {r}
             /\ spent'=spent \cup {r}
         /\ UNCHANGED <<stage,held,checks,objection,budget,capacity,pins,live>>
Preserved == \A r \in Roles, i \in 1..2 : scores[r][i]>=Prior[r][i]
Promote == /\ stage="trying" /\ assessments=Roles /\ ~objection
           /\ (checks \/ Guard="unchecked")
           /\ (Preserved \/ Guard="floor")
           /\ stage'="promoted" /\ held'=FALSE /\ pins'={} /\ live'={}
           /\ UNCHANGED <<checks,objection,spent,budget,scores,assessments,capacity>>
Keep == /\ stage \in {"passed","trying"} /\ held /\ stage'="original"
        /\ live'=Original /\ pins'={}
        /\ UNCHANGED <<held,checks,objection,spent,budget,scores,assessments,capacity>>
Step == Start \/ Judge \/ Promote \/ Keep
        \/ (stage \in {"promoted","original"} /\ UNCHANGED vars)
Safe == /\ spent \subseteq budget /\ spent=assessments
        /\ (stage # "promoted" => held /\ Original \subseteq (live \cup pins))
        /\ (stage="trying" => capacity={"time","units"})
        /\ (stage \in {"promoted","original"} => pins={})
        /\ (stage="promoted" => assessments=Roles /\ checks /\ ~objection /\ Preserved)
Check == Init /\ [][Step]_vars
====================================================================
