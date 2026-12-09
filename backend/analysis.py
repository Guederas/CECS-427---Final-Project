"""
Network analysis and metrics for the botnet simulator.

Computes structural graph metrics (centrality, connectivity, path lengths)
and infection-aware metrics such as bot proximity:

    For each clean device, how many hops away is the nearest compromised bot?

Main entry point:
    calculate_metrics(graph, states=None)

States may come from Person 2's simulation snapshots or from node attributes
set by Person 1's network generator. This module does not require those
packages at import time — pass a NetworkX graph and an optional state map.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal

import networkx as nx

VULNERABLE = "vulnerable"
COMPROMISED = "compromised"
PATCHED = "patched"
QUARANTINED = "quarantined"

VALID_STATES = (VULNERABLE, COMPROMISED, PATCHED, QUARANTINED)
CentralityMethod = Literal["degree", "betweenness"]

__all__ = [
    "VULNERABLE",
    "COMPROMISED",
    "PATCHED",
    "QUARANTINED",
    "VALID_STATES",
    "calculate_metrics",
    "resolve_states",
    "degree_centrality_scores",
    "betweenness_centrality_scores",
    "rank_nodes",
    "influential_nodes",
    "component_stats",
    "average_shortest_path",
    "bot_proximity",
    "average_bot_proximity",
]


def _sort_key(node: Any) -> tuple:
    """Deterministic tie-break: numbers before strings, then by value."""
    return (isinstance(node, str), node)


def resolve_states(
    graph: nx.Graph,
    states: Mapping[Any, str] | Sequence[Mapping[str, Any]] | None = None,
) -> dict[Any, str]:
    """
    Build a node -> state mapping for ``graph``.

    Accepted ``states`` forms:
      - None: use each node's ``state`` attribute, else ``vulnerable``
      - dict: ``{node: state}`` (keys may be ints or string ids)
      - list: simulation-style ``[{"id": "...", "state": "..."}, ...]``
    """
    if graph.number_of_nodes() == 0:
        return {}

    if states is None:
        attrs = nx.get_node_attributes(graph, "state")
        return {node: attrs.get(node, VULNERABLE) for node in graph.nodes()}

    if isinstance(states, Mapping):
        lookup = {str(key): value for key, value in states.items()}
        # Prefer exact node keys when present (handles int nodes).
        resolved: dict[Any, str] = {}
        for node in graph.nodes():
            if node in states:
                resolved[node] = states[node]
            elif str(node) in lookup:
                resolved[node] = lookup[str(node)]
            else:
                resolved[node] = VULNERABLE
        return resolved

    # Sequence of {"id": ..., "state": ...} snapshot rows.
    by_id = {str(row["id"]): row["state"] for row in states}
    return {node: by_id.get(str(node), VULNERABLE) for node in graph.nodes()}


def degree_centrality_scores(graph: nx.Graph) -> dict[Any, float]:
    """Normalized degree centrality for every node."""
    if graph.number_of_nodes() == 0:
        return {}
    return dict(nx.degree_centrality(graph))


def betweenness_centrality_scores(
    graph: nx.Graph,
    *,
    normalized: bool = True,
) -> dict[Any, float]:
    """Betweenness centrality for every node."""
    if graph.number_of_nodes() == 0:
        return {}
    return dict(nx.betweenness_centrality(graph, normalized=normalized))


def rank_nodes(
    scores: Mapping[Any, float],
    *,
    top_n: int | None = None,
) -> list[Any]:
    """
    Rank nodes by score descending; ties broken by node id for stability.

    Returns node ids only (highest first). Useful for Person 4's targeted
    defenses (degree / betweenness patching).
    """
    ranked = sorted(scores, key=lambda node: (-scores[node], _sort_key(node)))
    if top_n is not None:
        if top_n < 0:
            raise ValueError("top_n must be non-negative")
        return ranked[:top_n]
    return ranked


def influential_nodes(
    graph: nx.Graph,
    method: CentralityMethod = "degree",
    *,
    top_n: int | None = None,
) -> list[Any]:
    """Return the most central nodes by ``degree`` or ``betweenness``."""
    if method == "degree":
        scores = degree_centrality_scores(graph)
    elif method == "betweenness":
        scores = betweenness_centrality_scores(graph)
    else:
        raise ValueError("method must be 'degree' or 'betweenness'")
    return rank_nodes(scores, top_n=top_n)


def component_stats(graph: nx.Graph) -> dict[str, Any]:
    """Connected-component summary."""
    n = graph.number_of_nodes()
    if n == 0:
        return {
            "components": 0,
            "largestComponent": 0,
            "largestComponentFraction": 0.0,
        }

    components = list(nx.connected_components(graph))
    largest = max(len(c) for c in components)
    return {
        "components": len(components),
        "largestComponent": largest,
        "largestComponentFraction": largest / n,
    }


def average_shortest_path(graph: nx.Graph) -> float | None:
    """
    Average shortest-path length on the largest connected component.

    Returns None when the LCC has fewer than 2 nodes.
    """
    if graph.number_of_nodes() < 2:
        return None

    components = list(nx.connected_components(graph))
    if not components:
        return None

    largest = max(components, key=len)
    if len(largest) < 2:
        return None

    subgraph = graph.subgraph(largest)
    return float(nx.average_shortest_path_length(subgraph))


def bot_proximity(
    graph: nx.Graph,
    states: Mapping[Any, str] | Sequence[Mapping[str, Any]] | None = None,
) -> dict[Any, int | None]:
    """
    Hop distance from each clean device to the nearest compromised bot.

    Clean = any non-compromised state (vulnerable, patched, quarantined).
    Compromised nodes are omitted from the result.
    Unreachable clean nodes map to None.
    """
    resolved = resolve_states(graph, states)
    bots = [node for node, state in resolved.items() if state == COMPROMISED]

    if not bots:
        return {
            node: None
            for node, state in resolved.items()
            if state != COMPROMISED
        }

    # Multi-source BFS: distance from the set of all bots.
    distances = nx.multi_source_dijkstra_path_length(graph, bots, weight=None)
    proximity: dict[Any, int | None] = {}
    for node, state in resolved.items():
        if state == COMPROMISED:
            continue
        dist = distances.get(node)
        proximity[node] = int(dist) if dist is not None else None
    return proximity


def average_bot_proximity(
    graph: nx.Graph,
    states: Mapping[Any, str] | Sequence[Mapping[str, Any]] | None = None,
) -> float | None:
    """
    Mean hop distance to the nearest bot among reachable vulnerable devices.

    The frontend guide defines the average over vulnerable devices. The
    per-device bot_proximity map also serves broader clean-device analysis.
    """
    resolved = resolve_states(graph, states)
    distances = bot_proximity(graph, resolved)
    reachable = [d for node, d in distances.items() if resolved[node] == VULNERABLE and d is not None]
    if not reachable:
        return None
    return sum(reachable) / len(reachable)


def calculate_metrics(
    graph: nx.Graph,
    states: Mapping[Any, str] | Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Compute the full metrics bundle used by the API / experiment framework.

    Parameters
    ----------
    graph:
        NetworkX undirected graph (Person 1 output).
    states:
        Optional infection states (Person 2 snapshot dict/list). If omitted,
        node ``state`` attributes are used when present.

    Returns
    -------
    dict with structural metrics, centrality leaders, and bot-proximity stats.
    """
    if not isinstance(graph, nx.Graph):
        raise TypeError("graph must be a NetworkX Graph")
    if graph.is_directed():
        raise TypeError("graph must be undirected")

    n = graph.number_of_nodes()
    e = graph.number_of_edges()
    resolved = resolve_states(graph, states)

    degree_scores = degree_centrality_scores(graph)
    betweenness_scores = betweenness_centrality_scores(graph)
    comps = component_stats(graph)
    proximity = bot_proximity(graph, resolved)

    bots = sum(1 for state in resolved.values() if state == COMPROMISED)
    state_counts = {state: 0 for state in VALID_STATES}
    for state in resolved.values():
        if state in state_counts:
            state_counts[state] += 1
        else:
            state_counts[state] = state_counts.get(state, 0) + 1

    highest_degree = rank_nodes(degree_scores, top_n=1)
    highest_betweenness = rank_nodes(betweenness_scores, top_n=1)

    reachable_clean = sum(1 for d in proximity.values() if d is not None)
    unreachable_clean = sum(1 for d in proximity.values() if d is None)

    return {
        "nodes": n,
        "edges": e,
        "avgDegree": (2 * e / n) if n else 0.0,
        "density": float(nx.density(graph)) if n else 0.0,
        "components": comps["components"],
        "largestComponent": comps["largestComponent"],
        "largestComponentFraction": comps["largestComponentFraction"],
        "avgShortestPath": average_shortest_path(graph),
        "degreeCentrality": {str(k): v for k, v in degree_scores.items()},
        "betweennessCentrality": {
            str(k): v for k, v in betweenness_scores.items()
        },
        "highestDegreeNode": (
            str(highest_degree[0]) if highest_degree else None
        ),
        "highestBetweennessNode": (
            str(highest_betweenness[0]) if highest_betweenness else None
        ),
        "influentialByDegree": [
            str(node) for node in rank_nodes(degree_scores)
        ],
        "influentialByBetweenness": [
            str(node) for node in rank_nodes(betweenness_scores)
        ],
        "bots": bots,
        "percentCompromised": (100.0 * bots / n) if n else 0.0,
        "stateCounts": state_counts,
        "botProximity": {
            str(node): dist for node, dist in proximity.items()
        },
        "avgBotProximity": average_bot_proximity(graph, resolved),
        "reachableClean": reachable_clean,
        "unreachableClean": unreachable_clean,
    }
