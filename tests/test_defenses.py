import networkx as nx

from backend.defenses import random_prepatch, targeted_prepatch
from backend.propagation import COMPROMISED, PATCHED, run_simulation

def test_random_prepatch_respects_budget_and_reserves_patient_zero():
    graph = nx.path_graph(10)
    patient_zero = 0

    initial_states = random_prepatch(
        graph,
        patient_zero=patient_zero,
        defense_budget=0.20,
        seed=42,
    )

    assert list(initial_states.values()) == [PATCHED, PATCHED]
    assert patient_zero not in initial_states
    assert all(device_id in graph for device_id in initial_states)

def test_random_prepatch_is_visible_in_step_zero():
    graph = nx.path_graph(10)
    patient_zero = 0
    initial_states = random_prepatch(
        graph, patient_zero=patient_zero, defense_budget=0.30, seed=42
    )

    result = run_simulation(
        graph,
        patient_zero=patient_zero,
        infection_prob=0.0,
        recovery_prob=0.0,
        max_steps=0,
        initial_states=initial_states
    )

    snapshot = result["history"][0]
    patched_ids = {
        node["id"] for node in snapshot["nodes"] if node["state"] == PATCHED
    }
    assert len(patched_ids) == 3
    assert {str(device_id) for device_id in initial_states} == patched_ids
    assert {"id": str(patient_zero), "state": COMPROMISED} in snapshot["nodes"]

def test_targeted_prepatch_selects_highest_degree_eligible_device():
    graph = nx.Graph()
    graph.add_edges_from([(0, 1), (0, 2), (0, 3), (1, 4)])
    patient_zero = 0

    initial_states = targeted_prepatch(
        graph,
        patient_zero=patient_zero,
        defense_budget=0.20,
    )

    assert initial_states == {1: PATCHED}