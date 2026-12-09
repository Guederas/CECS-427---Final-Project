"""Tests for backend/analysis.py — centrality, connectivity, and bot proximity."""

from __future__ import annotations

import networkx as nx
import pytest

from backend.analysis import (
    COMPROMISED,
    PATCHED,
    QUARANTINED,
    VULNERABLE,
    average_bot_proximity,
    average_shortest_path,
    betweenness_centrality_scores,
    bot_proximity,
    calculate_metrics,
    component_stats,
    degree_centrality_scores,
    influential_nodes,
    rank_nodes,
    resolve_states,
)


# --- Fixtures ---------------------------------------------------------------


@pytest.fixture
def path5() -> nx.Graph:
    """0—1—2—3—4"""
    return nx.path_graph(5)


@pytest.fixture
def star() -> nx.Graph:
    """Hub 0 connected to 1..4."""
    return nx.star_graph(4)


@pytest.fixture
def disconnected() -> nx.Graph:
    """Two triangles: {0,1,2} and {3,4,5}."""
    g = nx.Graph()
    g.add_edges_from([(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)])
    return g


# --- resolve_states ---------------------------------------------------------


def test_resolve_states_defaults_to_vulnerable(path5):
    states = resolve_states(path5)
    assert states == {i: VULNERABLE for i in range(5)}


def test_resolve_states_from_node_attributes(path5):
    nx.set_node_attributes(path5, {0: COMPROMISED, 2: PATCHED}, "state")
    states = resolve_states(path5)
    assert states[0] == COMPROMISED
    assert states[2] == PATCHED
    assert states[1] == VULNERABLE


def test_resolve_states_from_dict_and_snapshot_list(path5):
    as_dict = resolve_states(path5, {0: COMPROMISED, 1: PATCHED})
    assert as_dict[0] == COMPROMISED
    assert as_dict[1] == PATCHED

    snapshot = [
        {"id": "0", "state": COMPROMISED},
        {"id": "1", "state": QUARANTINED},
    ]
    as_list = resolve_states(path5, snapshot)
    assert as_list[0] == COMPROMISED
    assert as_list[1] == QUARANTINED
    assert as_list[2] == VULNERABLE


# --- Centrality & rankings --------------------------------------------------


def test_star_hub_is_highest_degree_and_betweenness(star):
    degree = degree_centrality_scores(star)
    betweenness = betweenness_centrality_scores(star)
    assert rank_nodes(degree, top_n=1) == [0]
    assert rank_nodes(betweenness, top_n=1) == [0]
    assert influential_nodes(star, "degree", top_n=1) == [0]
    assert influential_nodes(star, "betweenness", top_n=1) == [0]


def test_path_endpoints_have_lowest_degree(path5):
    scores = degree_centrality_scores(path5)
    ranked = rank_nodes(scores)
    assert ranked[-1] in (0, 4)
    assert ranked[0] in (1, 2, 3)


def test_rank_nodes_tie_break_is_deterministic():
    # Equal scores → sorted by node id ascending among ties.
    scores = {2: 0.5, 0: 0.5, 1: 0.9}
    assert rank_nodes(scores) == [1, 0, 2]


def test_influential_nodes_rejects_bad_method(path5):
    with pytest.raises(ValueError):
        influential_nodes(path5, method="pagerank")  # type: ignore[arg-type]


# --- Components & paths -----------------------------------------------------


def test_component_stats_connected(path5):
    stats = component_stats(path5)
    assert stats["components"] == 1
    assert stats["largestComponent"] == 5
    assert stats["largestComponentFraction"] == 1.0


def test_component_stats_disconnected(disconnected):
    stats = component_stats(disconnected)
    assert stats["components"] == 2
    assert stats["largestComponent"] == 3
    assert stats["largestComponentFraction"] == 0.5


def test_average_shortest_path_on_path(path5):
    # Path of 5 nodes: mean distance = 2.0
    assert average_shortest_path(path5) == pytest.approx(2.0)


def test_average_shortest_path_uses_largest_component(disconnected):
    # Each triangle LCC size 3 → avg path length 1.0
    assert average_shortest_path(disconnected) == pytest.approx(1.0)


def test_average_shortest_path_none_for_tiny_graph():
    assert average_shortest_path(nx.Graph()) is None
    assert average_shortest_path(nx.empty_graph(1)) is None


# --- Bot proximity ----------------------------------------------------------


def test_bot_proximity_along_path(path5):
    # Bot at 0 → clean distances: 1:1, 2:2, 3:3, 4:4
    prox = bot_proximity(path5, {0: COMPROMISED})
    assert 0 not in prox
    assert prox == {1: 1, 2: 2, 3: 3, 4: 4}
    assert average_bot_proximity(path5, {0: COMPROMISED}) == pytest.approx(2.5)


def test_bot_proximity_uses_nearest_of_multiple_bots(path5):
    # Bots at both ends → middle node is 2 hops from either.
    prox = bot_proximity(path5, {0: COMPROMISED, 4: COMPROMISED})
    assert prox[2] == 2
    assert prox[1] == 1
    assert prox[3] == 1


def test_bot_proximity_unreachable_across_components(disconnected):
    prox = bot_proximity(disconnected, {0: COMPROMISED})
    assert prox[1] == 1
    assert prox[2] == 1
    assert prox[3] is None
    assert prox[4] is None
    assert prox[5] is None
    # Average only over reachable clean nodes in the infected component.
    assert average_bot_proximity(disconnected, {0: COMPROMISED}) == pytest.approx(1.0)


def test_bot_proximity_none_when_no_bots(path5):
    prox = bot_proximity(path5, {i: VULNERABLE for i in range(5)})
    assert all(v is None for v in prox.values())
    assert average_bot_proximity(path5) is None


def test_patched_and_quarantined_count_as_clean(path5):
    states = {
        0: COMPROMISED,
        1: PATCHED,
        2: QUARANTINED,
        3: VULNERABLE,
        4: VULNERABLE,
    }
    prox = bot_proximity(path5, states)
    assert set(prox) == {1, 2, 3, 4}
    assert prox[1] == 1


# --- calculate_metrics ------------------------------------------------------


def test_average_bot_proximity_uses_only_reachable_vulnerable_devices():
    graph = nx.path_graph(4)
    graph.add_node(4)  # Unreachable vulnerable device.
    states = {0: COMPROMISED, 1: PATCHED, 2: VULNERABLE, 3: VULNERABLE}
    assert average_bot_proximity(graph, states) == 2.5
    states.update({2: PATCHED, 3: PATCHED})
    assert average_bot_proximity(graph, states) is None


def test_calculate_metrics_structure_and_values(star):
    states = {0: COMPROMISED, 1: VULNERABLE, 2: VULNERABLE, 3: PATCHED, 4: VULNERABLE}
    metrics = calculate_metrics(star, states)

    assert metrics["nodes"] == 5
    assert metrics["edges"] == 4
    assert metrics["avgDegree"] == pytest.approx(1.6)
    assert metrics["components"] == 1
    assert metrics["largestComponent"] == 5
    assert metrics["highestDegreeNode"] == "0"
    assert metrics["highestBetweennessNode"] == "0"
    assert metrics["bots"] == 1
    assert metrics["percentCompromised"] == pytest.approx(20.0)
    assert metrics["stateCounts"][COMPROMISED] == 1
    assert metrics["stateCounts"][PATCHED] == 1
    assert metrics["avgBotProximity"] == pytest.approx(1.0)
    assert metrics["botProximity"]["1"] == 1
    assert "0" not in metrics["botProximity"]
    assert metrics["influentialByDegree"][0] == "0"


def test_calculate_metrics_accepts_snapshot_list(path5):
    snapshot = [{"id": str(i), "state": VULNERABLE} for i in range(5)]
    snapshot[2]["state"] = COMPROMISED
    metrics = calculate_metrics(path5, snapshot)
    assert metrics["bots"] == 1
    assert metrics["botProximity"]["0"] == 2
    assert metrics["botProximity"]["4"] == 2
    assert metrics["avgBotProximity"] == pytest.approx(1.5)


def test_calculate_metrics_empty_graph():
    metrics = calculate_metrics(nx.Graph())
    assert metrics["nodes"] == 0
    assert metrics["bots"] == 0
    assert metrics["percentCompromised"] == 0.0
    assert metrics["highestDegreeNode"] is None
    assert metrics["avgBotProximity"] is None


def test_calculate_metrics_rejects_directed_graph():
    with pytest.raises(TypeError):
        calculate_metrics(nx.DiGraph([(0, 1)]))


def test_percent_compromised_all_bots():
    g = nx.complete_graph(4)
    states = {i: COMPROMISED for i in range(4)}
    metrics = calculate_metrics(g, states)
    assert metrics["percentCompromised"] == 100.0
    assert metrics["avgBotProximity"] is None  # no clean devices
