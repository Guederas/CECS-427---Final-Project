# Simulator technical reference

For installation, the presentation demo, and the full test command, start with the [project README](../README.md). The [frontend guide](../frontend/README.md) covers playback, chart controls, and mock mode.

## Flask API

The live API accepts JSON objects with camelCase keys. Validation errors return HTTP 400 with a `detail` message. Vite forwards browser requests under `/api` to Flask. [Route handlers](../backend/app.py)

| Route | Request | Response |
| --- | --- | --- |
| `GET /api/health` | No body | `{"status":"ok"}` |
| `POST /api/network` | Requires `networkType`, `nodeCount`, `avgDegree`, and `seed`. | `nodes` with string IDs and degrees, `edges` with source and target IDs, generation-time `stats`, `networkType`, effective model `params`, and `seed`. |
| `POST /api/simulation` | Requires the displayed `nodes`, `edges`, and one `patientZero` ID. Optional run settings are listed below. | `history` with one entry per step, starting at 0, plus a `summary`. Each entry contains `step`, all node IDs and states, and `metrics`. |
| `POST /api/experiment` | Uses graph and run settings. Optional `defenses` is a nonempty list. Omitting it runs the single `defense`, which defaults to `none`. | `trials` per strategy and a `results` row for each strategy, with aggregates and individual `trialResults`. |

| Run field | API default | Meaning |
| --- | ---: | --- |
| `infectionProb` | 0.25 | Chance of spread from one compromised neighbor to a vulnerable device per step. |
| `recoveryProb` | 0.05 | Chance an active bot becomes patched through ordinary recovery per step. |
| `defense` | `none` | One of the five strategy names below. |
| `defenseBudget` | 0.1 | Fraction of all devices the strategy may treat across the run, from 0 to 0.5. |
| `detectionProb` | 1.0 | Per-bot, per-step detection chance for reactive defenses. All three probability fields range from 0 to 1. |
| `maxSteps` | 50 | Maximum transitions after step 0. The API accepts integers 0–500. Zero returns the initial snapshot. The UI accepts 1–500. |
| `seed` | 42 | Seed for simulation or experiment. A single simulation also accepts `null` for an unseeded run. Experiments require a nonnegative integer. |

The graph endpoint requires an explicit seed field and accepts a nonnegative integer or `null`. Experiment generation defaults to `random`, 50 nodes, target degree 4, and 50 trials (API range 1–500). The comparison panel starts at 30 trials and offers 1–200. A single simulation rebuilds the displayed graph from both arrays so a device with zero edges survives the round trip. IDs must be unique, edge endpoints must exist, and Patient Zero must belong to the graph.

## From target degree to topology

Let `n` be device count and `d` the requested average degree, with `0 < d ≤ n − 1`. The browser accepts 5–500 devices and integer degrees 1 through the smaller of 20 and `n − 1`. The generator supports 2–5,000 devices with at least 3 for small-world. Sharing one target degree makes densities broadly comparable. The returned `stats.avgDegree` gives the realized value. [Generator](../backend/network_generator.py) · [Model tests](../tests/test_network_generator.py)

| Model | Parameter mapping and consequence |
| --- | --- |
| Erdős–Rényi (`random`) | Each unordered pair connects independently with `p = d / (n − 1)`. Expected degree is `d`. Sparse samples can include isolates and disconnected components. |
| Watts–Strogatz (`small_world`) | Set `k = 2 × round_half_up(d / 2)`, bounded between 2 and the largest even integer below `n`. Each node has `k/2` neighbors on either side of a ring. Rewiring with probability 0.1 preserves edge count, so mean degree is exactly `k`. |
| Barabási–Albert (`scale_free`) | Set `m = round_half_up(d / 2)`, bounded to 1 through `n − 1`. Starting from a star, each new node attaches to `m` distinct existing nodes with probability weighted by degree. The graph is connected, with `m(n − m)` edges and mean degree `2m(n − m)/n`. |

For example, `n = 100` and `d = 3` give expected degree 3 in the random model, exactly 4 in the small-world model, and 3.92 in the scale-free model. The Python generator also accepts model-specific overrides (`p`, `k` and `rewire_prob`, or `m`). Generated nodes use integer IDs, start vulnerable, and carry no real device data. Passing the seed to NetworkX and sorting nodes and edge pairs during JSON export makes repeated requests reproducible. The [sample requests](../backend/network_templates.py) exercise all three models. For visual inspection, `python -m pytest --draw-graphs` from the repository root opens an HTML report of graphs captured during testing.

## Step order and defenses

1. Record **step 0** after pre-patching and assigning Patient Zero. Pre-patching at 20% on 50 devices protects ten devices, leaving one bot and 39 vulnerable devices.
2. At each subsequent step, apply any reactive defense to the simulation’s working copy. Select from devices already compromised at the start of the step.
3. Read the resulting states. A vulnerable device gets one spread chance per compromised neighbor until a trial succeeds. Each remaining bot gets one ordinary recovery chance. Apply infections and recoveries together, then record the snapshot. An existing bot can spread and recover in the same step. Newly infected devices first act on the next step.

| Strategy | How devices are selected and treated |
| --- | --- |
| `none` | Ordinary spread and recovery only. |
| `random_patching` | Before step 0, sample without replacement and patch, reserving Patient Zero. |
| `targeted_patching` | Before step 0, patch eligible devices in descending order of degree, reserving Patient Zero. |
| `quarantine` | Sample detected bots up to remaining capacity, mark them quarantined, and cut all their incident links. Keep the nodes. |
| `targeted_cleanup` | Patch detected bots up to remaining capacity, highest degree first. Keep their links. |

Each run gets `int(n × defenseBudget)` interventions, including Patient Zero in the denominator. Equal degrees retain graph iteration order. Only a successful intervention spends budget. With capacity remaining, a bot missed by detection gets another independent chance next step. At detection 1, all bots qualify without consuming detection draws. At detection 0 or zero effective budget, reactive runs follow the seeded baseline. Ordinary recovery uses no defense budget. With one Patient Zero, perfect detection and at least one intervention, both reactive strategies contain the outbreak at step 1, but quarantine also changes connectivity.

The engine records `contained` when zero bots remain. Before another step, it records `stalled` if bots remain but no intervention, spread, or recovery can still change a state. Exhausting a built-in defense retires its hook and restores this check. Otherwise reaching the limit yields `max_steps`. Duration is the last recorded step. The Python handoff uses `apply_defense` to supply initial states or a fresh per-run hook. The engine’s `newRecoveries` counts ordinary recoveries only. [Defense strategies](../backend/defenses.py) · [Propagation](../backend/propagation.py) · [Defense tests](../tests/test_defenses.py)

## Reading simulation and experiment results

**Generated versus final connectivity.** The UI’s generated-network statistics describe the original edges throughout playback. Quarantine fades and dashes incident links in that drawing. For calculations, the backend removes those links from the effective graph but retains quarantined nodes as isolates. A five-node path quarantined at its center still shows a generated largest component of five, while the final components have sizes two, one, and two. The trial reports `largestConnectedComponent = 2`. Patching alone preserves the edges. [API and connectivity tests](../tests/test_simulation_api.py)

| Field | Interpretation |
| --- | --- |
| `peakBots`, `timeToPeak` | Highest simultaneous compromised count and the **first** step reaching it, including step 0. |
| `everCompromisedPct` | Fraction of all devices ever compromised, including Patient Zero. JSON uses 0–1 and the frontend displays a percentage. |
| `duration`, `timeToContainment` | Last step recorded and first step with zero bots, respectively. Containment time is `null` if bots remain at the end. |
| `serviceLoad`, `serviceStatus`, `serviceDowntime` | Load is 20% of capacity plus two percentage points per active bot. Status is healthy below 70%, degraded from 70% to below 100%, and down from 100%. Downtime counts down steps after step 0. |
| `avgBotProximity` | At one step, mean shortest-path distance in hops from each **reachable vulnerable device** to its nearest bot on the effective graph. No eligible distance gives `null`. A trial averages its defined step values. |
| `largestConnectedComponent` | Number of devices in the largest connected component of the **final** effective graph. |
| `containmentRate`, `defenseSuccessRate` | Percentages of trials (0–100). Containment means zero bots remain. Success means a defense achieves strictly fewer peak bots **or** fewer down steps than its paired baseline. Ties score no success. The baseline has success rate 0. |

Trial index `i` starts at zero. Each strategy uses graph and propagation seed `seed + i`, and chooses Patient Zero with seed `seed + i + 1`. A paired no-defense run uses that trial’s same graph, initial device, seed, and probabilities. Comparisons generate their own graphs independently of the clicked device. Each metric aggregate reports mean, median, and sample standard deviation across observed trials. One observation gives standard deviation 0. No observations give `null`. [Experiment runner](../backend/experiments.py) · [Graph analysis](../backend/analysis.py) · [Service model](../backend/resilience.py)

## Sources and attribution

- David Easley and Jon Kleinberg, *Networks, Crowds, and Markets*. Section 20.2, “Structure and Randomness” (pp. 613–616), explains how shortcuts shorten paths in clustered networks. The simulator uses the NetworkX ring-rewiring construction. Section 18.3, “Rich-Get-Richer Models” (pp. 547–548), discusses preferential attachment in a directed web model. The simulator uses undirected Barabási–Albert attachment weighted by degree. [Book and chapters](https://www.cs.cornell.edu/home/kleinber/networks-book/) · [NetworkX graph generators](https://networkx.org/documentation/stable/reference/generators.html)
- Flask serves the API. NetworkX supplies the graph representation and algorithms. Python’s seeded random sampling selects devices. pytest parametrization exercises settings and strategies, and Matplotlib renders the optional test graphs. [Flask](https://flask.palletsprojects.com/) · [NetworkX Graph API](https://networkx.org/documentation/stable/reference/classes/graph.html) · [Python random sampling](https://docs.python.org/3/library/random.html#random.sample) · [pytest parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html) · [Matplotlib](https://matplotlib.org/)
- Justin Dela Cruz documented the topology mappings. Jean Harden-Guedes wrote and tested the defenses with guided scaffolds and code review from OpenAI Codex. Codex also assisted with documentation. [All six contributors](../README.md#team-contributions) · [Frontend libraries, licenses, and mock generator credit](../frontend/README.md#credits)
