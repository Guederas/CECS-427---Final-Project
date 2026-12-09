"""Cross-module regression checks for the public simulation and experiment routes."""

import networkx as nx
import pytest

from backend import experiments
from backend.app import app


@pytest.fixture
def client():
    return app.test_client()


def path_request(**settings):
    return {
        "nodes": [{"id": str(i)} for i in range(5)],
        "edges": [{"source": str(i), "target": str(i + 1)} for i in range(4)],
        "patientZero": "2",
        "seed": 6,
        **settings,
    }


def post(client, route, body):
    response = client.post("/api/" + route, json=body)
    assert response.status_code == 200, response.get_json()
    return response.get_json()


@pytest.mark.parametrize("strategy", ["quarantine", "targeted_cleanup"])
@pytest.mark.parametrize("budget", [0.0, 0.1])
def test_zero_effective_budget_matches_baseline(client, strategy, budget):
    body = path_request(infectionProb=0, recoveryProb=0, defenseBudget=budget)
    baseline = post(client, "simulation", {**body, "defense": "none"})
    assert baseline["summary"]["stopReason"] == "stalled"
    assert post(client, "simulation", {**body, "defense": strategy}) == baseline


def test_experiment_measures_final_components_and_preserves_input(client, monkeypatch):
    graph = nx.path_graph(5)
    original_edges = set(graph.edges)
    monkeypatch.setattr(experiments, "generate_network", lambda *args: graph)
    # Trial seed 6 selects the center of the path as Patient Zero.
    results = post(client, "experiment", {
        "seed": 6, "defenses": ["quarantine", "none"], "defenseBudget": 0.2, "trials": 1,
    })["results"]
    # Quarantine leaves {0,1}, {2}, {3,4}. The baseline keeps all five connected.
    assert [r["largestConnectedComponent"]["mean"] for r in results] == [2, 5]
    assert [r["trialResults"][0]["largestConnectedComponent"] for r in results] == [2, 5]
    assert set(graph.edges) == original_edges


def test_experiment_strategy_default(client):
    body = {"trials": 1, "nodeCount": 5}
    assert [r["defense"] for r in post(client, "experiment", body)["results"]] == ["none"]
    body["defense"] = "quarantine"
    assert [r["defense"] for r in post(client, "experiment", body)["results"]] == ["quarantine"]
