------------------------------ MODULE Stack -------------------------------
EXTENDS FiniteSets
CONSTANT Guard
P == "parent"
N == "nested"
U == "parallel"
Work == {P,N,U}
Events == {"rules","main","parentHead","childHead","parentPreview","childPreview","squash","unrelated"}
Needs == [o \in Work |-> CASE o=P -> {"rules","main","parentHead","parentPreview"}
                           [] o=N -> {"rules","parentHead","childHead","childPreview","squash"}
                           [] OTHER -> {"main","rules"}]
Expected(e) == {o \in Work : e \in Needs[o]}
Affected(e) == CASE e="rules" -> Work
                 [] e="main" -> {P,U}
                 [] e="parentHead" -> {P,N}
                 [] e="parentPreview" -> {P}
                 [] e \in {"childHead","childPreview","squash"} -> {N}
                 [] OTHER -> {}
VARIABLES phase, requester, event, blocked, historical
vars == <<phase,requester,event,blocked,historical>>
Init == /\ phase="accepted" /\ requester \in Work /\ event \in Events
        /\ blocked={} /\ historical=Work
Observe == /\ phase="accepted"
           /\ phase'="observed"
           /\ blocked'=CASE Guard="same" -> Affected(event) \cap (IF requester=N THEN {N} ELSE {P,U})
                          [] Guard="skip" /\ requester \notin Affected(event) -> {}
                          [] Guard="global" -> Work
                          [] Guard="policy" /\ event="rules" -> {requester}
                          [] OTHER -> Affected(event)
           /\ historical'=IF Guard="erase" THEN Work \ blocked' ELSE historical
           /\ UNCHANGED <<requester,event>>
Repeat == /\ phase="observed" /\ phase'="settled"
          /\ UNCHANGED <<requester,event,blocked,historical>>
Service == Observe \/ Repeat
Spec == Init /\ [][Service \/ UNCHANGED vars]_vars /\ WF_vars(Service)
Immediate == phase # "accepted" => Expected(event) \subseteq blocked
Selective == blocked \subseteq Expected(event)
Retains == historical=Work
Stable == <>(phase="settled")
Stacked == ~(phase="settled" /\ requester=P /\ event="parentHead" /\ blocked={P,N})
Shared == ~(phase="observed" /\ requester=P /\ event="rules" /\ blocked=Work)
Other == ~(phase="observed" /\ requester=P /\ event="childPreview" /\ blocked={N})
=============================================================================
