----------------------- MODULE Retarget -----------------------
EXTENDS Landing

\* A different target at the same tip still requires a fresh authorization.
VARIABLES renamed, stale
Begin == Init /\ renamed=FALSE /\ stale=FALSE
ChangeTarget == /\ ~renamed /\ phase \in {"prepared","ordered","checked"}
                /\ renamed'=TRUE /\ UNCHANGED <<vars,stale>>
Run == /\ Next /\ (phase'="landed" /\ phase#"landed" => (~renamed \/ Guard="ignoreTarget"))
       /\ stale'=(stale \/ (phase'="landed" /\ renamed)) /\ UNCHANGED renamed
Step == Run \/ ChangeTarget
Safe == /\ ~stale /\ Once /\ Current
TargetSpec == Begin /\ [][Step]_<<vars,renamed,stale>>
============================================================
