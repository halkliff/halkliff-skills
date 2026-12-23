----------------------- MODULE ReleaseEvidence -----------------------
EXTENDS RequirementEvidence

\* Release after an independent delivery even if the verdict was adverse.
VARIABLES delivered, private, claim
Begin == Init /\ delivered=FALSE /\ private=TRUE /\ claim=FALSE
Run == /\ Next /\ UNCHANGED <<delivered,private>> /\ claim'=(~delivered /\ phase'="report" /\ shownCase')
Release == /\ phase="report" /\ ~delivered /\ delivered'=TRUE /\ private'=FALSE
           /\ claim'=(Guard="surrogate" /\ claim) /\ UNCHANGED vars
Step == Run \/ Release
Safe == /\ CaseCredit /\ Exact /\ Current /\ (claim => private /\ support=Needs)
        /\ (delivered => ~private /\ ~claim)
Check == Begin /\ [][Step]_<<vars,delivered,private,claim>>
============================================================
