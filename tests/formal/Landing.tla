----------------------------- MODULE Landing -----------------------------
EXTENDS Naturals
CONSTANT Guard
\* An accepted worker order for one exact preview. Git verifies the refs
\* atomically with a unique receipt. The controller serializes grant changes.
VARIABLES phase, tip, basis, target, permission, vote, alive, count, receipt, valid
vars == <<phase,tip,basis,target,permission,vote,alive,count,receipt,valid>>
Init == /\ phase = "prepared" /\ tip = 0 /\ basis = 0 /\ target = "parent"
        /\ permission = TRUE /\ vote = FALSE /\ alive = TRUE
        /\ count = 0 /\ receipt = FALSE /\ valid = TRUE
Eligible == tip = basis /\ target = "parent" /\ permission /\ vote /\ alive
Review == /\ phase = "prepared" /\ ~vote /\ vote' = TRUE
          /\ UNCHANGED <<phase,tip,basis,target,permission,alive,count,receipt,valid>>
Order == /\ phase = "prepared" /\ (vote \/ Guard = "self")
         /\ phase' = "ordered"
         /\ UNCHANGED <<tip,basis,target,permission,vote,alive,count,receipt,valid>>
Move == /\ phase \in {"prepared","ordered","checked","lost"} /\ tip < 3
        /\ tip' = tip + 1
        /\ UNCHANGED <<phase,basis,target,permission,vote,alive,count,receipt,valid>>
Squash == /\ target = "parent" /\ phase \in {"prepared","ordered","checked"}
          /\ target' = "obsolete"
          /\ UNCHANGED <<phase,tip,basis,permission,vote,alive,count,receipt,valid>>
Refresh == /\ phase = "prepared" /\ tip # basis /\ basis' = tip /\ vote' = FALSE
           /\ UNCHANGED <<phase,tip,target,permission,alive,count,receipt,valid>>
Withdraw == /\ phase = "ordered" /\ permission /\ permission' = FALSE
            /\ UNCHANGED <<phase,tip,basis,target,vote,alive,count,receipt,valid>>
Pause == /\ phase = "ordered" /\ alive /\ alive' = FALSE
         /\ UNCHANGED <<phase,tip,basis,target,permission,vote,count,receipt,valid>>
Check == /\ phase = "ordered" /\ (permission \/ Guard = "grant")
         /\ (alive \/ Guard = "pause") /\ target = "parent" /\ tip = basis
         /\ phase' = "checked"
         /\ UNCHANGED <<tip,basis,target,permission,vote,alive,count,receipt,valid>>
Effect == /\ phase = "checked" /\ (tip = basis \/ Guard = "tip")
          /\ (target = "parent" \/ Guard = "obsolete")
          /\ valid' = Eligible /\ count' = 1 /\ receipt' = TRUE /\ phase' = "landed"
          /\ UNCHANGED <<tip,basis,target,permission,vote,alive>>
Reject == /\ phase \in {"checked","ordered"} /\ ~Eligible /\ phase' = "refused"
          /\ UNCHANGED <<tip,basis,target,permission,vote,alive,count,receipt,valid>>
Lose == /\ phase = "landed" /\ phase' = "lost"
        /\ UNCHANGED <<tip,basis,target,permission,vote,alive,count,receipt,valid>>
Observe == /\ phase \in {"landed","lost"} /\ receipt
           /\ phase' = IF tip = basis \/ Guard = "stale" THEN "observed"
                       ELSE IF Guard = "abandon" THEN "refused" ELSE "historical"
           /\ count' = IF Guard = "repeat" /\ phase = "lost" THEN 2 ELSE count
           /\ UNCHANGED <<tip,basis,target,permission,vote,alive,receipt,valid>>
Service == Review \/ Order \/ Check \/ Effect \/ Reject \/ Observe
Next == Service \/ Move \/ Squash \/ Refresh \/ Withdraw \/ Pause \/ Lose \/ UNCHANGED vars
Spec == Init /\ [][Next]_vars /\ WF_vars(Service)
Current == valid
Once == count = (IF receipt THEN 1 ELSE 0)
Recovered == /\ (phase = "observed" => tip = basis)
             /\ (phase = "refused" => ~receipt)
             /\ (phase = "historical" => receipt /\ tip # basis)
Resolved == <>(phase \in {"refused","observed","historical"})
History == ~(phase = "historical" /\ basis = 2 /\ tip = 3)
Witness == ~(phase = "lost" /\ tip = 2 /\ basis = 2)
Diagram == tip <= 1
============================================================================
