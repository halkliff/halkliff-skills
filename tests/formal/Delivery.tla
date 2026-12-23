--------------------------- MODULE Delivery ---------------------------
EXTENDS Naturals
CONSTANT Guard
VARIABLES oldReleased, previous, attempt, phase, result, candidate, reviews, receipts, hold,
          request, joined, cleared
vars == <<oldReleased, previous, attempt, phase, result, candidate, reviews, receipts, hold,
          request, joined, cleared>>
Both == {"reviewer", "verifier"}
Digests == {1, 2}
Enabled == hold # "held"

\* The content can be identical across attempts. One stop and one hold are
\* sufficient to exercise the windows around replacement and final effects.
Init == /\ oldReleased = FALSE /\ previous = 0 /\ attempt = 1 /\ phase = "active" /\ result = 0 /\ candidate = 0
        /\ reviews = {} /\ receipts = {} /\ hold = "unused"
        /\ request = 0 /\ joined = 0 /\ cleared = TRUE

Interrupt == /\ attempt = 1 /\ phase = "active" /\ phase' = "stopping"
             /\ UNCHANGED <<oldReleased, previous, attempt, result, candidate, reviews, receipts, hold,
                            request, joined, cleared>>
Confirm == /\ oldReleased' = TRUE /\ phase = "stopping" /\ phase' = "stopped"
           /\ UNCHANGED <<previous, attempt, result, candidate, reviews, receipts, hold,
                          request, joined, cleared>>
Reject == /\ Enabled /\ phase = "submitted" /\ attempt = 1 /\ reviews = {}
          /\ phase' = "rework" /\ previous' = candidate
          /\ UNCHANGED <<oldReleased, attempt, result, candidate, reviews, receipts, hold, request, joined, cleared>>
Replace == /\ Enabled /\ attempt' = 2
           /\ (phase \in {"stopped", "rework"} \/ (Guard = "earlyReplace" /\ phase = "stopping"))
           /\ phase' = "active" /\ result' = 0 /\ candidate' = 0
           /\ UNCHANGED <<oldReleased, previous, reviews, receipts, hold, request, joined, cleared>>

\* Refused commands stutter on the authoritative state. The caller tests
\* separately check the refusal record and that retained bytes do not change.
Submit(n, d) == /\ oldReleased' = (oldReleased \/ n = 1) /\ Enabled /\ phase = "active" /\ n <= attempt
                /\ (Guard = "omitOwner" \/ n = attempt)
                /\ result' = n /\ candidate' = d /\ phase' = "submitted"
                /\ UNCHANGED <<previous, attempt, reviews, receipts, hold, request, joined, cleared>>
Assess(role, n, d) ==
    /\ Enabled /\ phase = "submitted" /\ role \notin reviews /\ n <= attempt
    \* A failed first review can leave a verifier response in flight.
    /\ (n = attempt \/ (Guard = "oldAssessment" /\ n = 1 /\ attempt = 2
                        /\ d = previous /\ role = "verifier"))
    /\ (Guard = "otherBytes" \/ d = candidate)
    /\ reviews' = reviews \cup {role} /\ receipts' = receipts \cup {<<n, d>>}
    /\ phase' = IF Guard = "oneVote" \/ reviews' = Both THEN "verified" ELSE "submitted"
    /\ UNCHANGED <<oldReleased, previous, attempt, result, candidate, hold, request, joined, cleared>>

Prepare == /\ Enabled /\ phase = "verified" /\ request = 0 /\ request' = candidate
           /\ UNCHANGED <<oldReleased, previous, attempt, phase, result, candidate, reviews, receipts, hold, joined, cleared>>
Hold == /\ phase # "retired" /\ hold = "unused" /\ hold' = "held"
        /\ UNCHANGED <<oldReleased, previous, attempt, phase, result, candidate, reviews, receipts, request, joined, cleared>>
Resume == /\ hold = "held" /\ hold' = "resolved"
          /\ UNCHANGED <<oldReleased, previous, attempt, phase, result, candidate, reviews, receipts, request, joined, cleared>>

\* Record authority at each effect. A later hold may suspend the next
\* operation without changing the validity of an earlier authorized one.
Accept == /\ phase = "verified" /\ request = candidate
          /\ (Guard = "omitHold" \/ Enabled)
          /\ phase' = "accepted" /\ cleared' = Enabled
          /\ UNCHANGED <<oldReleased, previous, attempt, result, candidate, reviews, receipts, hold, request, joined>>
Integrate(d) == /\ phase = "accepted" /\ (Guard = "lateJoin" \/ Enabled)
                /\ d = candidate /\ joined' = d
                /\ phase' = "integrated" /\ cleared' = Enabled
                /\ UNCHANGED <<oldReleased, previous, attempt, result, candidate, reviews, receipts, hold, request>>
Retire == /\ phase = "integrated" /\ Enabled /\ phase' = "retired" /\ cleared' = Enabled
          /\ UNCHANGED <<oldReleased, previous, attempt, result, candidate, reviews, receipts, hold, request, joined>>
Done == /\ phase = "retired" /\ UNCHANGED vars

Service == Confirm \/ Replace \/ (\E d \in Digests : Submit(attempt, d))
           \/ (\E role \in Both : Assess(role, attempt, candidate))
           \/ Prepare \/ Accept \/ Integrate(candidate) \/ Retire
Next == Interrupt \/ Confirm \/ Reject \/ Replace
        \/ (\E n \in 1..2, d \in Digests : Submit(n, d))
        \/ (\E role \in Both, n \in 1..2, d \in Digests : Assess(role, n, d))
        \/ Hold \/ Resume \/ Prepare \/ Accept
        \/ (\E d \in Digests : Integrate(d)) \/ Retire \/ Done
Spec == Init /\ [][Next]_vars /\ WF_vars(Service)
Current == result = 0 \/ result = attempt
BoundReceipts == receipts \subseteq {<<attempt, candidate>>}
Authorized == phase \in {"accepted", "integrated", "retired"} =>
              (cleared /\ reviews = Both /\ request = candidate /\ result = attempt)
Delivered == phase \in {"integrated", "retired"} => (joined = request /\ joined # 0)
Progress == (<>[]Enabled) => <>(phase = "retired")
ReplacementSafe == attempt = 2 => oldReleased
=======================================================================
