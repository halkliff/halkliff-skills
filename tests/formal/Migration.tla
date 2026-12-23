---------------------------- MODULE Migration ----------------------------
EXTENDS Naturals
CONSTANT Guard
VARIABLES phase, epoch, owner, saved, approval, broken, stopped, charges, awakened
vars == <<phase,epoch,owner,saved,approval,broken,stopped,charges,awakened>>
Owners == {"prior","next"}
Other == IF owner = "prior" THEN "next" ELSE "prior"

Init == /\ phase = "paused" /\ epoch = 0 /\ owner = "prior" /\ saved = 0
        /\ approval = FALSE /\ broken = "none" /\ stopped = TRUE
        /\ charges = 1 /\ awakened = FALSE

Stage == /\ phase = "paused" /\ epoch < 2
         /\ phase' = "staged" /\ saved' = epoch
         /\ UNCHANGED <<epoch,owner,approval,broken,stopped,charges,awakened>>

Verify == /\ phase = "staged" /\ broken = "none"
          /\ phase' = "checked" /\ approval' = TRUE
          /\ UNCHANGED <<epoch,owner,saved,broken,stopped,charges,awakened>>

Change == /\ phase \in {"staged","checked"} /\ broken = "none"
          /\ broken' \in {"input", "result", "record", "state"}
          /\ UNCHANGED <<phase,epoch,owner,saved,approval,stopped,charges,awakened>>

Apply == /\ phase \in {"staged","checked"} /\ (approval \/ Guard = "skip")
         /\ (broken = "none" \/ Guard = "drift" \/ (Guard = "skipInput" /\ broken = "input"))
         /\ phase' = "committed" /\ owner' = Other /\ epoch' = epoch + 1
         /\ stopped' = (Guard # "unpause")
         /\ UNCHANGED <<saved,approval,broken,charges,awakened>>

Abort == /\ phase \in {"staged","checked"}
         /\ phase' = "aborted" /\ epoch' = epoch+1
         /\ UNCHANGED <<owner,saved,approval,broken,stopped,charges,awakened>>

Retry == /\ phase \in {"committed","aborted"}
         /\ phase' = "readback"
         /\ charges' = IF Guard = "recharge" THEN 2 ELSE charges
         /\ epoch' = IF Guard = "repeat" THEN epoch+1 ELSE epoch
         /\ UNCHANGED <<owner,saved,approval,broken,stopped,awakened>>

Return == /\ phase = "readback" /\ owner = "next" /\ epoch = 1
          /\ phase' = "paused" /\ approval' = FALSE /\ broken' = "none"
          /\ UNCHANGED <<epoch,owner,saved,stopped,charges,awakened>>

Pending == phase \in {"staged","checked"}
CanWrite(pin, serial) ==
    /\ (pin = owner \/ (Guard = "former" /\ owner = "next"))
    /\ (serial = epoch \/ (Guard = "oldEpoch" /\ epoch = 2 /\ owner = "prior"))
    /\ (~Pending \/ Guard = "pending")

Remain == /\ phase = "readback" /\ stopped
          /\ phase' = "held"
          /\ UNCHANGED <<epoch,owner,saved,approval,broken,stopped,charges,awakened>>

Resume == /\ phase = "readback" /\ stopped /\ CanWrite(owner,epoch)
          /\ phase' = "resumed" /\ stopped' = FALSE /\ awakened' = (Guard = "restore")
          /\ UNCHANGED <<epoch,owner,saved,approval,broken,charges>>

Next == Stage \/ Verify \/ Change \/ Apply \/ Abort \/ Retry \/ Return \/ Remain \/ Resume
Spec == Init /\ [][Next \/ UNCHANGED vars]_vars /\ WF_vars(Next)
Checked == phase = "committed" => approval /\ broken = "none"
Preserved == phase # "resumed" => stopped
Single == \A pin \in Owners, serial \in 0..epoch :
              CanWrite(pin, serial) <=> (~Pending /\ pin = owner /\ serial = epoch)
History == charges = 1 /\ (phase = "readback" => epoch = saved + 1)
Withdrawn == ~awakened
Settles == <>(phase \in {"resumed","held"})
Forward == ~(phase = "readback" /\ owner = "next" /\ epoch = 1)
Rollback == ~(phase = "readback" /\ owner = "prior" /\ epoch = 2)
Changed == ~(phase = "aborted" /\ broken # "none" /\ approval)
InputCancelled == ~(phase = "aborted" /\ broken = "input" /\ approval)
=============================================================================
