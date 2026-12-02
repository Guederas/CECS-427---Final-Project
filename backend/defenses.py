import random

from backend.propagation import COMPROMISED, PATCHED, QUARANTINED

def random_prepatch(graph, patient_zero, defense_budget, seed=None):
    """Return initial states from randomly patched devices, reserving Patient Zero."""
    rng = random.Random(seed)
    patch_count = int(graph.number_of_nodes() * defense_budget)

    eligible_devices = [device_id for device_id in graph.nodes() if device_id != patient_zero]
    selected_devices = rng.sample(eligible_devices, patch_count)

    return {device_id: PATCHED for device_id in selected_devices}

def targeted_prepatch(graph, patient_zero, defense_budget):
    """Return initial states for the highest-degree devices, reserving Patient Zero."""
    patch_count = int(graph.number_of_nodes() * defense_budget)
    eligible_devices = [device for device in graph if device != patient_zero]

    ranked_devices = sorted(eligible_devices, key=lambda device: graph.degree[device], reverse=True)

    selected_devices = ranked_devices[:patch_count]
    return {device: PATCHED for device in selected_devices}

def make_quarantine_hook(defense_budget):
    """Create a step hook that isolates compromised devices within one run's budget."""
    used = 0

    def quarantine_step(step, graph, states, rng):
        nonlocal used
        remaining = int(graph.number_of_nodes() * defense_budget) - used
        if remaining <= 0:
            return

        candidates = [device_id for device_id in graph if states[device_id] == COMPROMISED]
        selected = rng.sample(candidates, min(remaining, len(candidates)))

        for device in selected:
            states[device] = QUARANTINED
            graph.remove_edges_from(list(graph.edges(device)))
            used += 1

    return quarantine_step