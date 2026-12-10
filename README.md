# Botnet Propagation & Network Resilience Simulator

**CECS 427 · Dynamic Networks**

How does the way devices are connected affect how far a botnet spreads, and which defense best protects a shared service when only a few devices can be treated? Generate a simulated network, choose the first compromised device, and watch the outbreak one step at a time. The networks and service traffic are synthetic. The demo needs no dataset or traffic capture.

## Run the app

You need Git, Python 3, Node.js with npm, and a browser. The project was tested with **Python 3.15.3** and **Node.js 24.24.0**. The repository specifies Python dependency lower bounds without pinning an interpreter. The locked Vite release accepts Node 20.x from 20.19.0, or Node 22.12.0 and later. See the [Python requirements](requirements.txt) and [frontend lockfile](frontend/package-lock.json).

Clone the project and enter the repository root:

```sh
git clone https://github.com/Guederas/CECS-427---Final-Project.git
cd CECS-427---Final-Project
```

### Terminal 1 — Flask backend

From the repository root, create and activate the virtual environment. On macOS or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Then run these commands in the same terminal on either platform:

```sh
python -m pip install -r requirements.txt
python -m backend.app
```

Leave Flask running. Open `http://127.0.0.1:8000/api/health` in a browser. It should return `{"status":"ok"}`.

### Terminal 2 — Vite frontend

Open a second terminal **at the repository root**:

```sh
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite, normally `http://localhost:5173`. The full demo uses the **live Flask backend**, the default in this checkout. Vite forwards the browser’s `/api` requests to port 8000.

## Five-device demo

1. In **Network**, choose **Random (Erdős–Rényi)**, set **Number of devices** to **5**, **Average connections per device** to **4**, and **Random seed** to **5**. Click **Generate network**. Every device should have four neighbors.
2. Click **any node** in the graph to select it as **Patient Zero**. In **Malware**, set spread probability to **1.00**, recovery probability to **1.00**, and max steps to **10**.
3. In **Defense**, choose **Quarantine**, set the budget to **40%** (two devices for the whole run), and set detection probability to **0.50**.
4. Click **Step** three times. The first click shows step 0. Compare the graph and device-state chart with the counts below. For automatic playback, use **Start** and **Pause**.

| Step | Active bots | Vulnerable | Patched | Quarantined |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | 4 | 0 | 0 |
| 1 | 4 | 0 | 1 | 0 |
| 2 | 0 | 0 | 3 | 2 |

The outbreak is contained at step 2. **All five devices were compromised, but the peak was four active bots** because Patient Zero recovered in the same step that its four neighbors became infected.

To compare defenses, choose **Trials per defense** under **Compare defenses** and click **Run comparison**. Each trial generates a graph and selects its own Patient Zero from a seed. All five strategies use the same graph and starting device for that trial. Choose **Peak bots** to compare outbreak size or **Service downtime (steps)** to compare the effect on the service.

## What the simulator models

A **node** is a device. An **undirected edge** is a connection across which either device can spread infection to the other. Step 0 records the initial states. On each subsequent **step**, the reactive defense acts first. Remaining active bots can infect vulnerable neighbors and can also recover. The simulator applies spread and recovery together, so a newly compromised device can first spread on the following step.

The sample data come from NetworkX. The generator takes a topology, device count, target average degree, and seed. Reusing those settings reproduces the graph. The actual average degree depends on the model.

| Topology | How the connections are formed |
| --- | --- |
| Random · Erdős–Rényi | Each possible pair connects independently with probability `target average degree / (device count − 1)`. |
| Small-world · Watts–Strogatz | Devices start on a ring connected to nearby neighbors. Rewiring with probability 0.1 introduces shortcuts. |
| Scale-free · Barabási–Albert | Each new device preferentially connects to devices that already have many neighbors, producing hubs. |

**Service load** starts at 20% of capacity and increases by two percentage points per active bot. The service is healthy below 70%, degraded from 70% to below 100%, and down at 100% or higher. Downtime counts simulated steps spent down.

### Defense controls

| Strategy | Effect |
| --- | --- |
| No defense | Devices follow ordinary spread and recovery. This is the comparison baseline. |
| Random patching | Before step 0, patch a seeded random sample of devices, excluding Patient Zero. |
| Targeted patching | Before step 0, patch the devices with the most neighbors, excluding Patient Zero. |
| Quarantine | Before spread, isolate detected bots by cutting their connections. If too many are detected, choose randomly within the remaining budget. |
| Targeted cleanup | Before spread, patch detected bots in descending order of degree. Their connections stay in place. |

**Defense budget** caps interventions across the whole run. Multiply the total device count by the budget fraction and round down. **Detection probability** is the per-step chance of noticing each active bot while a reactive defense has budget. It defaults to 1.00 and applies to quarantine and targeted cleanup. **Recovery probability** is an active bot’s separate chance of becoming patched through ordinary recovery each step, without spending defense budget.

## Architecture and testing

**Step** and **Start** request a run through `frontend/src/api.js`. Flask’s `POST /api/simulation` rebuilds the displayed network from its nodes and edges, applies the chosen defense, and runs propagation on a NetworkX graph. The response includes each step’s device states, service load and bot proximity, plus a run summary. Cytoscape.js colors the nodes and Chart.js plots the returned history as the reader steps or plays through it. Network generation and multi-trial comparison use `POST /api/network` and `POST /api/experiment`, respectively.

From the repository root with the Python environment active, run the backend suite:

```sh
python -m pytest
```

The [tests](tests/) exercise seeded graph generation, propagation, defenses, graph metrics, service thresholds, and API and experiment behavior. For the frontend production build, run the following from `frontend/` after `npm ci`:

```sh
npm run build
```

Use the five-device demo above as the end-to-end check. For implementation details, see the [backend API guide](documentation/Backend_Documentation.md), [frontend guide](frontend/README.md), [topology guide](documentation/network-gen-top.md), and [defense guide](documentation/defense-quarantine-recovery.md).

## Team contributions

| Contributor (`github`) | Delivered |
| --- | --- |
| 1 · Justin Dela Cruz (`jdelacruz1223`) | Three seeded graph generators, topology statistics, browser-ready graph data, and generator tests. |
| 2 · Tiago Borges (`tiagoborges04`) | Step-based spread and recovery, device-state history, outbreak summaries, and propagation tests. |
| 3 · Phuong Tran (`mochi52`) | Degree and betweenness centrality, component and shortest-path metrics, bot proximity, and analysis tests. |
| 4 · Jean Harden-Guedes (`Guederas`) | Pre-patching, quarantine and cleanup strategies, seeded detection, defense tests, and fixes connecting simulation results to the UI. |
| 5 · Helen Ton (`heleon`) | Flask endpoints, service load and downtime, paired defense experiments, and live frontend integration. |
| 6 · Kevin (`NotKevo`) | Interactive graph and Patient Zero selection, playback, charts, run statistics, and defense comparison controls. |

## References and credits

- David Easley and Jon Kleinberg, *Networks, Crowds, and Markets*, provides the course background for the graph models. The topology guide relates the Erdős–Rényi, Watts–Strogatz, and Barabási–Albert models to the NetworkX generators used here. [Model references and implementation notes](documentation/network-gen-top.md)
- The backend uses Flask and NetworkX, Python’s seeded random sampling, pytest for testing, and Matplotlib for optional test-graph rendering. [Dependencies](requirements.txt) · [Graph, sampling, and testing references](documentation/defense-quarantine-recovery.md#code-and-references)
- The frontend uses Cytoscape.js, Chart.js, and Vite. The optional browser mock uses Tommy Ettinger’s public-domain mulberry32 generator. [Frontend credits and library links](frontend/README.md#credits)
- OpenAI Codex assisted with guided defense implementation, code review, and documentation. [Defense implementation credits](documentation/defense-quarantine-recovery.md#code-and-references) · [Team workflow](documentation/Team_Workflow.md) · [Course project instructions](documentation/Group_Project_Instructions_%20CECS_427_Sec02.pdf)