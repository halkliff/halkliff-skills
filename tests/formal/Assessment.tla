---------------------------- MODULE Assessment ----------------------------
EXTENDS Naturals, FiniteSets
CONSTANT Guard
\* One examination and formal round, followed by at most one correction.
Roles == {"reviewer","verifier"}
Results == {"unavailable","failed","passed"}
VARIABLES stage, prepared, ready, votes, reconciled, checks, rounds, retained,
          revision, affected, applies, suite, joined
start == <<prepared,ready,checks>>
judgment == <<votes,reconciled,rounds>>
attempt == <<revision,affected,applies>>
vars == <<stage,start,judgment,attempt,retained,suite,joined>>

Init == /\ stage = "work" /\ prepared = FALSE /\ ready = "pending"
        /\ votes = {} /\ reconciled = FALSE /\ checks = 0 /\ rounds = 0
        /\ retained = FALSE /\ revision = 1 /\ affected \in BOOLEAN /\ applies = {}
        /\ suite = [rev |-> 0, result |-> "pending"] /\ joined = "pending"

Prepare == /\ stage = "work" /\ ~prepared /\ prepared' = TRUE
           /\ UNCHANGED <<stage,ready,checks,judgment,attempt,retained,suite,joined>>
Deliver == /\ stage = "work" /\ ready = "pending"
           /\ ready' = IF Guard = "untested" THEN "untested" ELSE "exercised"
           /\ UNCHANGED <<stage,prepared,checks,judgment,attempt,retained,suite,joined>>
Examine == /\ stage = "work" /\ ready # "pending" /\ (prepared \/ Guard = "exposed")
           /\ stage' = "review" /\ checks' = checks + 1 /\ retained' = TRUE
           /\ UNCHANGED <<prepared,ready,judgment,attempt,suite,joined>>
Judge == /\ stage = "review" /\ revision = 1
         /\ \E r \in Roles \ votes : votes' = votes \cup {r}
         /\ rounds' = IF votes = {} THEN rounds + 1 ELSE rounds
         /\ UNCHANGED <<stage,start,reconciled,attempt,retained,suite,joined>>
Reconcile == /\ stage = "review" /\ votes = Roles /\ ~reconciled
             /\ reconciled' = TRUE
             /\ UNCHANGED <<stage,start,votes,rounds,attempt,retained,suite,joined>>
Validate == /\ stage = "review" /\ (suite.rev # revision \/ suite.result = "unavailable")
            /\ \E r \in Results : suite' = [rev |-> revision, result |-> r]
            /\ UNCHANGED <<stage,start,judgment,attempt,retained,joined>>
Correct == /\ stage = "review" /\ revision = 1 /\ reconciled
           /\ revision' = 2
           /\ UNCHANGED <<stage,start,judgment,affected,applies,retained,suite,joined>>
Compare == /\ stage = "review" /\ revision = 2 /\ (~affected \/ Guard = "changed")
           /\ \E r \in votes \ applies : applies' = applies \cup {r}
           /\ checks' = IF Guard = "refund" THEN 0 ELSE checks
           /\ UNCHANGED <<stage,prepared,ready,judgment,revision,affected,retained,suite,joined>>
Approve == /\ stage = "review" /\ votes = Roles /\ (reconciled \/ Guard = "preliminary")
           /\ (revision = 1 \/ applies = Roles \/ (Guard = "one" /\ applies # {}))
           /\ (suite.rev = revision \/ Guard = "stale")
           /\ (suite.result = "passed" \/ suite.result = Guard)
           /\ stage' = "approved" /\ retained' = (Guard = "archive")
           /\ UNCHANGED <<start,judgment,attempt,suite,joined>>
TestJoin == /\ stage = "approved" /\ joined \in {"pending","unavailable"}
            /\ joined' \in Results
            /\ UNCHANGED <<stage,start,judgment,attempt,retained,suite>>
Integrate == /\ stage = "approved" /\ (joined = "passed" \/ Guard = "unchecked")
             /\ stage' = "complete"
             /\ UNCHANGED <<start,judgment,attempt,retained,suite,joined>>
Next == Prepare \/ Deliver \/ Examine \/ Judge \/ Reconcile \/ Validate
        \/ Correct \/ Compare \/ Approve \/ TestJoin \/ Integrate \/ UNCHANGED vars
Safe == /\ (stage # "work" => prepared /\ ready = "exercised" /\ checks = 1)
        /\ (votes # {} => rounds = 1)
        /\ (applies # {} => ~affected /\ votes = Roles)
        /\ (stage \in {"approved","complete"} =>
              /\ suite.rev = revision /\ suite.result = "passed"
              /\ votes = Roles /\ reconciled /\ ~retained
              /\ (revision = 2 => applies = Roles /\ ~affected))
        /\ (stage = "complete" => joined = "passed")
Spec == Init /\ [][Next]_vars
=============================================================================
