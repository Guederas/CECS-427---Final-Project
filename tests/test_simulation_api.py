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



@pytest.mark.parametrize("strategy", ["quarantine", "targeted_cleanup"])
def test_detection_extremes_and_retry(client, strategy):
    # With no edges, only the bot's recovery draw falls between detection draws.
    body = path_request(edges=[], defense=strategy, defenseBudget=0.2, seed=0,
                        infectionProb=0, recoveryProb=0)
    baseline = post(client, "simulation", {**body, "defense": "none"})
    assert post(client, "simulation", {**body, "detectionProb": 0}) == baseline

    default = post(client, "simulation", body)
    assert post(client, "simulation", {**body, "detectionProb": 1}) == default
    assert default["summary"]["timeToContainment"] == 1

    # Seed 0 misses at step 1 (0.844), then detects the same bot at step 2 (0.421).
    imperfect = post(client, "simulation", {**body, "detectionProb": 0.5})
    assert imperfect == post(client, "simulation", {**body, "detectionProb": 0.5})
    assert [s["metrics"]["compromised"] for s in imperfect["history"]] == [1, 1, 0]
    assert imperfect["summary"]["timeToContainment"] == 2


@pytest.mark.parametrize(("strategy", "treated"), [
    ("quarantine", "quarantined"), ("targeted_cleanup", "patched"),
])
def test_exhausted_defense_stalls_after_last_intervention(client, strategy, treated):
    edges = [{"source": str(u), "target": str(v)} for u, v in nx.complete_graph(5).edges]
    body = path_request(edges=edges, patientZero="0", seed=5, defense=strategy,
                        defenseBudget=0.20, detectionProb=0.50, infectionProb=1, recoveryProb=0)
    result = post(client, "simulation", {**body, "maxSteps": 10})
    assert [s["step"] for s in result["history"]] == [0, 1, 2]
    metrics = [s["metrics"] for s in result["history"]]
    assert [m["compromised"] for m in metrics] == [1, 5, 4]
    assert [m[treated] for m in metrics] == [0, 0, 1]
    assert result["summary"]["stopReason"] == "stalled"
    assert result["summary"]["duration"] == 2
    assert post(client, "simulation", {**body, "maxSteps": 50}) == result


def test_spread_continues_after_cleanup_spends_its_budget(client):
    body = path_request(patientZero="0", seed=0, defense="targeted_cleanup", defenseBudget=0.2,
                        detectionProb=0.5, infectionProb=1, recoveryProb=0)
    result = post(client, "simulation", body)
    metrics = [s["metrics"] for s in result["history"]]
    assert [m["patched"] for m in metrics] == [0, 0, 1, 1, 1]
    assert [m["vulnerable"] for m in metrics] == [4, 3, 2, 1, 0]
    assert result["summary"]["stopReason"] == "stalled"


def test_comparison_forwards_detection_to_each_strategy(client):
    settings = {"defenses": ["quarantine", "targeted_cleanup"], "trials": 1,
                "nodeCount": 5, "infectionProb": 0, "recoveryProb": 0, "defenseBudget": 0.2}
    for probability, duration, contained in [(0, 0, 0), (1, 1, 100)]:
        rows = post(client, "experiment", {**settings, "detectionProb": probability})["results"]
        for row in rows:
            assert row["duration"]["mean"] == duration
            assert row["containmentRate"] == contained


@pytest.mark.parametrize("route", ["simulation", "experiment"])
@pytest.mark.parametrize("invalid", [-0.1, 1.1, True, "0.5"])
def test_invalid_detection_probability(client, route, invalid):
    response = client.post("/api/" + route, json=path_request(detectionProb=invalid))
    assert response.status_code == 400
    assert "detectionProb" in response.get_json()["detail"]


def test_experiment_strategy_default(client):
    body = {"trials": 1, "nodeCount": 5}
    assert [r["defense"] for r in post(client, "experiment", body)["results"]] == ["none"]
    body["defense"] = "quarantine"
    assert [r["defense"] for r in post(client, "experiment", body)["results"]] == ["quarantine"]
