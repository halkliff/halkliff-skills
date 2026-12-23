----------------------- MODULE LiveEvidence -----------------------
EXTENDS Visibility

\* A damaged current report is a gap. Retirement removes the link itself.
VARIABLES closed, link
Begin == Init /\ closed=FALSE /\ link=FALSE
Run == /\ ~closed /\ Serve /\ UNCHANGED closed /\ link'=shown'
Close == /\ phase="settled" /\ ~closed /\ closed'=TRUE
         /\ link'=(link /\ Guard="cached") /\ UNCHANGED vars
Step == Run \/ Close \/ UNCHANGED <<vars,closed,link>>
Safe == /\ (link => proof /\ ~closed) /\ (~closed /\ ~proof => ~link)
        /\ (closed => ~link) /\ NoDispatch
Check == Begin /\ [][Step]_<<vars,closed,link>>
============================================================
