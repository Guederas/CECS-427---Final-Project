# Tests malware propagation rules, recovery behavior, edge cases, and reproducibility.
"""Tests for backend/propagation.py."""

import os
import sys

import networkx as nx
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.propagation import (  # noqa: E402
    COMPROMISED,
    PATCHED,
    QUARANTINED,
    VULNERABLE,
    run_simulation,
)


def states_at(result, step):
    return {n["id"]: n["state"] for n in result["history"][step]["nodes"]}


def final_states(result):
    return states_at(result, -1)


# --- Required behaviors ----------------------------------------------------


def test_zero_infection_never_spreads():
    g = nx.complete_graph(20)
    result = run_simulation(g, 0, infection_prob=0.0, recovery_prob=0.0, seed=1)
    for snap in result["history"]:
        assert snap["metrics"]["bots"] == 1
    assert result["summary"]["All devices compromised at some point"] == 1


def test_full_infection_no_recovery_reaches_all_reachable_nodes():
    g = nx.path_graph(15)
    result = run_simulation(g, 0, infection_prob=1.0, recovery_prob=0.0, seed=1)
    assert all(s == COMPROMISED for s in final_states(result).values())
    assert result["summary"]["percentEverCompromised"] == 100.0


def test_zero_recovery_means_bots_never_recover():
    g = nx.erdos_renyi_graph(50, 0.1, seed=3)
    result = run_simulation(
        g, 0, infection_prob=0.3, recovery_prob=0.0, max_steps=30, seed=5
    )
    bots = [h["metrics"]["bots"] for h in result["history"]]
    assert bots == sorted(bots)  # never decreases
    assert all(h["metrics"]["newRecoveries"] == 0 for h in result["history"])
    assert all(h["metrics"]["patched"] == 0 for h in result["history"])


def test_malware_cannot_cross_disconnected_components():
    g = nx.disjoint_union(nx.complete_graph(5), nx.complete_graph(5))
    result = run_simulation(g, 0, infection_prob=1.0, recovery_prob=0.0, seed=1)
    final = final_states(result)
    assert all(final[str(n)] == COMPROMISED for n in range(5))
    assert all(final[str(n)] == VULNERABLE for n in range(5, 10))


def test_fixed_seed_reproduces_same_simulation():
    g = nx.barabasi_albert_graph(60, 2, seed=7)
    kwargs = dict(infection_prob=0.3, recovery_prob=0.1, max_steps=40, seed=123)
    a = run_simulation(g, 0, **kwargs)
    b = run_simulation(g, 0, **kwargs)
    assert a == b


def test_different_seeds_can_differ():
    g = nx.barabasi_albert_graph(80, 2, seed=7)
    runs = {
        tuple(
            h["metrics"]["bots"]
            for h in run_simulation(
                g, 0, infection_prob=0.3, recovery_prob=0.1, max_steps=30, seed=s
            )["history"]
        )
        for s in range(10)
    }
    assert len(runs) > 1


# --- Synchronous update ----------------------------------------------------


def test_newly_compromised_nodes_do_not_infect_in_same_step():
    g = nx.path_graph(6)
    result = run_simulation(g, 0, infection_prob=1.0, recovery_prob=0.0, seed=1)
    # With p = 1 the front advances exactly one hop per step.
    for step in range(len(result["history"])):
        compromised = {
            int(k) for k, v in states_at(result, step).items() if v == COMPROMISED
        }
        assert compromised == set(range(step + 1))


# --- Recovery / patched / quarantined --------------------------------------


def test_full_recovery_patches_everything_and_contains():
    g = nx.path_graph(5)
    result = run_simulation(g, 0, infection_prob=1.0, recovery_prob=1.0, seed=1)
    assert result["summary"]["contained"] is True
    assert result["summary"]["stopReason"] == "contained"
    assert result["history"][-1]["metrics"]["bots"] == 0
    assert states_at(result, -1)["0"] == PATCHED


def test_patched_nodes_block_spread():
    g = nx.path_graph(5)  # 0-1-2-3-4, node 2 patched
    result = run_simulation(
        g,
        0,
        infection_prob=1.0,
        recovery_prob=0.0,
        initial_states={2: PATCHED},
        seed=1,
    )
    final = final_states(result)
    assert final["0"] == COMPROMISED and final["1"] == COMPROMISED
    assert final["2"] == PATCHED
    assert final["3"] == VULNERABLE and final["4"] == VULNERABLE


def test_quarantined_nodes_block_spread():
    g = nx.path_graph(4)
    result = run_simulation(
        g,
        0,
        infection_prob=1.0,
        recovery_prob=0.0,
        initial_states={1: QUARANTINED},
        seed=1,
    )
    final = final_states(result)
    assert final["1"] == QUARANTINED
    assert final["2"] == VULNERABLE and final["3"] == VULNERABLE


def test_multiple_patient_zero():
    g = nx.path_graph(7)
    result = run_simulation(g, [0, 6], infection_prob=1.0, recovery_prob=0.0, seed=1)
    assert result["history"][0]["metrics"]["bots"] == 2
    assert result["parameters"]["patientZero"] == ["0", "6"]


# --- Step hook -------------------------------------------------------------


def test_step_hook_can_quarantine_and_remove_edges():
    g = nx.path_graph(6)

    def hook(step, graph, states, rng):
        if step == 2:
            states[2] = QUARANTINED
            graph.remove_edges_from(list(graph.edges(2)))

    result = run_simulation(
        g, 0, infection_prob=1.0, recovery_prob=0.0, max_steps=10, seed=1, step_hook=hook
    )
    final = final_states(result)
    assert final["2"] == QUARANTINED
    assert final["3"] == VULNERABLE
    assert g.number_of_edges() == 5  # input graph untouched


def test_custom_hook_without_exhaustion_signal_can_act_after_idle_steps():
    def delayed_patch(step, graph, states, rng):
        if step == 3:
            states[0] = PATCHED

    result = run_simulation(nx.path_graph(2), 0, 0, 0, step_hook=delayed_patch)
    assert result["summary"]["duration"] == 3
    assert result["summary"]["stopReason"] == "contained"


def test_step_hook_invalid_state_rejected():
    g = nx.path_graph(3)

    def hook(step, graph, states, rng):
        states[1] = "broken"

    with pytest.raises(ValueError):
        run_simulation(g, 0, 1.0, 0.0, seed=1, step_hook=hook)


# --- Output structure ------------------------------------------------------


def test_history_format_and_step_zero():
    g = nx.path_graph(4)
    result = run_simulation(g, 1, infection_prob=0.5, recovery_prob=0.1, seed=2)
    first = result["history"][0]
    assert first["step"] == 0
    assert first["metrics"]["bots"] == 1
    assert {n["id"] for n in first["nodes"]} == {"0", "1", "2", "3"}
    assert all(isinstance(n["id"], str) for n in first["nodes"])
    for i, snap in enumerate(result["history"]):
        assert snap["step"] == i
        m = snap["metrics"]
        assert m["bots"] + m["vulnerable"] + m["patched"] + m["quarantined"] == 4


def test_summary_values():
    g = nx.path_graph(5)
    result = run_simulation(g, 0, infection_prob=1.0, recovery_prob=0.0, seed=1)
    s = result["summary"]
    assert s["Max number of bots achieved"] == 5
    assert s["How long to achieve max number of bots"] == 4
    assert s["All devices compromised at some point"] == 5
    assert s["contained"] is False
    assert s["stopReason"] == "stalled"
    assert s["duration"] == 4


def test_max_steps_limits_history():
    g = nx.path_graph(50)
    result = run_simulation(
        g, 0, infection_prob=1.0, recovery_prob=0.0, max_steps=5, seed=1
    )
    assert len(result["history"]) == 6
    assert result["summary"]["stopReason"] == "max_steps"


def test_input_graph_not_modified():
    g = nx.complete_graph(8)
    before = (set(g.nodes()), set(g.edges()))
    run_simulation(g, 0, 0.5, 0.2, seed=1)
    assert (set(g.nodes()), set(g.edges())) == before


# --- Input validation ------------------------------------------------------


@pytest.mark.parametrize("bad", [-0.1, 1.5])
def test_invalid_probabilities(bad):
    g = nx.path_graph(3)
    with pytest.raises(ValueError):
        run_simulation(g, 0, bad, 0.1)
    with pytest.raises(ValueError):
        run_simulation(g, 0, 0.1, bad)


def test_patient_zero_not_in_graph():
    with pytest.raises(ValueError):
        run_simulation(nx.path_graph(3), 99, 0.5, 0.1)


def test_patient_zero_cannot_be_patched():
    with pytest.raises(ValueError):
        run_simulation(nx.path_graph(3), 0, 0.5, 0.1, initial_states={0: PATCHED})


def test_invalid_initial_state():
    with pytest.raises(ValueError):
        run_simulation(nx.path_graph(3), 0, 0.5, 0.1, initial_states={1: "zombie"})


def test_invalid_max_steps():
    with pytest.raises(ValueError):
        run_simulation(nx.path_graph(3), 0, 0.5, 0.1, max_steps=-1)


# --- Topology / edge cases -------------------------------------------------


@pytest.mark.parametrize("n", [10, 50, 100, 500])
def test_various_sizes_run(n):
    g = nx.watts_strogatz_graph(n, 4, 0.1, seed=1)
    result = run_simulation(g, 0, 0.25, 0.05, max_steps=50, seed=1)
    assert len(result["history"][0]["nodes"]) == n


def test_hub_vs_leaf_patient_zero_on_star():
    g = nx.star_graph(10)  # node 0 is the hub
    hub = run_simulation(g, 0, 1.0, 0.0, seed=1)
    leaf = run_simulation(g, 1, 1.0, 0.0, seed=1)
    assert hub["summary"]["duration"] == 1
    assert leaf["summary"]["duration"] == 2


def test_single_node_graph():
    g = nx.Graph()
    g.add_node(0)
    result = run_simulation(g, 0, 1.0, 0.0, seed=1)
    assert result["summary"]["All devices compromised at some point"] == 1
