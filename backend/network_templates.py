"""Template: generate one network of each type through the network_generator API.

Run from the repository root:

    python -m backend.network_templates

Each request uses the same fields as the POST /api/network body the frontend
sends, so the same code can sit behind the endpoint in app.py.
"""

import json

from backend.network_generator import generate_network, to_frontend_json


REQUESTS = [
    {"networkType": "random", "nodeCount": 50, "avgDegree": 4, "seed": 42},
    {"networkType": "small_world", "nodeCount": 50, "avgDegree": 4, "seed": 42},
    {"networkType": "scale_free", "nodeCount": 50, "avgDegree": 4, "seed": 42},
]

def build_network(request: dict) -> dict:
    G = generate_network(
        request["networkType"],
        node_count=request["nodeCount"],
        avg_degree=request["avgDegree"],
        seed=request["seed"],
    )
    return to_frontend_json(G)


def main() -> None:
    for request in REQUESTS:
        response = build_network(request)

        print(f"=== {request['networkType']} ===")
        print("request: ", json.dumps(request))
        print("params:  ", json.dumps(response["params"]))
        print("stats:   ", json.dumps(response["stats"]))
        print("nodes[:3]", json.dumps(response["nodes"][:3]))
        print("edges[:3]", json.dumps(response["edges"][:3]))
        print()


if __name__ == "__main__":
    main()
