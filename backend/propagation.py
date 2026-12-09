"""
Malware propagation simulation.

Each node in a NetworkX graph is a device with one of four states:

    vulnerable   - clean, can be compromised
    compromised  - a bot; can infect its vulnerable neighbors
    patched      - immune; cannot be compromised and does not spread malware
    quarantined  - isolated; neither infects nor can be infected

The simulation runs in discrete time steps. In each step:

    1. Every vulnerable node gets one chance to be compromised by EACH of its
       compromised neighbors (each chance succeeds with probability
       infection_prob).
    2. Every compromised node is patched with probability recovery_prob.

All changes in a step are decided first, using the states from the start of
the step, and then applied together. A node compromised in step t therefore
cannot infect anyone until step t + 1.

Main function:
    run_simulation(graph, patient_zero, infection_prob, recovery_prob, ...)

Run this file directly (python propagation.py) to see a small demo.
"""

import random

import networkx as nx

VULNERABLE = "vulnerable"
COMPROMISED = "compromised"
PATCHED = "patched"
QUARANTINED = "quarantined"

HOOK_FINISHED = object()

VALID_STATES = [VULNERABLE, COMPROMISED, PATCHED, QUARANTINED]


def check_probability(name, value):
    """Raise an error unless value is a number from 0 to 1."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(name + " must be a number between 0 and 1")
    if value < 0 or value > 1:
        raise ValueError(name + " must be between 0 and 1, got " + str(value))


def get_patient_zero_list(graph, patient_zero):
    """Turn patient_zero (one node or a list of nodes) into a list of nodes."""
    if isinstance(patient_zero, (list, tuple, set)):
        nodes = list(patient_zero)
    else:
        nodes = [patient_zero]

    if len(nodes) == 0:
        raise ValueError("At least one Patient Zero node is required")

    for node in nodes:
        if node not in graph:
            raise ValueError("Patient Zero node " + repr(node) + " is not in the graph")
    return nodes


def take_snapshot(step, graph, states, new_infections, new_recoveries):
    """Record the state of every node at this step, plus summary counts."""
    nodes = []
    for node in graph.nodes():
        nodes.append({"id": str(node), "state": states[node]})

    counts = {}
    for state in VALID_STATES:
        counts[state] = 0
    for node in states:
        counts[states[node]] += 1

    return {
        "step": step,
        "nodes": nodes,
        "metrics": {
            "bots": counts[COMPROMISED],
            "vulnerable": counts[VULNERABLE],
            "patched": counts[PATCHED],
            "quarantined": counts[QUARANTINED],
            "newInfections": new_infections,
            "newRecoveries": new_recoveries,
        },
    }


def can_still_change(graph, states, infection_prob, recovery_prob):
    """Return True if another step could still change any node's state."""
    bots = []
    for node in states:
        if states[node] == COMPROMISED:
            bots.append(node)

    if len(bots) == 0:
        return False  # nothing left to spread or recover

    if recovery_prob > 0:
        return True  # bots can still be patched

    if infection_prob > 0:
        for bot in bots:
            for neighbor in graph.neighbors(bot):
                if states[neighbor] == VULNERABLE:
                    return True  # malware can still reach a new node

    return False


def make_summary(history, num_nodes, stop_reason):
    """Compute overall results from the list of snapshots."""
    bots_per_step = []
    for snapshot in history:
        bots_per_step.append(snapshot["metrics"]["bots"])

    peak_bots = max(bots_per_step)
    time_to_peak = bots_per_step.index(peak_bots)  # first step with the peak

    # Patient Zero(s) plus everyone infected afterward.
    total_compromised = bots_per_step[0]
    for snapshot in history[1:]:
        total_compromised += snapshot["metrics"]["newInfections"]

    final_bots = bots_per_step[-1]

    return {
        "Max number of bots achieved": peak_bots,
        "How long to achieve max number of bots": time_to_peak,
        "All devices compromised at some point": total_compromised,
        "percentEverCompromised": 100.0 * total_compromised / num_nodes,
        "Final Bots": final_bots,
        "duration": history[-1]["step"],
        "contained": final_bots == 0,
        "stopReason": stop_reason,
    }


def run_simulation(
    graph,
    patient_zero,
    infection_prob,
    recovery_prob,
    max_steps=100,
    seed=None,
    initial_states=None,
    step_hook=None,
):
    """
    Simulate malware spreading through a network.

    Arguments:
        graph           - a NetworkX graph (it is not modified)
        patient_zero    - the starting compromised node, or a list of nodes
        infection_prob  - chance (0 to 1) that ONE compromised neighbor
                          compromises a vulnerable node in one step
        recovery_prob   - chance (0 to 1) that a compromised node is patched
                          in one step
        max_steps       - the most steps to run
        seed            - number that makes the run repeatable (same seed and
                          graph give the same result)
        initial_states  - optional dict like {node: "patched"} for nodes that
                          should NOT start vulnerable (e.g. pre-patched by a
                          defense). Nodes not listed start vulnerable.
        step_hook       - optional function a defense can use to act during
                          the simulation. It is called at the start of every
                          step as step_hook(step, graph, states, rng) and may
                          change values in the states dict or remove edges
                          from graph (a copy, so the original is safe).
                          Return HOOK_FINISHED to permanently retire the hook.
                          Other return values leave it active for later steps.

    Returns a dict with three parts:
        "parameters" - the settings used
        "history"    - a list of snapshots, one per step (step 0 is the start)
        "summary"    - peak bots, time to peak, percent compromised, etc.

        summary["stopReason"] is one of:
            "contained" - no compromised nodes are left
            "stalled"   - no more changes are possible
            "max_steps" - the step limit was reached
    """
    # ---- Check the inputs ----
    check_probability("infection_prob", infection_prob)
    check_probability("recovery_prob", recovery_prob)
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps < 0:
        raise ValueError("max_steps must be a non-negative integer")

    zero_nodes = get_patient_zero_list(graph, patient_zero)

    # ---- Set up starting states ----
    states = {}
    for node in graph.nodes():
        states[node] = VULNERABLE

    if initial_states is not None:
        for node in initial_states:
            state = initial_states[node]
            if node not in graph:
                raise ValueError("initial_states node " + repr(node) + " is not in the graph")
            if state not in VALID_STATES:
                raise ValueError("Invalid state " + repr(state) + " for node " + repr(node))
            states[node] = state

    for node in zero_nodes:
        if states[node] == PATCHED or states[node] == QUARANTINED:
            raise ValueError("Patient Zero node " + repr(node) + " is " + states[node])
        states[node] = COMPROMISED

    work_graph = graph.copy()  # a defense may remove edges; keep the original safe
    rng = random.Random(seed)

    history = [take_snapshot(0, work_graph, states, 0, 0)]
    stop_reason = "max_steps"

    # ---- Run the steps ----
    for step in range(1, max_steps + 1):

        # Stop early if nothing can change (a hook might still act, so keep going).
        if step_hook is None:
            if not can_still_change(work_graph, states, infection_prob, recovery_prob):
                if history[-1]["metrics"]["bots"] == 0:
                    stop_reason = "contained"
                else:
                    stop_reason = "stalled"
                break

        if step_hook is not None:
            if step_hook(step, work_graph, states, rng) is HOOK_FINISHED:
                step_hook = None
            for node in states:
                if states[node] not in VALID_STATES:
                    raise ValueError("step_hook set an invalid state on node " + repr(node))

        # Part 1: decide who changes, using the states from the start of the step.
        old_states = dict(states)
        newly_compromised = []
        newly_patched = []

        for node in work_graph.nodes():
            if old_states[node] == VULNERABLE:
                # One chance per compromised neighbor; stop at the first success.
                for neighbor in work_graph.neighbors(node):
                    if old_states[neighbor] == COMPROMISED:
                        if rng.random() < infection_prob:
                            newly_compromised.append(node)
                            break

            elif old_states[node] == COMPROMISED:
                if rng.random() < recovery_prob:
                    newly_patched.append(node)

        # Part 2: apply every change at the same time.
        for node in newly_compromised:
            states[node] = COMPROMISED
        for node in newly_patched:
            states[node] = PATCHED

        snapshot = take_snapshot(
            step, work_graph, states, len(newly_compromised), len(newly_patched)
        )
        history.append(snapshot)

        if snapshot["metrics"]["bots"] == 0:
            stop_reason = "contained"
            break

    return {
        "parameters": {
            "infectionProb": infection_prob,
            "recoveryProb": recovery_prob,
            "maxSteps": max_steps,
            "seed": seed,
            "patientZero": [str(node) for node in zero_nodes],
        },
        "history": history,
        "summary": make_summary(history, work_graph.number_of_nodes(), stop_reason),
    }


if __name__ == "__main__":
    # Demo: scale-free network, 100 devices, one Patient Zero.
    demo_graph = nx.barabasi_albert_graph(100, 2, seed=1)

    result = run_simulation(
        demo_graph,
        patient_zero=0,
        infection_prob=0.25,
        recovery_prob=0.05,
        seed=42,
    )

    print("Step  Bots  Vulnerable  Patched")
    for snapshot in result["history"]:
        m = snapshot["metrics"]
        print(
            str(snapshot["step"]).rjust(4),
            str(m["bots"]).rjust(5),
            str(m["vulnerable"]).rjust(11),
            str(m["patched"]).rjust(8),
        )

    print()
    for key in result["summary"]:
        print(key + ":", result["summary"][key])
