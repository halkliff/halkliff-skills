--------------------------- MODULE Visibility ---------------------------
\* One selected local proposal, two owners, a controller and a blind reader.
\* Hold and damage affect the demonstrated outcome. Age refers to the queue.
\* Withdrawal changes the configured route. Correction replaces a recalled
\* proposal only, without any downstream reliance or change to run status.
\* Each run changes one material input after the initial view.
CONSTANT Guard
Audiences == {"controller","lead","other","blind","worker"}
Changes == {"correct","withdraw","replace","damage","hold","disable","age","terminate"}
VARIABLES actor, event, phase, proof, recalled, details, stale, starts, shown
vars == <<actor,event,phase,proof,recalled,details,stale,starts,shown>>
Init == /\ actor \in Audiences /\ event \in Changes
        /\ phase="initial" /\ proof=TRUE /\ recalled=FALSE /\ details=FALSE
        /\ stale=FALSE /\ starts=0 /\ shown=FALSE
\* A demonstrated upstream result and a separate task with a live worker.
\* The saved dashboard contains state and custody, never the memory content.
Move == /\ phase="initial" /\ phase'="changed"
        /\ proof'= (event \notin {"damage","hold"})
        /\ UNCHANGED <<actor,event,recalled,details,stale,starts,shown>>
Read == /\ phase="changed" /\ phase'="viewed"
        /\ details'=(actor \in {"controller","lead"} \/ Guard="leak")
        /\ recalled'=(actor="worker" /\ (event # "correct" \/ Guard="prior")
           /\ (event # "withdraw" \/ Guard="role")
           /\ (event \notin {"terminate","replace"} \/ Guard="owner")
           /\ (event # "disable" \/ Guard="off"))
        /\ shown'=(actor \notin {"blind","worker"} /\ (proof \/ Guard="trust"))
        /\ starts'=IF Guard="restart" THEN 1 ELSE starts
        /\ stale'=(event \in {"replace","damage","hold","age","terminate","withdraw"} /\ Guard # "cache")
        /\ UNCHANGED <<actor,event,proof>>
Repeat == /\ phase="viewed" /\ phase'="settled"
          /\ UNCHANGED <<actor,event,proof,recalled,details,stale,starts,shown>>
Serve == Move \/ Read \/ Repeat
Spec == Init /\ [][Serve \/ UNCHANGED vars]_vars /\ WF_vars(Serve)
NoDispatch == starts=0
Private == details => actor \in {"lead","controller"}
Active == recalled => (actor="worker" /\ event \in {"hold","age","damage"})
Grounded == shown => (proof /\ actor \in {"lead","controller","other"})
After == phase \in {"settled","viewed"}
Fresh == After => (stale = (event \notin {"correct","disable"}))
Completes == <>(phase="settled")
Changed == ~(After /\ actor="controller" /\ event="damage" /\ stale /\ ~shown)
Recall == ~(After /\ actor="worker" /\ event="age" /\ recalled)
Public == ~(After /\ actor="other" /\ event="replace" /\ shown /\ ~details)
=============================================================================
