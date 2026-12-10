# Person 4 — Defense, quarantine, and recovery

Person 4 implements how devices are chosen for protection or isolation in the CECS 427 simulator. The user selects one Patient Zero, one defense, and a budget. The same functions work on all three generated network types because they use the supplied NetworkX graph's actual nodes and degrees.

## Strategies

| Frontend value | When it acts | Selection and effect |
|---|---|---|
| `none` | Throughout the run | Use the propagation engine's ordinary spread and recovery rules. |
| `random_patching` | Before step 0 | Sample eligible devices without replacement using the seed. Mark them `patched` and reserve Patient Zero. |
| `targeted_patching` | Before step 0 | Reserve Patient Zero and patch eligible devices in descending order of degree (number of neighbors). |
| `quarantine` | At the start of each simulation step | Sample currently compromised devices with the engine's seeded random generator. Mark them `quarantined` and remove their incident edges from the working graph. The devices remain in the graph and the history. |
| `targeted_cleanup` | At the start of each simulation step | Rank currently compromised devices by degree and change the selected devices to `patched`. Their edges remain available. |

## Budget and timing

The UI sends a fraction from 0 to 0.5. A displayed budget of 20% arrives as `0.20`. Each run allows `int(graph.number_of_nodes() * defense_budget)` interventions. For supported nonnegative inputs this truncates the product toward zero. The count uses the entire graph, including Patient Zero. Only pre-patching reserves Patient Zero. Equal-degree candidates retain the graph's iteration order.

Reactive defenses spend at most their remaining budget or the number of eligible devices, whichever is smaller. Each hook remembers its spending between steps. Construct a fresh hook for each run. The simulation calls it before calculating spread and ordinary recovery. Quarantine changes only the simulation's working copy of the graph.

**Implication for experiments.** At the default detection probability of 1, every compromised device is immediately eligible. A lower probability gives each compromised device a fresh independent chance of detection at the start of each step while budget remains. Misses consume no budget. At zero detection the reactive strategies use the baseline stopping rules. With default detection, one Patient Zero, and a budget of at least one device, quarantine and targeted cleanup can both contain the initial compromise at step 1, before it spreads. Their structural outcomes differ. Quarantine cuts the initial device's links, while cleanup preserves them. This timing assumption matters when interpreting an apparent tie in peak bots or service load.

## Python and API handoff

The entry point is `apply_defense(graph, patient_zero, defense, defense_budget, seed=None, detection_prob=1.0)`. Use an integer Patient Zero ID matching the graph. It returns one of three dictionaries that can be unpacked into `run_simulation()`:

- `{}` for the baseline.
- `{"initial_states": {device_id: PATCHED, ...}}` for pre-patching. The engine records these states in its first snapshot.
- `{"step_hook": callback}` for a reactive strategy. The callback receives `(step, graph, states, rng)` and updates the live state dictionary.

An unknown strategy raises `ValueError`. The API caller is responsible for validating request fields and their UI ranges. Use the exact string values in the table above.

The Flask route reconstructs the displayed graph from both node and edge lists, preserving isolated nodes. It normalizes numeric string IDs and calls `backend.app.simulate_graph(graph, body)`. This helper passes the seed to the defense and propagation engine and returns frontend-ready history and summary, including service metrics, proximity, and final largest-component size.

For frontend integration, snapshot IDs are strings and the raw compromised count is `metrics["bots"]`. The chart reads `metrics["compromised"]`. For analysis of quarantine, use the effective topology at each step. The original graph and its creation-time statistics still describe the initial network. A cleanup patch contributes to the patched state count; the engine's `newRecoveries` field counts ordinary probabilistic recoveries.

## Verification

From the repository root, run:

```sh
python3 -m pytest tests/test_defenses.py
```

The 18 passing defense cases reported during development cover eligibility, step-0 pre-patching, degree-based selection, repeatability, quarantine timing and edge removal, reactive budgets across steps, all five strategy names, and zero-budget behavior. Run `python3 -m pytest` for the complete backend suite.

A manual integration check used a 50-device scale-free graph, average-degree setting 4, seed 42, Patient Zero 0, targeted patching at 20%, infection probability 0.25, and recovery probability 0.05. The observed step-0 snapshot contained **1 compromised, 39 vulnerable, 10 patched, and 0 quarantined**. This checks initialization through the Python handoff. Comparing effectiveness requires full runs on matched graphs and seeds.

## Code and references

- [Strategy implementations](../backend/defenses.py), [simulation handoff](../backend/app.py), [propagation engine](../backend/propagation.py), and [defense tests](../tests/test_defenses.py).
- [Person 4 responsibilities and experiment design](Team_Workflow.md) and [frontend integration guide](Frontend%20Integration%20Guide%20%E2%80%94%20Botnet%20Simulator.pdf).
- [NetworkX Graph API](https://networkx.org/documentation/stable/reference/classes/graph.html), [Python random sampling](https://docs.python.org/3/library/random.html#random.sample), and [pytest parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html).
- The Person 4 contributor wrote and tested the implementation with guided scaffolds and code review from OpenAI Codex.
