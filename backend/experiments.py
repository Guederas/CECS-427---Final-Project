# Runs repeated simulation experiments and compares network types, defenses, and outcome metrics.
from __future__ import annotations

import random
import statistics
from typing import Any

from .network_generator import generate_network

MAX_TRIALS = 500


def _aggregate(values: list[float | int | None]) -> dict[str, float] | None:
    """Summarize observed values; return None when no trial produced a value."""
    observed = [value for value in values if value is not None]
    if not observed:
        return None
    return {
        "mean": statistics.mean(observed),
        "median": statistics.median(observed),
        "std": statistics.stdev(observed) if len(observed) > 1 else 0.0,
    }


def _simulate_trial(
    graph: Any,
    *,
    defense: str,
    patient_zero: Any,
    infection_prob: float,
    recovery_prob: float,
    defense_budget: float,
    detection_prob: float,
    max_steps: int,
    seed: int,
) -> dict[str, Any]:
    # Local import prevents a module-level cycle: app imports this module only
    # when /api/experiment is requested.
    from .app import simulate_graph

    return simulate_graph(
        graph,
        {
            "patientZero": str(patient_zero),
            "infectionProb": infection_prob,
            "recoveryProb": recovery_prob,
            "defense": defense,
            "defenseBudget": defense_budget,
            "detectionProb": detection_prob,
            "maxSteps": max_steps,
            "seed": seed,
        },
    )


def run_experiment(
    network_type: str,
    defense_strategy: str,
    trials: int = 50,
    *,
    node_count: int = 50,
    avg_degree: float = 4,
    seed: int = 42,
    infection_prob: float = 0.25,
    recovery_prob: float = 0.05,
    defense_budget: float = 0.1,
    detection_prob: float = 1.0,
    max_steps: int = 50,
) -> dict[str, Any]:
    """Run one strategy across paired seeded trials and return aggregate metrics.

    Each defense trial is compared with a no-defense simulation using the same
    generated graph, Patient Zero, propagation seed, and probabilities. A trial
    is counted as a defense success if it lowers peak bots or service downtime.
    """
    if isinstance(trials, bool) or not isinstance(trials, int) or not 1 <= trials <= MAX_TRIALS:
        raise ValueError(f"trials must be an integer between 1 and {MAX_TRIALS}")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a non-negative integer")

    metric_values: dict[str, list[float | int | None]] = {
        "peakBots": [],
        "everCompromisedPct": [],
        "timeToPeak": [],
        "timeToContainment": [],
        "duration": [],
        "serviceDowntime": [],
        "avgBotProximity": [],
        "largestConnectedComponent": [],
    }
    successful_trials = 0
    contained_trials = 0
    trial_results = []

    for index in range(trials):
        trial_seed = seed + index
        graph = generate_network(network_type, node_count, avg_degree, trial_seed)
        patient_zero = random.Random(trial_seed + 1).choice(list(graph.nodes))
        settings = {
            "patient_zero": patient_zero,
            "infection_prob": infection_prob,
            "recovery_prob": recovery_prob,
            "defense_budget": defense_budget,
            "detection_prob": detection_prob,
            "max_steps": max_steps,
            "seed": trial_seed,
        }

        treated = _simulate_trial(graph, defense=defense_strategy, **settings)
        baseline = _simulate_trial(graph, defense="none", **settings)
        treated_summary = treated["summary"]
        baseline_summary = baseline["summary"]

        proximity_values = [
            step["metrics"]["avgBotProximity"]
            for step in treated["history"]
            if step["metrics"]["avgBotProximity"] is not None
        ]
        containment_step = treated_summary["timeToContainment"]
        if containment_step is not None:
            contained_trials += 1
        if defense_strategy != "none" and (
            treated_summary["peakBots"] < baseline_summary["peakBots"]
            or treated_summary["serviceDowntime"] < baseline_summary["serviceDowntime"]
        ):
            successful_trials += 1

        row = {
            "peakBots": treated_summary["peakBots"],
            "everCompromisedPct": treated_summary["everCompromisedPct"],
            "timeToPeak": treated_summary["timeToPeak"],
            "timeToContainment": containment_step,
            "duration": treated_summary["duration"],
            "serviceDowntime": treated_summary["serviceDowntime"],
            "avgBotProximity": statistics.mean(proximity_values) if proximity_values else None,
            "largestConnectedComponent": treated_summary["largestConnectedComponent"],
        }
        trial_results.append({"trial": index + 1, "seed": trial_seed, **row})
        for name, value in row.items():
            metric_values[name].append(value)

    aggregate = {name: _aggregate(values) for name, values in metric_values.items()}
    return {
        "defense": defense_strategy,
        **aggregate,
        "containmentRate": 100 * contained_trials / trials,
        "defenseSuccessRate": 100 * successful_trials / trials,
        "trialResults": trial_results,
    }

