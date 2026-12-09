import random

from backend.propagation import COMPROMISED, HOOK_FINISHED, PATCHED, QUARANTINED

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

def _detected_devices(graph, states, detection_prob, rng):
    candidates = [device for device in graph if states[device] == COMPROMISED]
    if detection_prob == 1:
        return candidates  # Preserve the original strategy's random sequence.
    return [device for device in candidates if rng.random() < detection_prob]


def make_quarantine_hook(defense_budget, detection_prob=1.0):
    """Create a step hook that isolates compromised devices within one run's budget."""
    used = 0

    def quarantine_step(step, graph, states, rng):
        nonlocal used
        remaining = int(graph.number_of_nodes() * defense_budget) - used
        if remaining <= 0:
            return HOOK_FINISHED

        candidates = _detected_devices(graph, states, detection_prob, rng)
        selected = rng.sample(candidates, min(remaining, len(candidates)))

        for device in selected:
            states[device] = QUARANTINED
            graph.remove_edges_from(list(graph.edges(device)))
            used += 1

        if len(candidates) >= remaining:
            return HOOK_FINISHED

    return quarantine_step

def make_targeted_cleanup_hook(defense_budget, detection_prob=1.0):
    """Create a step hook that patches the highest-degree compromised devices."""
    used = 0

    def cleanup_step(step, graph, states, rng):
        nonlocal used
        remaining = int(graph.number_of_nodes() * defense_budget) - used
        if remaining <= 0:
            return HOOK_FINISHED

        candidates = _detected_devices(graph, states, detection_prob, rng)

        ranked_devices = sorted(candidates, key=lambda device: graph.degree[device], reverse=True)

        for device_id in ranked_devices[:remaining]:
            states[device_id] = PATCHED
            used += 1

        if len(candidates) >= remaining:
            return HOOK_FINISHED

    return cleanup_step

def apply_defense(graph, patient_zero, defense, defense_budget, seed=None, detection_prob=1.0):
    """Return the simulation arguments for one run of the selected defense."""
    if defense == "none":
        return {}

    if defense == "random_patching":
        states = random_prepatch(graph, patient_zero, defense_budget, seed=seed)
        return {"initial_states": states}

    if defense == "targeted_patching":
        states = targeted_prepatch(graph, patient_zero, defense_budget)
        return {"initial_states": states}
    
    if defense in ("quarantine", "targeted_cleanup"):
        if detection_prob == 0 or int(len(graph) * defense_budget) == 0:
            return {}

    if defense == "quarantine":
        return {"step_hook": make_quarantine_hook(defense_budget, detection_prob)}

    if defense == "targeted_cleanup":
        return {"step_hook": make_targeted_cleanup_hook(defense_budget, detection_prob)}

    raise ValueError(f"Unknown defense strategy: {defense}")