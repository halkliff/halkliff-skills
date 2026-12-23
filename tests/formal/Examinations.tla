----------------------- MODULE Examinations -----------------------
EXTENDS Obligations, FiniteSets

\* Two immutable deliveries, one reader. A stopped reader still costs a start.
VARIABLES sent, reading, started, used, passed, staleRelease
more == <<sent,reading,started,used,passed,staleRelease>>
Begin == Init /\ sent=0 /\ reading=0 /\ started={} /\ used=0 /\ passed=0 /\ staleRelease=FALSE
Signal == /\ phase="active" /\ sent<2 /\ sent'=sent+1 /\ passed'=0
          /\ UNCHANGED <<reading,started,used,staleRelease,vars>>
StartCheck == /\ phase="active" /\ sent>0 /\ reading=0 /\ used<2
              /\ (sent \notin started \/ Guard="twice")
              /\ started'=started \cup {sent} /\ used'=used+1 /\ reading'=sent
              /\ UNCHANGED <<sent,passed,staleRelease,vars>>
\* A stopped examiner can start again on identical bytes. Only the current
\* start may complete or release the new reader.
Finish == /\ reading#0 /\ reading'=0
          /\ \E ticket \in 1..used :
              /\ (ticket=used \/ Guard="delayed")
              /\ staleRelease'=(ticket#used)
          /\ passed' \in {0, IF sent=reading \/ Guard="stale" THEN reading ELSE 0}
          /\ UNCHANGED <<sent,started,used,vars>>
\* A live dependent can require correction after its prerequisite closed.
Reopen == /\ phase="retired" /\ phase'="active" /\ used>0 /\ passed'=0
          /\ used'=IF Guard="reset" THEN 0 ELSE used
          /\ UNCHANGED <<latest,pending,owed,pause,measured,sent,started,reading,staleRelease>>
Run == /\ Next /\ (phase'="retired" => reading=0) /\ UNCHANGED more
Step == Reopen \/ Run \/ Signal \/ StartCheck \/ Finish
Safe == /\ ~staleRelease /\ used=Cardinality(started) /\ (passed=0 \/ passed=sent)
        /\ (phase="retired" => reading=0) /\ NoStranding
Check == Begin /\ [][Step]_<<vars,more>>
============================================================
