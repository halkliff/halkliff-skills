----------------------- MODULE Siblings -----------------------
EXTENDS Stack

\* Three open children. The first merges, a second target move replaces any queued work.
VARIABLES merged, impact, queued, examined, snapshots, reading
Begin == Init /\ merged={} /\ impact \in {"none","dependent","conflict","unknown"}
         /\ queued={} /\ examined={} /\ snapshots={"initial"} /\ reading \in BOOLEAN
Run == /\ Service /\ UNCHANGED <<merged,impact,queued,examined,snapshots,reading>>
ReleaseReader == /\ reading /\ reading'=FALSE
                 /\ UNCHANGED <<vars,merged,impact,queued,examined,snapshots>>
Replace == /\ merged={P} /\ ~reading /\ snapshots={"initial"}
           /\ snapshots'=IF Guard="retainQueued" THEN snapshots \cup {"latest"} ELSE {"latest"}
           /\ UNCHANGED <<vars,merged,impact,queued,examined,reading>>
Merge == /\ phase="observed" /\ merged={} /\ merged'={P}
         /\ queued'=IF impact="none" THEN {} ELSE {N}
         /\ UNCHANGED <<vars,impact,examined,snapshots,reading>>
Refresh == /\ merged={P} /\ phase="settled" /\ examined={}
           /\ examined'=IF Guard="all" THEN Work ELSE IF impact="unknown" THEN {} ELSE queued
           /\ queued'=IF impact="unknown" THEN queued ELSE {}
           /\ UNCHANGED <<merged,impact,vars,snapshots,reading>>
Step == Run \/ Merge \/ Refresh \/ ReleaseReader \/ Replace
        \/ UNCHANGED <<vars,merged,impact,queued,examined,snapshots,reading>>
Safe == /\ Cardinality(snapshots)=1 /\ (reading => snapshots={"initial"})
        /\ Immediate /\ Selective /\ (merged \cap examined = {})
        /\ U \notin examined /\ (impact \in {"none","unknown"} => examined={})
        /\ (merged={P} /\ impact#"none" => N \in (queued \cup examined))
Check == Begin /\ [][Step]_<<vars,merged,impact,queued,examined,snapshots,reading>>
============================================================
