---------------------------- MODULE Scope ----------------------------
EXTENDS Naturals, FiniteSets
CONSTANT Guard
\* Two checked claims. Input behavior depends on correct menu dismissal.
Claims == {"dismiss","keyboard"}
Inputs == {"state","events","style"}
Uses(c) == IF c = "dismiss" THEN {"state"} ELSE {"events"}
Parents(c) == IF c = "keyboard" THEN {"dismiss"} ELSE {}
Roles == {"reviewer","verifier"}
VARIABLES delta, advanced, fresh, starts, closed, retained, judged, rounds
formal == <<retained,judged,rounds>>
vars == <<delta,advanced,fresh,starts,closed,formal>>
Init == /\ delta \in (SUBSET Inputs) \ {{}}
        /\ advanced = {} /\ fresh = {} /\ starts = 0 /\ closed = FALSE
        /\ retained = [r \in Roles |-> {}] /\ judged = {} /\ rounds = 0
Current == advanced \cup fresh
Unchanged(c) == Uses(c) \cap delta = {}
Equivalent(c) == Unchanged(c) /\ \A p \in Parents(c) : Unchanged(p)

Compare(c) == /\ ~closed /\ c \notin Current
              /\ Unchanged(c)
              /\ (Parents(c) \subseteq advanced \/ Guard = "ignoreParent")
              /\ advanced' = advanced \cup {c}
              /\ UNCHANGED <<delta, fresh, starts, closed, formal>>
Examine(c) == /\ ~closed /\ c \notin Current
              /\ Parents(c) \subseteq Current
              /\ fresh' = fresh \cup {c}
              /\ starts' = starts + 1
              /\ UNCHANGED <<delta, advanced, closed, formal>>
\* A mixed assessment preserves a subset per role and requires a fresh
\* overall mark for the remaining claims. Both roles share one formal round.
Keep(r,c) == /\ Current = Claims /\ r \notin judged /\ c \notin retained[r]
             /\ (c \in advanced \/ Guard = "changed")
             /\ retained' = [retained EXCEPT ![r] = @ \cup {c}]
             /\ UNCHANGED <<delta,advanced,fresh,starts,closed,judged,rounds>>
Judge(r) == /\ Current = Claims /\ r \notin judged /\ retained[r] # Claims
            /\ judged' = judged \cup {r}
            /\ rounds' = IF judged = {} \/ Guard = "double" THEN rounds+1 ELSE rounds
            /\ UNCHANGED <<delta,advanced,fresh,starts,closed,retained>>
Complete(r) == r \in judged \/ retained[r] = Claims
Approve == /\ ~closed
           /\ ((\A r \in Roles : Complete(r)) \/ (Guard = "partial" /\ Current # {})
                \/ (Guard = "overall" /\ \A r \in Roles : retained[r] # {}))
           /\ closed' = TRUE /\ UNCHANGED <<delta,advanced,fresh,starts,formal>>
Next == /\ ~closed
        /\ ((\E c \in Claims: Compare(c) \/ Examine(c)) \/ Approve
            \/ (\E r \in Roles : Judge(r) \/ (\E c \in Claims : Keep(r,c))))
Spec == Init /\ [][Next \/ UNCHANGED vars]_vars /\ WF_vars(Next)
Safe == /\ starts = Cardinality(fresh)
        /\ \A c \in advanced : Equivalent(c) /\ Parents(c) \subseteq advanced
        /\ \A r \in Roles : retained[r] \subseteq advanced
        /\ rounds = (IF judged = {} THEN 0 ELSE 1)
        /\ (closed => Current = Claims /\ \A r \in Roles : Complete(r))
Completes == <>closed
============================================================================
