-------------------------- MODULE Correction --------------------------
EXTENDS Naturals, FiniteSets
CONSTANT Guard
\* Revision 2 earned both judgments with the last allowances. Its own
\* validation is independent of the outcome of the repair in revision 3.
Roles == {"reviewer","verifier"}
VARIABLES phase, held, support, suite, selected, rounds, starts, touched,
          earlier, base, grant
fixed == <<earlier, base, touched>>
vars == <<phase,held,support,suite,selected,rounds,starts,grant,fixed>>
Protected == earlier \cup {2}
Best == IF base = "passed" THEN {2} ELSE earlier
Init == /\ earlier \in {{},{1}}
        /\ base \in {"passed","pending","failed","unavailable"}
        /\ phase = "improved" /\ held = Protected /\ support = {}
        /\ suite = "pending" /\ selected = 0 /\ rounds = 2 /\ starts = 2
        /\ touched \in SUBSET Roles /\ grant = FALSE
Grant == /\ phase = "improved" /\ (Guard # "refuse")
         /\ phase' = "editing" /\ grant' = TRUE
         /\ held' = IF Guard = "drop" THEN {2} ELSE held
         /\ UNCHANGED <<support,suite,selected,rounds,starts,fixed>>
Submit == /\ phase = "editing" /\ (touched = {} \/ Guard = "weaken")
          /\ phase' = "comparing" /\ held' = held \cup {3} /\ grant' = FALSE
          /\ UNCHANGED <<support,suite,selected,rounds,starts,fixed>>
Compare == /\ phase = "comparing"
           /\ \E role \in Roles \ support : support' = support \cup {role}
           /\ starts' = IF Guard = "charge" THEN starts + 1 ELSE starts
           /\ UNCHANGED <<phase,held,suite,selected,rounds,grant,fixed>>
Validate == /\ phase = "comparing" /\ suite = "pending"
            /\ suite' \in {"passed","failed"}
            /\ UNCHANGED <<phase,held,support,selected,rounds,starts,grant,fixed>>
Reassess == /\ (phase = "editing" \/ (phase = "comparing" /\ suite = "failed"))
            /\ phase' = "exhausted" /\ grant' = (Guard = "renew")
            /\ held' = IF Guard = "downgrade" THEN earlier ELSE Best
            /\ rounds' = IF Guard = "refund" THEN 1 ELSE rounds
            /\ UNCHANGED <<support,suite,selected,starts,fixed>>
Choose(i) == /\ phase \in {"editing","comparing","exhausted"}
             /\ i \in held
             /\ (i \in Best \/ (i = 2 /\ Guard = "failedBase") \/
                 (i = 3 /\ (support = Roles \/ Guard = "single")
                         /\ (suite = "passed" \/ Guard = "unchecked")))
             /\ phase' = "approved" /\ selected' = i /\ grant' = FALSE
             /\ held' = IF Guard = "leak" THEN held ELSE {i}
             /\ UNCHANGED <<support,suite,rounds,starts,fixed>>
Next == Grant \/ Submit \/ Compare \/ Validate \/ Reassess \/ (\E i \in 1..3 : Choose(i))
Safe == /\ starts = 2 /\ rounds = 2
        /\ (phase = "improved" => ENABLED Grant)
        /\ (grant = (phase = "editing"))
        /\ (phase \in {"editing","comparing"} => Protected \subseteq held)
        /\ (phase = "comparing" => touched = {})
        /\ (phase = "exhausted" => held = Best)
        /\ (phase = "approved" => held = {selected})
        /\ (selected = 1 => earlier = {1} /\ base # "passed")
        /\ (selected = 2 => base = "passed")
        /\ (selected = 3 => support = Roles /\ suite = "passed" /\ touched = {})
        /\ (phase = "comparing" /\ support = Roles /\ suite = "passed" => ENABLED Choose(3))
Spec == Init /\ [][Next \/ UNCHANGED vars]_vars /\ WF_vars(Next)
Completes == <>(phase = "approved" \/ (phase = "exhausted" /\ Best = {}))
=============================================================================
