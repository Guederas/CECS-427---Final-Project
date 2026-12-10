# Frontend: Botnet Propagation Simulator

The interactive part of the CECS 427 botnet simulator. It draws a computer network, lets you pick the first infected device ("Patient Zero"), and animates malware spreading through the network step by step, with live charts and statistics. It can also run many trials of every defense strategy and compare the results in a bar chart.

It gets its data from the project's Flask backend. A mock mode lets it run without the backend during development.

**Author:** Kevin (Person 6: Frontend, Cytoscape.js & Visualization)

---

## Requirements

- **Node.js 20.19+ or 22.12+** (required by Vite 8). Check with `node -v`.
- **npm** (comes with Node.js)
- **Python 3** for the backend (see the project's `requirements.txt`)
- A modern browser (Chrome, Firefox, Safari, Edge)

## Setup and running

Start the backend first, then the frontend, each in its own terminal.

**1. Backend** (from the project root):

```bash
pip install -r requirements.txt
python -m backend.app
```

This installs Flask and NetworkX and starts the backend on **http://localhost:8000**. To check that it's up, open http://localhost:8000/api/health, which should show `{"status": "ok"}`. On macOS you may need `pip3` and `python3` instead of `pip` and `python`.

**2. Frontend** (from the project root):

```bash
cd frontend
npm install
npm run dev
```

Then open **http://localhost:5173**. A network is drawn as soon as the page loads.

| Command           | What it does                                      |
| ----------------- | ------------------------------------------------- |
| `npm run dev`     | Starts the development server with live reload    |
| `npm run build`   | Builds a production version into `frontend/dist/` |
| `npm run preview` | Serves the production build locally               |

---

## Using the simulator

1. **Set up the network** (left panel): choose the network type, number of devices (5–500), average connections per device, and a random seed. Click **Generate network**.
2. **Pick Patient Zero:** click any node in the graph. It gets a dark border and a "Patient Zero" label. Larger nodes have more connections; picking one usually gives a faster outbreak.
3. **Set the malware and defense:** adjust the spread probability, recovery probability, **max steps** (1–500, default 50), defense strategy and defense budget.
4. **Play it** with the bar above the graph:
   - **Start** plays the simulation automatically.
   - **Pause** stops it on the current step. **Start** again continues from there.
   - **Step** moves forward one step at a time while paused.
   - **Reset** clears the run and keeps the same network and Patient Zero. The next Start uses any settings you changed.
   - **Speed** sets how many steps play per second (1–10).

While a simulation plays, the settings are locked so they can't change mid-run.

### Comparing defenses

The **Compare defenses** panel at the bottom runs every defense strategy many times with the current settings and shows the averages side by side.

1. Set **Trials per defense** (1–200, default 30).
2. Click **Run comparison**. With 20–30 trials this takes a few seconds.
3. Use **Measure** to switch between peak bots, % ever compromised, service downtime, time to peak, and the share of trials in which the defense beat no defense. Switching redraws the chart without running the trials again.

"No defense" is drawn gray as the baseline; the defenses are blue. Hover over a bar to see the median and standard deviation across trials. The comparison needs the backend and doesn't run in mock mode.

### Reading the display

| Color  | Device state                                                                        |
| ------ | ----------------------------------------------------------------------------------- |
| Gray   | Vulnerable: not infected yet                                                        |
| Red    | Compromised: part of the botnet                                                     |
| Green  | Patched: protected or recovered                                                     |
| Purple | Quarantined: isolated from the network (its connections are drawn faded and dashed) |

- **Device states over time:** how many devices are in each state at every step.
- **Service load:** the simulated load on a service as a percentage of capacity. The dashed lines mark where it becomes **degraded** (70%) and goes **down** (100%).
- **Simulation stats:** current step, number of bots, percent compromised, peak bots so far, mean hop distance from each reachable vulnerable device to its nearest bot (a dash when no such distance exists), and service status.
- **Run result:** filled in when playback reaches the last step: how the run ended (contained, hit max steps, or stalled), time to peak, when it was contained, % of devices ever compromised, and service downtime in steps.
- **Generated network stats** describe the topology before playback or quarantine: devices, connections, average degree, density, the most connected device (top hub), number of connected components, and the size of the largest component.

The same seed and settings always produce the same network and the same outbreak, which makes demos repeatable.

---

## How the code is organized

```text
frontend/
├── index.html          Page layout: controls, playback bar, graph, stats, charts, comparison
├── vite.config.js      Dev server settings and the /api proxy to the backend
├── package.json        Dependencies and npm scripts
└── src/
    ├── main.js         Starts the app and connects the modules below
    ├── api.js          The only file that talks to the backend (or returns mock data)
    ├── graph.js        Cytoscape.js network drawing and node colors
    ├── controls.js     Reads the inputs and turns buttons on and off
    ├── simulation.js   Plays back the simulation history
    ├── charts.js       Chart.js charts, the stats panels and the defense comparison
    └── styles.css      Layout and styling
```

### How data flows

1. **Generate network:** `main.js` reads the inputs with `getParams()` (`controls.js`), calls `getNetwork()` (`api.js`), and draws the result with `drawNetwork()` (`graph.js`).
2. **Start:** `main.js` calls `runSimulation()` (`api.js`). The backend runs the **whole** simulation and returns every step at once as a `history` array, plus a `summary`.
3. **Playback:** the player in `simulation.js` steps through `history` on a timer. For each step it calls `updateStates()` (`graph.js`) to recolor the nodes and `showHistoryUpTo()` (`charts.js`) to update the charts and stats. At the last step, `showRunSummary()` fills in the Run result panel.
4. **Compare defenses:** `main.js` calls `runExperiment()` (`api.js`) with all five defenses and draws the result with `showComparison()` (`charts.js`).

Pause, Step and Speed only change the playback. They never call the backend again.

### Module reference

**`api.js`**

- `getNetwork(params)` returns `{ nodes, edges, stats }`.
- `runSimulation(network, params)` returns `{ history, summary }`.
- `runExperiment(params, defenses, trials)` returns `{ trials, results }`, one result per defense. Backend only.
- `USE_MOCK` (top of the file): `false` (default) calls the backend, `true` uses the built-in mock.

**`graph.js`**

- `initGraph(container, { onSelect })` creates the graph once; `onSelect(id)` runs when a node is clicked.
- `drawNetwork(network)` draws a network and runs the layout. This is the only place the layout runs, so node positions stay fixed during a simulation.
- `updateStates(snapshot)` recolors nodes from one history step.
- `resetStates()` sets every node back to vulnerable.
- `getPatientZero()` returns the selected node's id, or `null`.
- `STATE_COLORS` holds the four state colors.

**`controls.js`**

- `getParams()` returns all inputs as one object, with values kept in valid ranges.
- `getComparisonSettings()` returns `{ trials, metric }` from the comparison panel.
- `bindControls(handlers)` connects the buttons to functions in `main.js`.
- `setButtonStates({ hasNetwork, hasPatientZero, running, finished })` enables or disables buttons.
- `showPatientZero(id)` and `getStepDelay()`.

**`simulation.js`**

- `createPlayer({ onStep, onChange })` returns a player with `load`, `play`, `pause`, `step`, `rewind`, `clear`, `setDelay`, `isRunning`, `isFinished`, `hasHistory`, `currentIndex` and `getHistory`.

**`charts.js`**

- `initCharts()`, `showHistoryUpTo(history, index)`, `clearCharts()` and `showNetworkStats(network)`.
- `showRunSummary(summary)` and `clearRunSummary()` for the Run result panel.
- `showComparison(experiment, metric)` and `changeComparisonMetric(metric)` for the comparison chart.
- `SERVICE_THRESHOLDS` holds the degraded and down levels drawn on the service-load chart.

---

## Connecting to the backend

The frontend calls `/api/...`, and Vite forwards those requests to port 8000 (see `vite.config.js`). The browser never makes a cross-origin request, so no CORS setup is needed. If the backend moves to a different port, change it in `vite.config.js`:

```js
proxy: { '/api': 'http://localhost:8000' }
```

### Endpoints the frontend uses

| Endpoint               | Request body                                                                                                                                       | Response                                                                                               |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| `POST /api/network`    | The `getParams()` object: `networkType`, `nodeCount`, `avgDegree`, `seed`, `infectionProb`, `recoveryProb`, `defense`, `defenseBudget`, `detectionProb`, `maxSteps` | `{ nodes: [{id, degree}], edges: [{source, target}], stats: {nodes, edges, avgDegree, density, ...} }` |
| `POST /api/simulation` | The same object, plus `patientZero`, `nodes` and `edges`                                                                                           | `{ history: [{ step, nodes: [{id, state}], metrics }], summary }`                                      |
| `POST /api/experiment` | The same object, plus `defenses` (a list of defense names) and `trials`                                                                            | `{ trials, results: [{ defense, peakBots: {mean, median, std}, ... }] }`                               |

Each step's `metrics` holds `vulnerable`, `compromised`, `patched`, `quarantined` (counts), `serviceLoad` (% of capacity), `serviceStatus` (`healthy`, `degraded` or `down`) and `avgBotProximity` (number or `null`).

These names must match the backend exactly:

| Field           | Values                                                                           |
| --------------- | -------------------------------------------------------------------------------- |
| `networkType`   | `random`, `small_world`, `scale_free`                                            |
| `defense`       | `none`, `random_patching`, `targeted_patching`, `quarantine`, `targeted_cleanup` |
| `state`         | `vulnerable`, `compromised`, `patched`, `quarantined`                            |
| `detectionProb` | Fraction from 0 to 1, default 1. Applies to each compromised device per eligible step in live quarantine and targeted cleanup, including comparisons. Mock mode skips defenses and detection. |
| `defenseBudget` | a fraction: 10% is sent as `0.1`                                                 |
| `maxSteps`      | an integer from 1 to 500                                                         |

If a request fails, the frontend shows an error popup with the backend's message and logs the details in the browser console.

### Running without the backend (mock mode)

To work on the frontend without Python, set `USE_MOCK = true` at the top of `src/api.js`. The frontend then generates everything in the browser:

- **Network:** always a random (Erdős–Rényi) graph, whichever network type is selected.
- **Simulation:** each step, every compromised device infects each vulnerable neighbor with the spread probability, then recovers with the recovery probability. All changes in a step are applied together. Max steps is respected.
- **Defenses** are ignored, and the defense comparison is unavailable.
- **Components, largest component** and some Run result fields show "–", because the mock doesn't calculate them.
- **Randomness** uses a seeded generator (mulberry32), so results are repeatable.

Set it back to `USE_MOCK = false` before committing.

---

## Testing

The frontend has no automated test suite. These are the manual checks used during development, with the backend and dev server running:

| Scenario                              | Expected result                                                            |
| ------------------------------------- | -------------------------------------------------------------------------- |
| Page loads                            | A gray network appears; only Generate and Run comparison are enabled       |
| Generate with 10, 100 and 500 devices | A new network of that size; 500 nodes take about 2 seconds to lay out      |
| Each network type                     | Visibly different structure; scale-free shows a few large hubs             |
| Click a node                          | "Patient Zero" label appears; Start, Step and Reset turn on                |
| Start, then Pause, then Start         | Playback stops and continues from the same step                            |
| Step                                  | Advances exactly one step; the step counter goes 0, 1, 2…                  |
| Fast double-click on Start            | Each step still plays once, in order                                       |
| Max steps 20                          | The run ends at step 20 or earlier                                         |
| Last step reached                     | The Run result panel fills in                                              |
| Reset                                 | Graph turns gray, charts and Run result clear, Patient Zero stays selected |
| Spread probability 0                  | Never more than 1 bot                                                      |
| Spread probability 1, recovery 0      | Every device reachable from Patient Zero is compromised                    |
| Patient Zero with no connections      | Nothing spreads (correct behavior)                                         |
| Same seed twice                       | Identical network and outbreak                                             |
| Run comparison with 20 trials         | "Running…" message, then five bars; changing Measure redraws them          |
| Run comparison in mock mode           | A popup explaining that the comparison needs the backend                   |
| Browser window at 1024×768            | Playback buttons stay visible; stats move under the graph                  |

## Troubleshooting

| Problem                                                                       | Likely cause and fix                                                                                                                                                |
| ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Blank page                                                                    | Check the browser console for errors. Make sure `npm install` ran in `frontend/`.                                                                                   |
| Graph area is empty                                                           | The `#cy` container has no height, or `styles.css` isn't imported at the top of `main.js`                                                                           |
| `npm run dev` fails                                                           | Check `node -v` (20.19+ or 22.12+ needed) and that `package.json` has `"type": "module"`                                                                            |
| "Simulation failed", "Network generation failed" or "Comparison failed" popup | The backend isn't running (start it with `python -m backend.app`), is on a different port than `vite.config.js`, or rejected an input (the popup shows its message) |
| Clicking a node does nothing                                                  | A simulation is playing; pause or reset first                                                                                                                       |
| Nothing spreads                                                               | Patient Zero has no connections; pick a bigger node                                                                                                                 |
| Nodes stay gray during a real run                                             | The backend is using a state name the frontend doesn't know                                                                                                         |

---

## Credits

| Resource                                       | Used for                                    | License       |
| ---------------------------------------------- | ------------------------------------------- | ------------- |
| [Cytoscape.js](https://js.cytoscape.org/) 3.35 | Network visualization and the "cose" layout | MIT           |
| [Chart.js](https://www.chartjs.org/) 4.6       | Line and bar charts                         | MIT           |
| [Vite](https://vite.dev/) 8                    | Development server and build tool           | MIT           |
| mulberry32, by Tommy Ettinger                  | Seeded random number generator in `api.js`  | Public domain |

The Erdős–Rényi, Watts–Strogatz and Barabási–Albert models are standard network models.
