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

def make_targeted_cleanup_hook(defense_budget):
    """Create a step hook that patches the highest-degree compromised devices."""
    used = 0

    def cleanup_step(step, graph, states, rng):
        nonlocal used
        remaining = int(graph.number_of_nodes() * defense_budget) - used
        if remaining <= 0:
            return

        candidates = [
            device_id for device_id in graph if states[device_id] == COMPROMISED
        ]

        ranked_devices = sorted(candidates, key=lambda device: graph.degree[device], reverse=True)

        for device_id in ranked_devices[:remaining]:
            states[device_id] = PATCHED
            used += 1

    return cleanup_step

def apply_defense(graph, patient_zero, defense, defense_budget, seed=None):
    """Return the simulation arguments for one run of the selected defense."""
    if defense == "none":
        return {}

    if defense == "random_patching":
        states = random_prepatch(graph, patient_zero, defense_budget, seed=seed)
        return {"initial_states": states}

    if defense == "targeted_patching":
        states = targeted_prepatch(graph, patient_zero, defense_budget)
        return {"initial_states": states}
    
    if defense in ("quarantine", "targeted_cleanup") and int(len(graph) * defense_budget) == 0:
        return {}

    if defense == "quarantine":
        return {"step_hook": make_quarantine_hook(defense_budget)}

    if defense == "targeted_cleanup":
        return {"step_hook": make_targeted_cleanup_hook(defense_budget)}

    raise ValueError(f"Unknown defense strategy: {defense}")