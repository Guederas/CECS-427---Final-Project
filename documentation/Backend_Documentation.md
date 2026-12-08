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
- `POST /api/experiment` accepts an optional `defenses` list. If omitted, it compares all five strategies. It returns per-strategy mean, median, and standard deviation for the requested metrics, plus trial details and paired no-defense comparisons.

The service model starts at 20% legitimate load, adds 2% per active bot, marks 70% as degraded, and 100% as down. It is an abstract simulation and sends no traffic. `defenseBudget` is a fraction (for example, `0.1` means 10%); rounding to a whole device is used for small networks.

The existing `propagation.py` accepts `initial_states` for pre-patching and `step_hook` for quarantine/cleanup. `app.py` adapts the frontend defense selection to those extension points; the malware spread and state updates remain in `propagation.py`.
