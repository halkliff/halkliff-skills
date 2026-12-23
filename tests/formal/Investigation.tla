-------------------------- MODULE Investigation --------------------------
EXTENDS Naturals, Sequences, FiniteSets
CONSTANT Guard
\* One issue. Each entry is an observation pair, not a production diagnosis.
\* Missing pairs are unknown. Equal test and control predict lost acknowledgement.
VARIABLES phase, owner, events, remaining, conclusion, claim
vars == <<phase,owner,events,remaining,conclusion,claim>>
Answers == {"coupled","lost"}
Pair(h) == IF h="coupled" THEN <<"empty","saved">> ELSE <<"saved","saved">>
Missing == <<"missing","missing">>
Inputs == {Pair(h) : h \in Answers} \cup {<<"other","saved">>,Missing}
Matches(h, obs) == obs=Missing \/ obs=Pair(h)
Remaining(history) == {h \in Answers: \A i \in DOMAIN history : Matches(h,history[i])}
Answer(history) == IF Cardinality(Remaining(history)) = 1
                   THEN CHOOSE h \in Remaining(history) : TRUE ELSE "unknown"
Evaluate(history) == IF Guard="equal"
                     THEN Answer(SelectSeq(history,LAMBDA p : p # Pair("lost")))
                     ELSE Answer(history)
Init == /\ phase = "investigate" /\ owner = 1 /\ events = <<>>
        /\ remaining = 2 /\ conclusion = "unknown" /\ claim = FALSE
Replace == /\ phase = "investigate" /\ owner = 1 /\ owner' = 2
           /\ remaining' = IF Guard = "reset" THEN 2 ELSE remaining
           /\ UNCHANGED <<phase,events,conclusion,claim>>
Probe == /\ phase = "investigate" /\ remaining > 0
         /\ \E v \in Inputs :
              /\ events' = Append(events,v)
              /\ conclusion' = IF Guard = "guess" /\ v = Missing THEN "coupled"
                               ELSE Evaluate(events')
         /\ remaining' = remaining - 1
         /\ phase' = IF remaining' = 0 THEN "evaluate" ELSE "investigate"
         /\ UNCHANGED <<owner,claim>>
Finish == /\ phase = "evaluate"
          /\ phase' = IF conclusion = "unknown" THEN "escalated" ELSE "handoff"
          /\ UNCHANGED <<owner,events,remaining,conclusion,claim>>
Regression == /\ phase = "evaluate" /\ (conclusion # "unknown" \/ Guard = "promote")
              /\ claim' = TRUE /\ phase' = "handoff"
              /\ UNCHANGED <<owner,events,remaining,conclusion>>
Service == Probe \/ Finish \/ Regression
Spec == Init /\ [][Service \/ Replace \/ UNCHANGED vars]_vars /\ WF_vars(Service)
Bounded == remaining + Len(events) = 2
Justified == conclusion = Answer(events)
NoFalseFix == claim => Answer(events) # "unknown"
Resolved == <>(phase \in {"handoff","escalated"})
Witness == ~(phase = "handoff" /\ owner = 2 /\ events = <<Missing,Pair("coupled")>> /\ claim)
Conflict == ~(phase = "escalated" /\ events = <<Pair("coupled"),Pair("lost")>>)
Equality == ~(phase = "handoff" /\ conclusion = "lost" /\ events = <<Missing,Pair("lost")>>)
Escalation == ~(phase = "escalated" /\ events = <<Missing,Missing>>)
=============================================================================
