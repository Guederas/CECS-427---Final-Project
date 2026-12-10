import random
import pytest
import networkx as nx

from backend.defenses import random_prepatch, targeted_prepatch, make_quarantine_hook, make_targeted_cleanup_hook, apply_defense
from backend.propagation import COMPROMISED, PATCHED, QUARANTINED, VULNERABLE, run_simulation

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

def test_quarantine_stops_patient_zero_before_first_spread():
    graph = nx.path_graph(5)
    patient_zero = 0
    hook = make_quarantine_hook(defense_budget=0.20)

    result = run_simulation(
        graph,
        patient_zero=patient_zero,
        infection_prob=1.00,
        recovery_prob=0.0,
        max_steps=1,
        step_hook=hook
    )

    first_step = result["history"][1]
    states = {node["id"]: node["state"] for node in first_step["nodes"]}

    assert states[str(patient_zero)] == QUARANTINED
    assert states["1"] == VULNERABLE

def test_quarantine_removes_only_edges_touching_the_compromised_device():
    graph = nx.path_graph(5)
    states = {device_id: VULNERABLE for device_id in graph}
    states[2] = COMPROMISED
    hook = make_quarantine_hook(defense_budget=0.20)

    hook(1, graph, states, random.Random(42))

    assert 2 in graph
    assert graph.degree[2] == 0
    assert graph.has_edge(0, 1)
    assert graph.has_edge(3, 4)

def test_quarantine_budget_is_shared_across_steps():
    graph = nx.path_graph(10)
    states = {device_id: VULNERABLE for device_id in graph}
    hook = make_quarantine_hook(defense_budget=0.20)
    rng = random.Random(42)

    states[2] = COMPROMISED
    hook(1, graph, states, rng)
    assert states[2] == QUARANTINED

    states[5] = COMPROMISED
    states[8] = COMPROMISED
    hook(2, graph, states, rng)

    assert list(states.values()).count(QUARANTINED) == 2
    assert [states[5], states[8]].count(COMPROMISED) == 1

def test_targeted_cleanup_patches_highest_degree_compromised_device():
    graph = nx.Graph()
    graph.add_edges_from([(0, 1), (0, 2), (0, 3), (1, 4)])
    states = {device_id: VULNERABLE for device_id in graph}
    states[1] = COMPROMISED
    states[4] = COMPROMISED
    hook = make_targeted_cleanup_hook(defense_budget=0.20)

    hook(1, graph, states, random.Random(42))

    assert states[0] == VULNERABLE
    assert states[1] == PATCHED
    assert states[4] == COMPROMISED

def test_apply_defense_connects_targeted_patching_to_simulation():
    graph = nx.Graph()
    graph.add_edges_from([(0, 1), (0, 2), (0, 3), (1, 4)])
    patient_zero = 0

    defense_args = apply_defense(
        graph,
        patient_zero=patient_zero,
        defense="targeted_patching",
        defense_budget=0.20,
        seed=42,
    )

    result = run_simulation(
        graph,
        patient_zero=patient_zero,
        infection_prob=0.0,
        recovery_prob=0.0,
        max_steps=0,
        **defense_args,
    )

    snapshot = result["history"][0]
    states = {node["id"]: node["state"] for node in snapshot["nodes"]}
    assert states[str(patient_zero)] == COMPROMISED
    assert states["1"] == PATCHED
    assert list(states.values()).count(PATCHED) == 1

@pytest.mark.parametrize(
    ("defense", "expected_zero_state", "expected_patch_count"),
    [
        ("none", COMPROMISED, 0),
        ("random_patching", COMPROMISED, 1),
        ("quarantine", QUARANTINED, 0),
        ("targeted_cleanup", PATCHED, 1),
    ],
)
def test_apply_defense_runs_selected_strategy(
    defense, expected_zero_state, expected_patch_count
):
    graph = nx.path_graph(5)
    patient_zero = 0
    defense_args = apply_defense(
        graph, patient_zero, defense=defense, defense_budget=0.20, seed=42
    )

    result = run_simulation(
        graph, patient_zero=patient_zero,
        infection_prob=0.0,
        recovery_prob=0.0,
        max_steps=1,
        seed=42,
        **defense_args,
    )

    final_snapshot = result["history"][-1]
    states = {node["id"]: node["state"] for node in final_snapshot["nodes"]}
    assert states[str(patient_zero)] == expected_zero_state
    assert list(states.values()).count(PATCHED) == expected_patch_count

def test_targeted_cleanup_carries_unused_budget_to_next_step():
    graph = nx.path_graph(5)
    states = {device_id: VULNERABLE for device_id in graph}
    hook = make_targeted_cleanup_hook(defense_budget=0.40)
    rng = random.Random(42)

    states[0] = COMPROMISED
    hook(1, graph, states, rng)
    assert states[0] == PATCHED

    states[2] = COMPROMISED
    states[4] = COMPROMISED
    hook(2, graph, states, rng)
    assert states[2] == PATCHED
    assert states[4] == COMPROMISED


@pytest.mark.parametrize("factory, outcome", [
    (make_quarantine_hook, QUARANTINED), (make_targeted_cleanup_hook, PATCHED),
])
def test_imperfect_detection_samples_each_candidate_before_prioritizing(factory, outcome):
    graph = nx.star_graph(4)
    states = {n: COMPROMISED for n in graph}
    # Seed 0 detects devices 2 and 3 only on this step, missing the hub.
    hook = factory(0.4, detection_prob=0.5)
    hook(1, graph, states, random.Random(0))
    assert {n for n in states if states[n] == outcome} == {2, 3}


def test_random_patching_is_repeatable_with_the_same_seed():
    graph = nx.path_graph(10)
    settings = {
        "patient_zero": 0,
        "defense": "random_patching",
        "defense_budget": 0.20,
        "seed": 42,
    }

    first_run = apply_defense(graph, **settings)
    second_run = apply_defense(graph, **settings)

    assert first_run == second_run

@pytest.mark.parametrize(
    "defense",
    ["random_patching", "targeted_patching", "quarantine", "targeted_cleanup"],
)
def test_zero_defense_budget_allows_normal_spread(defense):
    graph = nx.path_graph(5)
    defense_args = apply_defense(
        graph, patient_zero=0, defense=defense, defense_budget=0.0, seed=42
    )

    result = run_simulation(
        graph,
        patient_zero=0,
        infection_prob=1.0,
        recovery_prob=0.0,
        max_steps=1,
        seed=42,
        **defense_args,
    )

    states = {node["id"]: node["state"] for node in result["history"][1]["nodes"]}

    expected = {
        "0": COMPROMISED, "1": COMPROMISED, "2":VULNERABLE, 
        "3": VULNERABLE, "4": VULNERABLE}
    assert states == expected