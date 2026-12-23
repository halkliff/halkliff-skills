---------------------------- MODULE Recovery ----------------------------
EXTENDS Naturals, FiniteSets
CONSTANT Guard

\* A is a premise. B consumes A, C consumes B, and U is independent.
\* The two attempts are owned by different workers. Only one result can commit.
VARIABLES phase, grant, paused, epoch, basis, owner, blocked, slot, raced,
          effect, charged, lawful, independent
vars == <<phase, grant, paused, epoch, basis, owner, blocked, slot, raced,
          effect, charged, lawful, independent>>
history == <<effect, charged, lawful>>
Init == /\ phase = "ready" /\ grant = TRUE /\ paused = "unused"
        /\ epoch = 1 /\ basis = 1 /\ owner = 1 /\ blocked = {}
        /\ slot = {} /\ raced = FALSE /\ effect = 0 /\ charged = 0 /\ lawful = TRUE
        /\ independent = "pending"
Current == grant /\ paused # "held" /\ basis = epoch /\ "B" \notin blocked
Terminal == phase \in {"observed","recovered","stopped"}
Reserve == /\ phase = "ready" /\ slot = {} /\ Current
           /\ phase' = "prepared" /\ slot' = {"B"}
           /\ UNCHANGED <<grant,paused,epoch,basis,owner,blocked,raced,history,independent>>
Compete == /\ ~raced /\ (slot = {} \/ Guard = "race")
           /\ raced' = TRUE /\ slot' = slot \cup {"competitor"}
           /\ UNCHANGED <<phase,grant,paused,epoch,basis,owner,blocked,history,independent>>
Free == /\ "competitor" \in slot /\ slot' = slot \ {"competitor"}
        /\ UNCHANGED <<phase,grant,paused,epoch,basis,owner,blocked,raced,history,independent>>
Pause == /\ paused = "unused" /\ paused' = "held"
         /\ UNCHANGED <<phase,grant,epoch,basis,owner,blocked,slot,raced,history,independent>>
Resume == /\ paused = "held" /\ paused' = "resolved"
          /\ UNCHANGED <<phase,grant,epoch,basis,owner,blocked,slot,raced,history,independent>>
Withdraw == /\ phase = "prepared" /\ grant /\ grant' = FALSE
            /\ UNCHANGED <<phase,paused,epoch,basis,owner,blocked,slot,raced,history,independent>>
Correct == /\ epoch = 1 /\ epoch' = 2
           /\ blocked' = IF Guard = "direct" THEN {"B"} ELSE {"B","C"}
           /\ UNCHANGED <<phase,grant,paused,basis,owner,slot,raced,history,independent>>
Denied == /\ phase \in {"ready","prepared"} /\ ~Current
          /\ phase' = "denied"
          /\ UNCHANGED <<grant,paused,epoch,basis,owner,blocked,slot,raced,history,independent>>
Stopped == /\ phase = "denied" /\ phase' = "stopped" /\ slot' = slot \ {"B"}
           /\ UNCHANGED <<grant,paused,epoch,basis,owner,blocked,raced,history,independent>>
Replace == /\ phase = "stopped" /\ owner = 1 /\ paused # "held"
           /\ owner' = 2 /\ grant' = TRUE /\ basis' = epoch /\ phase' = "ready"
           /\ blocked' = blocked \ {"B"}
           /\ UNCHANGED <<paused,epoch,slot,raced,history,independent>>

\* The local transaction admits one current request. The charge commits with
\* the terminal receipt. Partial filesystem publication is checked separately.
Commit(n) == /\ phase = "prepared" /\ n <= owner
             /\ (grant \/ Guard = "oldGrant")
             /\ (paused # "held" \/ Guard = "ignorePause")
             /\ ((basis = epoch /\ "B" \notin blocked) \/ Guard = "cached")
             /\ (n = owner \/ Guard = "oldWorker")
             /\ lawful' = (Current /\ n = owner)
             /\ effect' = n /\ charged' = 1 /\ phase' = "committed"
             /\ slot' = slot \ {"B"}
             /\ UNCHANGED <<grant,paused,epoch,basis,owner,blocked,raced,independent>>
Respond(next) == /\ phase = "committed" /\ phase' = next
                 /\ UNCHANGED <<grant,paused,epoch,basis,owner,blocked,slot,raced,history,independent>>
Recover == /\ phase \in {"lost","recovered"} /\ phase' = "recovered"
           /\ charged' = IF Guard = "double" /\ phase = "recovered" THEN 2 ELSE charged
           /\ UNCHANGED <<grant,paused,epoch,basis,owner,blocked,slot,raced,effect,lawful,independent>>
Other == /\ independent = "pending"
         /\ independent' = IF paused = "held" THEN "during" ELSE "ordinary"
         /\ UNCHANGED <<phase,grant,paused,epoch,basis,owner,blocked,slot,raced,history>>

Service == Reserve \/ Free \/ Stopped \/ Denied \/ Commit(owner)
           \/ Respond("observed") \/ Recover \/ Other
Next == Service \/ Compete \/ Pause \/ Resume \/ Withdraw \/ Correct
        \/ Replace \/ Respond("lost") \/ Commit(1)
        \/ (Terminal /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(Service) /\ WF_vars(Other)
        /\ WF_vars(Recover) /\ WF_vars(Free)
Authorized == lawful /\ (effect = 0 \/ effect = owner)
Accounted == charged = (IF effect = 0 THEN 0 ELSE 1)
Transitive == epoch = 2 => "C" \in blocked
Exclusive == Cardinality(slot) <= 1
Progress == <>Terminal /\ <>(independent # "pending") /\ (phase = "lost" ~> phase = "recovered")
WitnessLoss == ~(phase = "recovered" /\ paused = "held" /\ charged = 1)
WitnessReplacement == ~(effect = 2 /\ epoch = 2 /\ "C" \in blocked)
WitnessIndependent == ~(independent = "during" /\ phase = "denied" /\ paused = "held")
Diagram == ~raced
=======================================================================
