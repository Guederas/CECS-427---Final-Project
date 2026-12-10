# BACKEND DOCUMENTATION: Backend API, Resilience, and Experiments

## Run

From the repository root, with the project's virtual environment active:

```bash
python -m pip install -r requirements.txt
python -m backend.app
```

The Flask API listens on `http://127.0.0.1:8000`. In another terminal, start the existing frontend with `cd frontend && npm install && npm run dev`, then open the Vite URL (normally `http://localhost:5173`). Vite forwards `/api` calls to Flask.

## Routes

- `GET /api/health` returns `{"status":"ok"}`.
- `POST /api/network` accepts the frontend's network settings and returns the network nodes, edges, and statistics.
- `POST /api/simulation` rebuilds the graph from the supplied node and edge lists, calls the propagation module, and adds service-load and bot-proximity metrics to each snapshot.
- `POST /api/experiment` accepts an optional `defenses` list. If omitted, it runs the single strategy in `defense`, defaulting to `none`. The UI explicitly sends all five names for comparisons. The response includes per-strategy aggregates and trial details. The success rate uses a paired no-defense run. Each trial’s `largestConnectedComponent` measures its final effective topology, with isolated nodes retained.

Both simulation and experiment requests accept optional `detectionProb` from 0 to 1 (default 1). At 0, reactive strategies follow the baseline, including stopping. At 1 they retain the original seeded selections. Other values use the run’s seeded RNG to try each compromised device independently before spread on every step with remaining budget. Selection is restricted to detected devices. Only an intervention spends budget.

The service model starts at 20% legitimate load, adds 2% per active bot, marks 70% as degraded, and 100% as down. It is an abstract simulation and sends no traffic. `defenseBudget` is a fraction (for example, `0.1` means 10%). `app.py` passes that setting to `apply_defense()`, then forwards the returned `initial_states` or `step_hook` arguments to `propagation.run_simulation()`.

