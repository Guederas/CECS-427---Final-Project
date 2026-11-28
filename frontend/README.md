# Frontend: Botnet Propagation Simulator

The interactive part of the CECS 427 botnet simulator. It draws a computer network, lets you pick the first infected device ("Patient Zero"), and animates malware spreading through the network step by step, with live charts and statistics.

It runs on its own with generated mock data, so it can be developed and demoed without the Python backend. One setting switches it to the real backend API.

**Author:** Kevin (Person 6: Frontend, Cytoscape.js & Visualization)

---

## Requirements

- **Node.js 20.19+ or 22.12+** (required by Vite 8). Check with `node -v`.
- **npm** (comes with Node.js)
- A modern browser (Chrome, Firefox, Safari, Edge)

## Setup and running

From the project root:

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
3. **Set the malware and defense:** adjust the spread probability, recovery probability, defense strategy and defense budget.
4. **Play it** with the bar above the graph:
   - **Start** plays the simulation automatically.
   - **Pause** stops it on the current step. **Start** again continues from there.
   - **Step** moves forward one step at a time while paused.
   - **Reset** clears the run and keeps the same network and Patient Zero. The next Start uses any settings you changed.
   - **Speed** sets how many steps play per second (1–10).

While a simulation plays, the settings are locked so they can't change mid-run.

### Reading the display

| Color  | Device state                                                                        |
| ------ | ----------------------------------------------------------------------------------- |
| Gray   | Vulnerable: not infected yet                                                        |
| Red    | Compromised: part of the botnet                                                     |
| Green  | Patched: protected or recovered                                                     |
| Purple | Quarantined: isolated from the network (its connections are drawn faded and dashed) |

- **Device states over time:** how many devices are in each state at every step.
- **Service load:** the simulated load on a service as a percentage of capacity. The dashed lines mark where it becomes **degraded** (70%) and goes **down** (100%).
- **Simulation stats:** current step, number of bots, percent compromised, peak bots so far, average distance from a clean device to the nearest bot, and service status.
- **Network stats:** devices, connections, average degree, density and the most connected device (top hub).

The same seed and settings always produce the same network and the same outbreak, which makes demos repeatable.

---

## How the code is organized

```text
frontend/
├── index.html          Page layout: controls, playback bar, graph, stats, charts
├── vite.config.js      Dev server settings and the /api proxy to the backend
├── package.json        Dependencies and npm scripts
└── src/
    ├── main.js         Starts the app and connects the modules below
    ├── api.js          The only file that talks to the backend (or returns mock data)
    ├── graph.js        Cytoscape.js network drawing and node colors
    ├── controls.js     Reads the inputs and turns buttons on and off
    ├── simulation.js   Plays back the simulation history
    ├── charts.js       Chart.js charts and the stats panel
    └── styles.css      Layout and styling
```

### How data flows

1. **Generate network:** `main.js` reads the inputs with `getParams()` (`controls.js`), calls `getNetwork()` (`api.js`), and draws the result with `drawNetwork()` (`graph.js`).
2. **Start:** `main.js` calls `runSimulation()` (`api.js`). The backend runs the **whole** simulation and returns every step at once as a `history` array.
3. **Playback:** the player in `simulation.js` steps through `history` on a timer. For each step it calls `updateStates()` (`graph.js`) to recolor the nodes and `showHistoryUpTo()` (`charts.js`) to update the charts and stats.

Pause, Step and Speed only change the playback. They never call the backend again.

### Module reference

**`api.js`**

- `getNetwork(params)` returns `{ nodes, edges, stats }`.
- `runSimulation(network, params)` returns `{ history, summary }`.
- `USE_MOCK` (top of the file): `true` uses the built-in mock, `false` calls the real API.

**`graph.js`**

- `initGraph(container, { onSelect })` creates the graph once; `onSelect(id)` runs when a node is clicked.
- `drawNetwork(network)` draws a network and runs the layout. This is the only place the layout runs, so node positions stay fixed during a simulation.
- `updateStates(snapshot)` recolors nodes from one history step.
- `resetStates()` sets every node back to vulnerable.
- `getPatientZero()` returns the selected node's id, or `null`.
- `STATE_COLORS` holds the four state colors.

**`controls.js`**

- `getParams()` returns all inputs as one object, with values kept in valid ranges.
- `bindControls(handlers)` connects the buttons to functions in `main.js`.
- `setButtonStates({ hasNetwork, hasPatientZero, running, finished })` enables or disables buttons.
- `showPatientZero(id)` and `getStepDelay()`.

**`simulation.js`**

- `createPlayer({ onStep, onChange })` returns a player with `load`, `play`, `pause`, `step`, `rewind`, `clear`, `setDelay`, `isRunning`, `isFinished`, `hasHistory`, `currentIndex` and `getHistory`.

**`charts.js`**

- `initCharts()`, `showHistoryUpTo(history, index)`, `clearCharts()` and `showNetworkStats(network)`.
- `SERVICE_THRESHOLDS` holds the degraded and down levels drawn on the service-load chart.

---

## Mock data vs. the real backend

With `USE_MOCK = true` (the default), `api.js` generates everything in the browser:

- **Network:** a random (Erdős–Rényi) graph in which each pair of devices is connected with probability `avgDegree / (nodeCount − 1)`.
- **Simulation:** each step, every compromised device infects each vulnerable neighbor with the spread probability, then recovers with the recovery probability. All changes in a step are computed from the previous step's states and applied together, so a newly infected device can't infect others in the same step.
- **Randomness:** a seeded random number generator (mulberry32), so results are repeatable.

The mock **ignores network type and defense strategy.** Those are handled by the real backend.

### Connecting the real backend

1. Start the backend server.
2. If it doesn't run on port 8000, change the port in `vite.config.js`:
   ```js
   proxy: { '/api': 'http://localhost:8000' }
   ```
3. In `src/api.js`, set `USE_MOCK = false`.
4. Run `npm run dev`.

The frontend calls `/api/...` and Vite forwards those requests to the backend, so the browser never makes a cross-origin request and no CORS setup is needed.

### Endpoints the frontend uses

| Endpoint               | Request body                                                                                                                           | Response                                                                                          |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `POST /api/network`    | The `getParams()` object: `networkType`, `nodeCount`, `avgDegree`, `seed`, `infectionProb`, `recoveryProb`, `defense`, `defenseBudget` | `{ nodes: [{id, degree}], edges: [{source, target}], stats: {nodes, edges, avgDegree, density} }` |
| `POST /api/simulation` | The same object, plus `patientZero`, `nodes` and `edges`                                                                               | `{ history: [{ step, nodes: [{id, state}], metrics }], summary }`                                 |

Each step's `metrics` holds `vulnerable`, `compromised`, `patched`, `quarantined` (counts), `serviceLoad` (% of capacity), `serviceStatus` (`healthy`, `degraded` or `down`) and `avgBotProximity` (number or `null`).

These names must match the backend exactly:

| Field           | Values                                                                           |
| --------------- | -------------------------------------------------------------------------------- |
| `networkType`   | `random`, `small_world`, `scale_free`                                            |
| `defense`       | `none`, `random_patching`, `targeted_patching`, `quarantine`, `targeted_cleanup` |
| `state`         | `vulnerable`, `compromised`, `patched`, `quarantined`                            |
| `defenseBudget` | a fraction: 10% is sent as `0.1`                                                 |

If a request fails, the frontend shows an error popup and logs the details in the browser console.

---

## Testing

The frontend has no automated test suite. These are the manual checks used during development, with the dev server running:

| Scenario                              | Expected result                                                       |
| ------------------------------------- | --------------------------------------------------------------------- |
| Page loads                            | A gray network appears; only Generate is enabled                      |
| Generate with 10, 100 and 500 devices | A new network of that size; 500 nodes take about 2 seconds to lay out |
| Click a node                          | "Patient Zero" label appears; Start, Step and Reset turn on           |
| Start, then Pause, then Start         | Playback stops and continues from the same step                       |
| Step                                  | Advances exactly one step; the step counter goes 0, 1, 2…             |
| Fast double-click on Start            | Each step still plays once, in order                                  |
| Reset                                 | Graph turns gray, charts clear, Patient Zero stays selected           |
| Spread probability 0                  | Never more than 1 bot                                                 |
| Spread probability 1, recovery 0      | Every device reachable from Patient Zero is compromised               |
| Patient Zero with no connections      | Nothing spreads (correct behavior)                                    |
| Same seed twice                       | Identical network and outbreak                                        |
| Browser window at 1024×768            | Playback buttons stay visible; stats move under the graph             |

## Troubleshooting

| Problem                                                                          | Likely cause and fix                                                                                                                |
| -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Blank page                                                                       | Check the browser console for errors. Make sure `npm install` ran in `frontend/`.                                                   |
| Graph area is empty                                                              | The `#cy` container has no height, or `styles.css` isn't imported at the top of `main.js`                                           |
| `npm run dev` fails                                                              | Check `node -v` (20.19+ or 22.12+ needed) and that `package.json` has `"type": "module"`                                            |
| Clicking a node does nothing                                                     | A simulation is playing; pause or reset first                                                                                       |
| Nothing spreads                                                                  | Patient Zero has no connections; pick a bigger node                                                                                 |
| "Simulation failed" or "Network generation failed" popup with `USE_MOCK = false` | The backend isn't running, is on a different port than `vite.config.js`, or returned an error (see the console and the Network tab) |
| Nodes stay gray during a real run                                                | The backend is using a state name the frontend doesn't know                                                                         |

---

## Credits

| Resource                                       | Used for                                    | License       |
| ---------------------------------------------- | ------------------------------------------- | ------------- |
| [Cytoscape.js](https://js.cytoscape.org/) 3.35 | Network visualization and the "cose" layout | MIT           |
| [Chart.js](https://www.chartjs.org/) 4.6       | Line charts                                 | MIT           |
| [Vite](https://vite.dev/) 8                    | Development server and build tool           | MIT           |
| mulberry32, by Tommy Ettinger                  | Seeded random number generator in `api.js`  | Public domain |

The Erdős–Rényi, Watts–Strogatz and Barabási–Albert models are standard network models.
