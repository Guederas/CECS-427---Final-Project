# Backed API entry point connecting the frontend to the network simulation modules
# Person 5 (delete this line later).

from backend.defenses import apply_defense
from backend.propagation import run_simulation

def simulate_request(graph, body):
    """Run the selected defense and simulation on the graph shown in the browser."""
    patient_zero = int(body["patientZero"])

    defense_args = apply_defense(
        graph,
        patient_zero=patient_zero,
        defense=body["defense"],
        defense_budget=body["defenseBudget"],
        seed=body["seed"],
    )

    result = run_simulation(
        graph,
        patient_zero=patient_zero,
        infection_prob=body["infectionProb"],
        recovery_prob=body["recoveryProb"],
        seed=body["seed"],
        **defense_args,
    )
    
    return result