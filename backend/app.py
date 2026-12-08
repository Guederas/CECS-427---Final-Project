"""Flask API that connects the frontend to the backend simulation modules."""

from __future__ import annotations

import math
import random
from typing import Any

import networkx as nx
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from .analysis import average_bot_proximity, influential_nodes
from .network_templates import build_network
from .propagation import (
    COMPROMISED,
    PATCHED,
    QUARANTINED,
    run_simulation as propagate,
)
from .resilience import calculate_downtime, service_metrics

app = Flask(__name__)

DEFAULT_MAX_STEPS = 50
MAX_STEPS = 500
DEFENSES = {"none", "random_patching", "targeted_patching", "quarantine", "targeted_cleanup"}
NETWORK_REQUEST_FIELDS = ("networkType", "nodeCount", "avgDegree", "seed")


def _body() -> dict[str, Any]:
    body = request.get_json(silent=False)
    if not isinstance(body, dict):
        raise ValueError("Request body must be a JSON object")
    return body


def _number(body: dict[str, Any], name: str, default: float) -> float:
    value = body.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _integer(body: dict[str, Any], name: str, default: int) -> int:
    value = body.get(name, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    return value


def _node_id(value: Any) -> Any:
    """Convert frontend numeric string IDs back to NetworkX integer IDs."""
    if isinstance(value, bool) or value is None:
        raise ValueError("Node IDs must be strings or integers")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            as_integer = int(value)
        except ValueError:
            return value
        return as_integer if str(as_integer) == value else value
    raise ValueError("Node IDs must be strings or integers")


def _graph_from_request(body: dict[str, Any]) -> nx.Graph:
    """Rebuild exactly the graph shown by the frontend, including isolates."""
    nodes = body.get("nodes")
    edges = body.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("nodes and edges must be arrays")

    graph = nx.Graph()
    node_ids = []
    for node in nodes:
        if not isinstance(node, dict) or "id" not in node:
            raise ValueError("Each node must be an object with an id")
        node_id = _node_id(node["id"])
        if node_id in node_ids:
            raise ValueError(f"Duplicate node id: {node_id}")
        node_ids.append(node_id)
    graph.add_nodes_from(node_ids)

    for edge in edges:
        if not isinstance(edge, dict) or "source" not in edge or "target" not in edge:
            raise ValueError("Each edge must have source and target ids")
        source, target = _node_id(edge["source"]), _node_id(edge["target"])
        if source not in graph or target not in graph:
            raise ValueError("Every edge endpoint must refer to a supplied node")
        graph.add_edge(source, target)
    return graph


def _budget_count(node_count: int, fraction: float) -> int:
    if not 0 <= fraction <= 0.5:
        raise ValueError("defenseBudget must be between 0 and 0.5")
    if fraction == 0:
        return 0
    # Round to the nearest device, with a positive budget protecting at least one.
    return min(node_count, max(1, math.floor(node_count * fraction + 0.5)))


def _defense_plan(
    graph: nx.Graph,
    strategy: str,
    fraction: float,
    patient_zero: Any,
    seed: int | None,
) -> tuple[dict[Any, str], Any]:
    """Translate the selected defense into propagation's initial-state/hook API.

    Person 4's defense rules use the shared ``initial_states`` and ``step_hook``
    extension points provided by ``propagation.run_simulation``.
    """
    if strategy not in DEFENSES:
        raise ValueError(f"defense must be one of {sorted(DEFENSES)}")
    budget = _budget_count(graph.number_of_nodes(), fraction)
    initial_states: dict[Any, str] = {}
    rng = random.Random(seed)

    if strategy in {"random_patching", "targeted_patching"} and budget:
        candidates = [node for node in graph if node != patient_zero]
        if strategy == "random_patching":
            chosen = rng.sample(candidates, min(budget, len(candidates)))
        else:
            ranked = influential_nodes(graph, "degree")
            chosen = [node for node in ranked if node in candidates][:budget]
        initial_states = {node: PATCHED for node in chosen}

    if strategy not in {"quarantine", "targeted_cleanup"} or budget == 0:
        return initial_states, None

    target_state = QUARANTINED if strategy == "quarantine" else PATCHED

    def step_hook(step: int, work_graph: nx.Graph, states: dict[Any, str], rng: random.Random) -> None:
        active_bots = [node for node, state in states.items() if state == COMPROMISED]
        ranked = influential_nodes(work_graph, "degree")
        chosen = [node for node in ranked if node in active_bots][:budget]
        for node in chosen:
            states[node] = target_state

    return initial_states, step_hook


def simulate_graph(graph: nx.Graph, body: dict[str, Any]) -> dict[str, Any]:
    """Run propagation and add the per-step metrics required by the frontend."""
    if graph.is_directed():
        raise ValueError("Only undirected networks are supported")
    if graph.number_of_nodes() == 0:
        raise ValueError("The network must contain at least one node")

    patient_zero = _node_id(body.get("patientZero"))
    if patient_zero not in graph:
        raise ValueError("patientZero must match a node id in the network")
    infection_prob = _number(body, "infectionProb", 0.25)
    recovery_prob = _number(body, "recoveryProb", 0.05)
    defense_budget = _number(body, "defenseBudget", 0.1)
    max_steps = _integer(body, "maxSteps", DEFAULT_MAX_STEPS)
    seed = body.get("seed", 42)
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
        raise ValueError("seed must be a non-negative integer or null")
    if not 0 <= max_steps <= MAX_STEPS:
        raise ValueError(f"maxSteps must be between 0 and {MAX_STEPS}")

    strategy = body.get("defense", "none")
    initial_states, step_hook = _defense_plan(
        graph, strategy, defense_budget, patient_zero, seed
    )
    result = propagate(
        graph,
        patient_zero=patient_zero,
        infection_prob=infection_prob,
        recovery_prob=recovery_prob,
        max_steps=max_steps,
        seed=seed,
        initial_states=initial_states,
        step_hook=step_hook,
    )

    history = []
    for snapshot in result["history"]:
        raw = snapshot["metrics"]
        states = snapshot["nodes"]
        counts = {
            "vulnerable": raw["vulnerable"],
            "compromised": raw["bots"],
            "patched": raw["patched"],
            "quarantined": raw["quarantined"],
        }
        history.append(
            {
                "step": snapshot["step"],
                "nodes": states,
                "metrics": {
                    **counts,
                    **service_metrics(counts["compromised"]),
                    "avgBotProximity": average_bot_proximity(graph, states),
                },
            }
        )

    raw_summary = result["summary"]
    containment_step = next(
        (step["step"] for step in history if step["metrics"]["compromised"] == 0),
        None,
    )
    return {
        "history": history,
        "summary": {
            "peakBots": raw_summary["Max number of bots achieved"],
            "timeToPeak": raw_summary["How long to achieve max number of bots"],
            # The propagation module reports 0–100; the frontend mock uses 0–1.
            "everCompromisedPct": raw_summary["percentEverCompromised"] / 100,
            "duration": raw_summary["duration"],
            "timeToContainment": containment_step,
            "serviceDowntime": calculate_downtime(
                [item["metrics"]["serviceStatus"] for item in history[1:]]
            ),
            "contained": raw_summary["contained"],
            "stopReason": raw_summary["stopReason"],
        },
    }


@app.get("/api/health")
def health() -> Any:
    return jsonify({"status": "ok"})


@app.post("/api/network")
def create_network() -> Any:
    body = _body()
    missing = [field for field in NETWORK_REQUEST_FIELDS if field not in body]
    if missing:
        raise ValueError(f"Missing required network fields: {', '.join(missing)}")
    return jsonify(build_network(body))


@app.post("/api/simulation")
def run_simulation() -> Any:
    body = _body()
    graph = _graph_from_request(body)
    return jsonify(simulate_graph(graph, body))


@app.post("/api/experiment")
def run_experiment_endpoint() -> Any:
    from .experiments import run_experiment

    body = _body()
    strategies = body.get("defenses")
    if strategies is None:
        strategies = [body.get("defense", "none")]
    if not isinstance(strategies, list) or not strategies:
        raise ValueError("defenses must be a non-empty list")

    settings = {
        "network_type": body.get("networkType", "random"),
        "trials": _integer(body, "trials", 50),
        "node_count": _integer(body, "nodeCount", 50),
        "avg_degree": _number(body, "avgDegree", 4),
        "seed": _integer(body, "seed", 42),
        "infection_prob": _number(body, "infectionProb", 0.25),
        "recovery_prob": _number(body, "recoveryProb", 0.05),
        "defense_budget": _number(body, "defenseBudget", 0.1),
        "max_steps": _integer(body, "maxSteps", DEFAULT_MAX_STEPS),
    }
    results = [run_experiment(defense_strategy=name, **settings) for name in strategies]
    return jsonify({"trials": settings["trials"], "results": results})


def handle_input_error(error: Exception) -> Any:
    return jsonify({"detail": str(error)}), 400


app.register_error_handler(ValueError, handle_input_error)
app.register_error_handler(TypeError, handle_input_error)
app.register_error_handler(KeyError, handle_input_error)


@app.errorhandler(HTTPException)
def handle_http_error(error: HTTPException) -> Any:
    return jsonify({"detail": error.description}), error.code or 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=False)

