from __future__ import annotations

import math
from numbers import Integral, Real
from typing import Any, Literal, overload

import networkx as nx


RANDOM = "random"
SMALL_WORLD = "small_world"
SCALE_FREE = "scale_free"
NETWORK_TYPES = (RANDOM, SMALL_WORLD, SCALE_FREE)

NetworkType = Literal["random", "small_world", "scale_free"]

DEFAULT_NODE_COUNT = 50
DEFAULT_AVG_DEGREE = 4
DEFAULT_REWIRE_PROB = 0.1
INITIAL_STATE = "vulnerable"

MIN_NODES = 2
MAX_NODES = 5000

__all__ = [
    "generate_network",
    "generate_random",
    "generate_small_world",
    "generate_scale_free",
    "network_stats",
    "to_frontend_json",
    "NETWORK_TYPES",
    "RANDOM",
    "SMALL_WORLD",
    "SCALE_FREE",
]


@overload
def generate_network(
    network_type: Literal["random"],
    node_count: int = ...,
    avg_degree: float = ...,
    seed: int | None = ...,
    *,
    p: float | None = ...,
) -> nx.Graph: ...


@overload
def generate_network(
    network_type: Literal["small_world"],
    node_count: int = ...,
    avg_degree: float = ...,
    seed: int | None = ...,
    *,
    k: int | None = ...,
    rewire_prob: float = ...,
) -> nx.Graph: ...


@overload
def generate_network(
    network_type: Literal["scale_free"],
    node_count: int = ...,
    avg_degree: float = ...,
    seed: int | None = ...,
    *,
    m: int | None = ...,
) -> nx.Graph: ...


def generate_network(
    network_type: str,
    node_count: int = DEFAULT_NODE_COUNT,
    avg_degree: float = DEFAULT_AVG_DEGREE,
    seed: int | None = None,
    **topology_params: Any,
) -> nx.Graph:
    kind = _normalise_type(network_type)
    _check_node_count(node_count)
    _check_avg_degree(avg_degree, node_count)
    _check_seed(seed)

    builder, allowed = _BUILDERS[kind]
    unknown = set(topology_params) - allowed
    if unknown:
        raise ValueError(
            f"'{kind}' does not take {sorted(unknown)}; allowed: {sorted(allowed)}"
        )

    G, params = builder(node_count, avg_degree, seed, **topology_params)

    nx.set_node_attributes(G, dict.fromkeys(G, INITIAL_STATE), "state")
    G.graph.update(
        network_type=kind,
        params=params,
        seed=seed,
        stats=network_stats(G),
    )
    return G


def generate_random(
    node_count: int = DEFAULT_NODE_COUNT,
    avg_degree: float = DEFAULT_AVG_DEGREE,
    seed: int | None = None,
    *,
    p: float | None = None,
) -> nx.Graph:
    return generate_network(RANDOM, node_count, avg_degree, seed, p=p)


def generate_small_world(
    node_count: int = DEFAULT_NODE_COUNT,
    avg_degree: float = DEFAULT_AVG_DEGREE,
    seed: int | None = None,
    *,
    k: int | None = None,
    rewire_prob: float = DEFAULT_REWIRE_PROB,
) -> nx.Graph:
    return generate_network(
        SMALL_WORLD, node_count, avg_degree, seed, k=k, rewire_prob=rewire_prob
    )


def generate_scale_free(
    node_count: int = DEFAULT_NODE_COUNT,
    avg_degree: float = DEFAULT_AVG_DEGREE,
    seed: int | None = None,
    *,
    m: int | None = None,
) -> nx.Graph:
    return generate_network(SCALE_FREE, node_count, avg_degree, seed, m=m)


def network_stats(G: nx.Graph) -> dict[str, Any]:
    n = G.number_of_nodes()
    e = G.number_of_edges()

    if n == 0:
        return {
            "nodes": 0,
            "edges": 0,
            "avgDegree": 0.0,
            "density": 0.0,
            "components": 0,
            "largestComponent": 0,
            "maxDegree": 0,
            "topHub": None,
        }

    components = list(nx.connected_components(G))
    hub, max_degree = min(G.degree, key=lambda item: (-item[1], _sort_key(item[0])))

    return {
        "nodes": n,
        "edges": e,
        "avgDegree": 2 * e / n,
        "density": nx.density(G),
        "components": len(components),
        "largestComponent": max(len(c) for c in components),
        "maxDegree": max_degree,
        "topHub": str(hub),
    }


def to_frontend_json(G: nx.Graph) -> dict[str, Any]:
    nodes = [
        {"id": str(node), "degree": G.degree(node)}
        for node in sorted(G.nodes, key=_sort_key)
    ]

    edge_pairs = []
    for u, v in G.edges:
        a, b = sorted((u, v), key=_sort_key)
        edge_pairs.append((a, b))
    edge_pairs.sort(key=lambda pair: (_sort_key(pair[0]), _sort_key(pair[1])))
    edges = [{"source": str(a), "target": str(b)} for a, b in edge_pairs]

    return {
        "nodes": nodes,
        "edges": edges,
        "stats": network_stats(G),
        "networkType": G.graph.get("network_type"),
        "params": dict(G.graph.get("params", {})),
        "seed": G.graph.get("seed"),
    }


def _build_random(n, avg_degree, seed, p=None):
    if p is None:
        p = min(1.0, avg_degree / (n - 1))
    else:
        _check_probability("p", p)
    G = nx.gnp_random_graph(n, p, seed=seed)
    return G, {"p": float(p)}


def _build_small_world(n, avg_degree, seed, k=None, rewire_prob=DEFAULT_REWIRE_PROB):
    if k is None:
        k = 2 * _round_half_up(avg_degree / 2)
        k = max(2, k)
        k = min(k, _largest_even_below(n))
    else:
        _check_int("k", k)
        if k < 2 or k % 2 != 0:
            raise ValueError(f"k must be an even number of at least 2, got {k}")
        if k >= n:
            raise ValueError(f"k must be less than node_count ({n}), got {k}")
    _check_probability("rewire_prob", rewire_prob)

    if k < 2:
        raise ValueError("small_world needs at least 3 nodes")

    G = nx.watts_strogatz_graph(n, k, rewire_prob, seed=seed)
    return G, {"k": int(k), "rewire_prob": float(rewire_prob)}


def _build_scale_free(n, avg_degree, seed, m=None):
    if m is None:
        m = max(1, _round_half_up(avg_degree / 2))
        m = min(m, n - 1)
    else:
        _check_int("m", m)
        if not 1 <= m < n:
            raise ValueError(f"m must be between 1 and node_count - 1 ({n - 1}), got {m}")

    G = nx.barabasi_albert_graph(n, m, seed=seed)
    return G, {"m": int(m)}


_BUILDERS = {
    RANDOM: (_build_random, {"p"}),
    SMALL_WORLD: (_build_small_world, {"k", "rewire_prob"}),
    SCALE_FREE: (_build_scale_free, {"m"}),
}


def _normalise_type(name: Any) -> str:
    if not isinstance(name, str):
        raise TypeError(f"network_type must be a string, got {type(name).__name__}")
    key = name.strip().lower().replace("-", "_").replace(" ", "_")
    if key not in NETWORK_TYPES:
        raise ValueError(
            f"unknown network_type {name!r}; expected one of {list(NETWORK_TYPES)}"
        )
    return key


def _check_int(label: str, value: Any) -> None:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise TypeError(f"{label} must be an integer, got {value!r}")


def _check_number(label: str, value: Any) -> None:
    if isinstance(value, bool) or not isinstance(value, Real) or math.isnan(value):
        raise TypeError(f"{label} must be a number, got {value!r}")


def _check_probability(label: str, value: Any) -> None:
    _check_number(label, value)
    if not 0 <= value <= 1:
        raise ValueError(f"{label} must be between 0 and 1, got {value}")


def _check_node_count(n: Any) -> None:
    _check_int("node_count", n)
    if not MIN_NODES <= n <= MAX_NODES:
        raise ValueError(
            f"node_count must be between {MIN_NODES} and {MAX_NODES}, got {n}"
        )


def _check_avg_degree(k: Any, n: int) -> None:
    _check_number("avg_degree", k)
    if not 0 < k <= n - 1:
        raise ValueError(
            f"avg_degree must be greater than 0 and at most node_count - 1 ({n - 1}), got {k}"
        )


def _check_seed(seed: Any) -> None:
    if seed is not None:
        _check_int("seed", seed)
        if seed < 0:
            raise ValueError(f"seed must be 0 or greater, got {seed}")


def _round_half_up(x: float) -> int:
    return math.floor(x + 0.5)


def _largest_even_below(n: int) -> int:
    return n - 1 if (n - 1) % 2 == 0 else n - 2


def _sort_key(node: Any) -> tuple:
    if isinstance(node, Integral):
        return (0, int(node), "")
    return (1, 0, str(node))
