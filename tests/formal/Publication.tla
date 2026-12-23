-------------------------- MODULE Publication ------------------------------
CONSTANT Guard
VARIABLES phase, moved, sibling, known, receipt, locked, valid, signedOff, unique, wrote, released
vars == <<phase,moved,sibling,known,receipt,locked,valid,signedOff,unique,wrote,released>>

Init == /\ phase = "candidate" /\ moved = FALSE /\ sibling = TRUE
        /\ known = FALSE /\ receipt = FALSE /\ locked = FALSE /\ valid = TRUE
        /\ signedOff = FALSE /\ unique \in BOOLEAN /\ wrote = FALSE /\ released = FALSE
Move == /\ ~moved /\ (~locked \/ Guard = "unlock"
                       \/ (Guard = "earlyUnlock" /\ phase = "retiring")) /\ phase # "held"
        /\ moved' = TRUE
        /\ UNCHANGED <<phase,sibling,known,receipt,locked,valid,signedOff,unique,wrote,released>>
Land == /\ phase = "candidate" /\ ~moved
        /\ phase' = "lost" /\ receipt' = TRUE
        /\ UNCHANGED <<moved,sibling,known,locked,valid,signedOff,unique,wrote,released>>
Observe == /\ phase = "lost" /\ ~moved
           /\ phase' = "checked" /\ known' = TRUE /\ sibling' = FALSE
           /\ UNCHANGED <<moved,receipt,locked,valid,signedOff,unique,wrote,released>>
Lock == /\ phase = "checked" /\ (~moved \/ Guard = "skip")
        /\ phase' = "prepared" /\ locked' = TRUE
        /\ UNCHANGED <<moved,sibling,known,receipt,valid,signedOff,unique,wrote,released>>
Commit == /\ phase = "prepared"
          /\ phase' = "published" /\ locked' = FALSE
          /\ valid' = ~moved /\ signedOff' = TRUE
          /\ UNCHANGED <<moved,sibling,known,receipt,unique,wrote,released>>
Hold == /\ moved /\ phase \in {"candidate","lost","checked","published"}
        /\ phase' = "held" /\ signedOff' = FALSE
        /\ known' = IF Guard = "forget" THEN known ELSE receipt
        /\ sibling' = IF Guard = "single" THEN sibling ELSE FALSE
        /\ UNCHANGED <<moved,receipt,locked,valid,unique,wrote,released>>
LockRetirement == /\ phase = "published" /\ (~moved \/ Guard = "staleRetire")
                  /\ phase' = "retiring" /\ locked' = TRUE
                  /\ UNCHANGED <<moved,sibling,known,receipt,valid,signedOff,unique,wrote,released>>
FinishRetirement == /\ phase = "retiring" /\ phase' = "retired"
                    /\ locked' = FALSE /\ valid' = (valid /\ ~moved)
                    /\ UNCHANGED <<moved,sibling,known,receipt,signedOff,unique,wrote,released>>
Inspect == /\ phase = "retired"
           /\ phase' = "checked-custody" /\ wrote' = (Guard = "write")
           /\ UNCHANGED <<moved,sibling,known,receipt,locked,valid,signedOff,unique,released>>
Retire == /\ phase = "checked-custody"
          /\ phase' = "finished" /\ released' = (~unique \/ Guard = "lose")
          /\ UNCHANGED <<moved,sibling,known,receipt,locked,valid,signedOff,unique,wrote>>
Service == Land \/ Observe \/ Lock \/ Commit \/ Hold \/ LockRetirement
           \/ FinishRetirement \/ Inspect \/ Retire
Spec == Init /\ [][Move \/ Service \/ UNCHANGED vars]_vars /\ WF_vars(Service)

NoStaleCommit == valid
Historical == phase = "held" => known = receipt /\ ~signedOff
Invalidated == phase = "held" => ~sibling
Retained == released => ~unique
ReadOnly == ~wrote
Disposition == <>(phase \in {"held","finished"})
Success == ~(phase = "finished" /\ released /\ known)
Stopped == ~(phase = "held" /\ known /\ receipt)
Kept == ~(phase = "finished" /\ unique /\ ~released)
LaterMovement == ~(phase = "retired" /\ moved /\ valid)
=============================================================================
