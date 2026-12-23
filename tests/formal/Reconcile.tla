----------------------------- MODULE Reconcile -----------------------------
EXTENDS Naturals
CONSTANT Guard
\* A and B were integrated, C has prepared a write using B. An unrelated
\* exhausted outcome has one spent round. One subscriber needs a wake.
VARIABLES stage, pause, expects, result, defaultCap, allowed, wake, accounted
chain == <<stage,pause,expects,result>>
limits == <<defaultCap,allowed>>
mail == <<wake,accounted>>
vars == <<chain,limits,mail>>
Init == /\ stage = "joined" /\ pause = "clear" /\ expects = 1 /\ result = "none"
        /\ defaultCap = 1 /\ allowed = 1 /\ wake = "pending" /\ accounted = FALSE

Hold == /\ stage = "joined" /\ pause = "clear" /\ pause' = "held"
        /\ UNCHANGED <<stage,expects,result,limits,mail>>
Resume == /\ pause = "held" /\ pause' = "released"
          /\ UNCHANGED <<stage,expects,result,limits,mail>>
Publish == /\ result = "none" /\ stage = "joined"
           /\ (pause # "held" \/ Guard = "oneHop")
           /\ result' = IF pause = "held" THEN "invalid" ELSE "current"
           /\ UNCHANGED <<stage,pause,expects,limits,mail>>
Retire == /\ stage = "joined" /\ pause # "held" /\ stage' = "retired"
          /\ UNCHANGED <<pause,expects,result,limits,mail>>
Correct == /\ stage = "retired" /\ stage' = "blocked"
           /\ UNCHANGED <<pause,expects,result,limits,mail>>
Reopen == /\ stage = "blocked" /\ Guard # "closed"
          /\ stage' = "review" /\ expects' = IF Guard = "obsolete" THEN 1 ELSE 2
          /\ UNCHANGED <<pause,result,limits,mail>>
Recheck == /\ stage = "review" /\ stage' = "fresh"
           /\ UNCHANGED <<pause,expects,result,limits,mail>>
Defaults == /\ defaultCap = 1 /\ defaultCap' = 3
            /\ allowed' = IF Guard = "reset" THEN 3 ELSE allowed
            /\ UNCHANGED <<chain,mail>>
Settle == /\ ~accounted /\ accounted' = TRUE /\ UNCHANGED <<chain,limits,wake>>
Deliver == /\ wake = "pending" /\ (accounted \/ Guard = "early")
           /\ wake' = "sent" /\ UNCHANGED <<chain,limits,accounted>>
Lose == /\ wake = "sent" /\ wake' = "lost" /\ UNCHANGED <<chain,limits,accounted>>
Read == /\ wake = "lost" /\ Guard # "forgotten" /\ wake' = "recovered"
        /\ UNCHANGED <<chain,limits,accounted>>
Ack == /\ wake \in {"sent","recovered"} /\ wake' = "confirmed"
       /\ UNCHANGED <<chain,limits,accounted>>

Service == Reopen \/ Recheck \/ Read
Next == Hold \/ Resume \/ Publish \/ Retire \/ Correct \/ Service
        \/ Defaults \/ Settle \/ Deliver \/ Lose \/ Ack \/ UNCHANGED vars
Spec == Init /\ [][Next]_vars /\ WF_vars(Service)
Eligible == result # "invalid"
Current == stage \in {"review","fresh"} => expects = 2
Preserved == allowed = 1
Ready == wake # "pending" => accounted
Recovery == (stage = "blocked" ~> stage = "fresh") /\ (wake = "lost" ~> wake = "recovered")
Witness == ~(stage = "fresh" /\ pause = "released" /\ result = "current"
             /\ defaultCap = 3 /\ wake = "recovered")
Diagram == defaultCap = 1
=============================================================================
