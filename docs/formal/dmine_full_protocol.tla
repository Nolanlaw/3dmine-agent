------------------------ MODULE dmine_full_protocol ------------------------
EXTENDS Integers, FiniteSets
CONSTANT Ops
VARIABLES gen, phase, expected, receipt, slot
vars == <<gen, phase, expected, receipt, slot>>
Active == {"DISPATCHING", "OUTCOME_UNKNOWN"}
Final == {"COMMITTED", "ABORTED"}

Init ==
    /\ gen = 0
    /\ phase = [i \in Ops |-> "NEW"]
    /\ expected = [i \in Ops |-> -1]
    /\ receipt = [i \in Ops |-> 0]
    /\ slot = [i \in Ops |-> "CLEAN"]

Prepare(i) ==
    /\ phase[i] = "NEW"
    /\ phase' = [phase EXCEPT ![i] = "PREPARED"]
    /\ expected' = [expected EXCEPT ![i] = gen]
    /\ UNCHANGED <<gen, receipt, slot>>
RejectStale(i) ==
    /\ phase[i] = "PREPARED" /\ expected[i] # gen
    /\ phase' = [phase EXCEPT ![i] = "ABORTED"]
    /\ UNCHANGED <<gen, expected, receipt, slot>>
Dispatch(i) ==
    /\ phase[i] = "PREPARED" /\ expected[i] = gen /\ slot[i] = "CLEAN"
    /\ \A j \in Ops : phase[j] \notin Active
    /\ phase' = [phase EXCEPT ![i] = "DISPATCHING"]
    /\ UNCHANGED <<gen, expected, receipt, slot>>
Apply(i) ==
    /\ phase[i] = "DISPATCHING" /\ receipt[i] = 0 /\ expected[i] = gen
    /\ gen' = gen + 1
    /\ receipt' = [receipt EXCEPT ![i] = gen + 1]
    /\ UNCHANGED <<phase, expected, slot>>
Ack(i) ==
    /\ phase[i] = "DISPATCHING" /\ receipt[i] > 0
    /\ phase' = [phase EXCEPT ![i] = "COMMITTED"]
    /\ UNCHANGED <<gen, expected, receipt, slot>>
Timeout(i) ==
    /\ phase[i] = "DISPATCHING"
    /\ phase' = [phase EXCEPT ![i] = "OUTCOME_UNKNOWN"]
    /\ slot' = [slot EXCEPT ![i] = "DIRTY"]
    /\ UNCHANGED <<gen, expected, receipt>>
Exit(i) ==
    /\ slot[i] = "DIRTY"
    /\ slot' = [slot EXCEPT ![i] = "EXITED"]
    /\ UNCHANGED <<gen, phase, expected, receipt>>
Reconcile(i) ==
    /\ phase[i] = "OUTCOME_UNKNOWN" /\ slot[i] = "EXITED"
    /\ phase' = [phase EXCEPT ![i] = IF receipt[i] > 0 THEN "COMMITTED" ELSE "ABORTED"]
    /\ UNCHANGED <<gen, expected, receipt, slot>>
Reclaim(i) ==
    /\ slot[i] = "EXITED" /\ phase[i] \in Final
    /\ slot' = [slot EXCEPT ![i] = "CLEAN"]
    /\ UNCHANGED <<gen, phase, expected, receipt>>

Next ==
    \E i \in Ops :
        \/ Prepare(i) \/ RejectStale(i) \/ Dispatch(i) \/ Apply(i)
        \/ Ack(i) \/ Timeout(i) \/ Exit(i) \/ Reconcile(i) \/ Reclaim(i)
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Settled == \A i \in Ops : phase[i] \in Final /\ slot[i] = "CLEAN"
Recovery == <>Settled

NoDoubleWriter == Cardinality({i \in Ops : phase[i] \in Active}) <= 1
Fence ==
    /\ {receipt[i] : i \in {j \in Ops : receipt[j] > 0}} = 1..gen
    /\ Cardinality({i \in Ops : receipt[i] > 0}) = gen
    /\ \A i \in Ops : receipt[i] > 0 => receipt[i] = expected[i] + 1
Outcome ==
    \A i \in Ops :
      /\ phase[i] = "COMMITTED" => receipt[i] > 0
      /\ phase[i] = "ABORTED" => receipt[i] = 0
DirtyIsolation ==
    \A i \in Ops :
      /\ slot[i] = "DIRTY" => phase[i] = "OUTCOME_UNKNOWN"
      /\ phase[i] = "OUTCOME_UNKNOWN" => slot[i] \in {"DIRTY", "EXITED"}
=============================================================================

