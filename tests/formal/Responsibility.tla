---------------------------- MODULE Responsibility ----------------------------
\* One integrated task. No new worker. Check the actor on the next decision,
\* including a correction after retirement and one outstanding challenge.
CONSTANT Guard
VARIABLES state, request, hold, author, issue, viewer, projected
vars == <<state,request,hold,author,issue,viewer,projected>>
Init == /\ state = "integrated" /\ request = "none" /\ issue = FALSE
        /\ hold \in BOOLEAN /\ author \in BOOLEAN
        /\ viewer \in {"controller","lead","other"}
        /\ projected = "unset"
Ask == /\ state = "integrated" /\ request = "none" /\ ~hold
       /\ request' = "open" /\ UNCHANGED <<state,hold,author,issue,viewer,projected>>
Reply == /\ state = "integrated" /\ request = "open" /\ ~hold
         /\ request' = "answered" /\ UNCHANGED <<state,hold,author,issue,viewer,projected>>
Retire == /\ state = "integrated" /\ ~hold /\ ~issue
          /\ request # "open" \/ Guard = "close"
          /\ state' = "retired" /\ UNCHANGED <<request,hold,author,issue,viewer,projected>>
Correct == /\ state = "retired" /\ ~issue
           /\ issue' = TRUE /\ UNCHANGED <<state,request,hold,author,viewer,projected>>
Privileged == viewer # "other"
Assigned == IF ~Privileged THEN "lead"
            ELSE IF author THEN "author"
            ELSE IF hold \/ issue THEN "controller"
            ELSE IF request = "open" THEN "verifier"
            ELSE "lead"
Complete == state = "retired" /\ ~issue /\ ~author /\ request # "open"
Project == /\ projected' = IF Complete THEN "none"
                          ELSE IF Guard = "overwrite" /\ Assigned # "author" THEN "lead"
                          ELSE IF Guard = "bypass" /\ hold /\ Privileged THEN "controller"
                          ELSE IF Guard = "reveal" /\ issue /\ ~Privileged THEN "controller"
                          ELSE Assigned
           /\ UNCHANGED <<state,request,hold,author,issue,viewer>>
Next == projected = "unset" /\ (Ask \/ Reply \/ Retire \/ Correct \/ Project)
Spec == Init /\ [][Next \/ UNCHANGED vars]_vars /\ WF_vars(Next)
Seen == projected # "unset"
Pending == request = "open" => state # "retired"
Reserved == Seen /\ Privileged /\ ~author /\ (issue \/ hold) => projected = "controller"
Escalate == Seen /\ Privileged /\ author => projected = "author"
Strategy == Seen /\ Privileged /\ ~author /\ ~hold /\ request = "open" => projected = "verifier"
Limited == Seen /\ ~Privileged => projected \in {"lead","none"}
Settles == <>Seen
Done == ~(Seen /\ request = "answered" /\ Complete /\ projected = "none")
Reopened == ~(Seen /\ issue /\ projected = "controller")
=============================================================================
