----------------------- MODULE Custody -----------------------
EXTENDS Delivery

\* The result has a stream owner and an independently released reader.
VARIABLES reader, bytes, removal, publication
more == <<reader,bytes,removal,publication>>
Begin == Init /\ reader=FALSE /\ bytes=FALSE /\ removal="none" /\ publication="new"
Reserve == /\ publication="new" /\ publication'="reserved"
           /\ UNCHANGED <<reader,bytes,removal,vars>>
\* Process death before the first identity commit leaves an ambiguous name.
Swap == /\ publication="reserved" /\ ~bytes /\ publication'="unknown"
        /\ UNCHANGED <<reader,bytes,removal,vars>>
SetAside == /\ publication="unknown" /\ publication'="reserved"
            /\ UNCHANGED <<reader,bytes,removal,vars>>
Publish == /\ (publication="reserved" \/ (publication="new" /\ Guard="unowned")
               \/ (publication="unknown" /\ Guard="adopt"))
           /\ bytes'=TRUE /\ UNCHANGED <<publication,reader,removal,vars>>
ConfirmWrite == /\ publication="reserved" /\ bytes /\ publication'="owned"
                /\ reader'=TRUE /\ UNCHANGED <<bytes,removal,vars>>
Run == /\ publication="owned" /\ Next /\ UNCHANGED <<reader,bytes,publication>>
       /\ removal'=IF phase'="retired" /\ phase#"retired" THEN "due" ELSE removal
Release == /\ reader /\ reader'=FALSE /\ UNCHANGED <<vars,bytes,removal>>
Unlink == /\ removal="due" /\ (~reader \/ Guard="lastUser")
          /\ bytes'=FALSE /\ removal'="unconfirmed" /\ UNCHANGED <<reader,vars>>
Restart == /\ removal="unconfirmed" /\ removal'="none" /\ UNCHANGED <<bytes,vars,reader>>
Step == Swap \/ SetAside \/ Reserve \/ Publish \/ ConfirmWrite \/ Run
        \/ (publication="owned" /\ UNCHANGED publication /\ (Release \/ Unlink \/ Restart))
Safe == /\ (bytes => publication \in {"reserved","owned"})
        /\ (reader \/ (publication="owned" /\ phase#"retired") => bytes)
        /\ (removal="unconfirmed" => ~bytes)
        /\ (phase="retired" /\ removal="none" => ~bytes)
EventuallyClean == /\ (phase="retired") ~> (~bytes /\ removal="none")
                   /\ (publication="reserved") ~> (publication="owned")
Check == /\ Begin /\ [][Step]_<<vars,more>> /\ SF_more(Publish) /\ WF_more(ConfirmWrite)
         /\ WF_more(SetAside)
         /\ WF_more(Release /\ UNCHANGED publication) /\ WF_more(Unlink /\ UNCHANGED publication)
         /\ WF_more(Restart /\ UNCHANGED publication)
============================================================
