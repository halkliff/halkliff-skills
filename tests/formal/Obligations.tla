---------------------------- MODULE Obligations -----------------------------
EXTENDS Naturals
CONSTANT Guard
\* One receiver, two updates to one topic, an indirect prerequisite hold.
VARIABLES phase, latest, pending, owed, pause, measured
vars == <<phase,latest,pending,owed,pause,measured>>
Init == /\ phase = "ready" /\ latest = 0 /\ pending = 0 /\ owed = {}
        /\ pause = "clear" /\ measured = "none"

Update == /\ latest < 2 /\ latest' = latest + 1
          /\ pending' = IF phase # "retired" \/ Guard = "zombie"
                        THEN latest + 1 ELSE pending
          /\ UNCHANGED <<phase,owed,pause,measured>>
Hold == /\ phase # "retired" /\ pause = "clear" /\ pause' = "held"
        /\ UNCHANGED <<phase,latest,pending,owed,measured>>
Resume == /\ pause = "held" /\ pause' = "released"
          /\ UNCHANGED <<phase,latest,pending,owed,measured>>
Wake == /\ phase = "ready" /\ pause # "held" /\ pending # 0
        /\ pending' = 0 /\ owed' = owed \cup {pending}
        /\ UNCHANGED <<phase,latest,pause,measured>>
Assign == /\ phase = "ready" /\ pause # "held" /\ phase' = "active"
          /\ UNCHANGED <<latest,pending,owed,pause,measured>>
Monitor == /\ phase = "active" /\ measured = "none"
           /\ (pause # "held" \/ Guard = "monitor")
           /\ measured' = pause
           /\ UNCHANGED <<phase,latest,pending,owed,pause>>
Integrate == /\ phase = "active" /\ pause # "held" /\ phase' = "integrated"
             /\ UNCHANGED <<latest,pending,owed,pause,measured>>
Ack == /\ phase # "retired" /\ \E serial \in owed : owed' = owed \ {serial}
       /\ UNCHANGED <<phase,latest,pending,pause,measured>>
Reconcile == /\ phase = "integrated" /\ pause # "held" /\ pending # 0
             /\ Guard # "noClose" /\ pending' = 0
             /\ UNCHANGED <<phase,latest,owed,pause,measured>>
Retire == /\ phase = "integrated" /\ pause # "held"
          /\ (pending = 0 \/ Guard = "dropPending")
          /\ (owed = {} \/ Guard = "abandon")
          /\ phase' = "retired"
          /\ UNCHANGED <<latest,pending,owed,pause,measured>>

Service == Assign \/ Integrate \/ Ack \/ Reconcile \/ Retire
Next == Service \/ Hold \/ Resume \/ Update \/ Wake \/ Monitor \/ UNCHANGED vars
Spec == Init /\ [][Next]_vars /\ WF_vars(Service) /\ WF_vars(Resume)
Suspended == measured # "held"
NoStranding == phase = "retired" => (pending = 0 /\ owed = {})
Progress == <>(phase = "retired")
Witness == ~(phase = "integrated" /\ owed = {1} /\ pending = 2 /\ measured = "released")
=============================================================================
