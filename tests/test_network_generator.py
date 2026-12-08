import json

import networkx as nx
import pytest

from backend.network_generator import (
    NETWORK_TYPES,
    RANDOM,
    SCALE_FREE,
    SMALL_WORLD,
    generate_network,
    generate_random,
    generate_scale_free,
    generate_small_world,
    network_stats,
    to_frontend_json,
)


def edge_set(G):
    return {tuple(sorted(e)) for e in G.edges}


@pytest.mark.parametrize("network_type", NETWORK_TYPES)
@pytest.mark.parametrize("n", [10, 50, 100, 500])
def test_node_count_and_labels(network_type, n):
    G = generate_network(network_type, node_count=n, avg_degree=4, seed=1)
    assert isinstance(G, nx.Graph)
    assert not G.is_directed()
    assert sorted(G.nodes) == list(range(n))


@pytest.mark.parametrize("network_type", NETWORK_TYPES)
def test_no_self_loops_or_multi_edges(network_type):
    G = generate_network(network_type, node_count=100, avg_degree=6, seed=3)
    assert nx.number_of_selfloops(G) == 0
    assert type(G) is nx.Graph


@pytest.mark.parametrize("network_type", NETWORK_TYPES)
def test_every_node_starts_vulnerable(network_type):
    G = generate_network(network_type, node_count=30, seed=0)
    assert set(nx.get_node_attributes(G, "state").values()) == {"vulnerable"}
    assert len(nx.get_node_attributes(G, "state")) == 30


@pytest.mark.parametrize("network_type", NETWORK_TYPES)
def test_graph_metadata(network_type):
    G = generate_network(network_type, node_count=40, avg_degree=4, seed=9)
    assert G.graph["network_type"] == network_type
    assert G.graph["seed"] == 9
    assert isinstance(G.graph["params"], dict) and G.graph["params"]
    assert G.graph["stats"] == network_stats(G)


@pytest.mark.parametrize("network_type", NETWORK_TYPES)
def test_same_seed_same_graph(network_type):
    a = generate_network(network_type, node_count=100, avg_degree=4, seed=42)
    b = generate_network(network_type, node_count=100, avg_degree=4, seed=42)
    assert edge_set(a) == edge_set(b)
    assert to_frontend_json(a) == to_frontend_json(b)


@pytest.mark.parametrize("network_type", NETWORK_TYPES)
def test_different_seed_different_graph(network_type):
    a = generate_network(network_type, node_count=100, avg_degree=4, seed=1)
    b = generate_network(network_type, node_count=100, avg_degree=4, seed=2)
    assert edge_set(a) != edge_set(b)


def test_random_average_degree_close_to_target():
    degrees = [
        generate_random(500, avg_degree=6, seed=s).graph["stats"]["avgDegree"]
        for s in range(10)
    ]
    assert sum(degrees) / len(degrees) == pytest.approx(6, rel=0.05)


@pytest.mark.parametrize("avg_degree, expected_k", [(1, 2), (2, 2), (3, 4), (4, 4), (5, 6), (20, 20)])
def test_small_world_k_from_avg_degree(avg_degree, expected_k):
    G = generate_small_world(100, avg_degree=avg_degree, seed=0)
    assert G.graph["params"]["k"] == expected_k
    assert G.graph["stats"]["avgDegree"] == expected_k


@pytest.mark.parametrize("avg_degree, expected_m", [(1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (20, 10)])
def test_scale_free_m_from_avg_degree(avg_degree, expected_m):
    n = 200
    G = generate_scale_free(n, avg_degree=avg_degree, seed=0)
    assert G.graph["params"]["m"] == expected_m
    assert G.number_of_edges() == expected_m * (n - expected_m)


def test_scale_free_has_hubs():
    G = generate_scale_free(500, avg_degree=4, seed=7)
    stats = G.graph["stats"]
    assert stats["maxDegree"] > 4 * stats["avgDegree"]


def test_small_world_with_no_rewiring_is_a_ring_lattice():
    G = generate_small_world(20, k=4, rewire_prob=0.0, seed=0)
    assert all(d == 4 for _, d in G.degree)
    assert G.has_edge(0, 1) and G.has_edge(0, 2) and G.has_edge(0, 19)


def test_scale_free_and_small_world_are_connected():
    assert nx.is_connected(generate_scale_free(200, avg_degree=2, seed=5))
    assert nx.is_connected(generate_small_world(200, avg_degree=4, rewire_prob=0, seed=5))


def test_small_avg_degree_is_capped_for_tiny_graphs():
    G = generate_small_world(5, avg_degree=4, seed=0)
    assert G.graph["params"]["k"] == 4
    G = generate_small_world(4, avg_degree=3, seed=0)
    assert G.graph["params"]["k"] == 2


def test_random_p_override():
    assert generate_random(30, p=0.0, seed=0).number_of_edges() == 0
    assert generate_random(30, p=1.0, seed=0).number_of_edges() == 30 * 29 // 2
    assert generate_random(30, p=0.3, seed=0).graph["params"] == {"p": 0.3}


def test_small_world_overrides():
    G = generate_network(SMALL_WORLD, 50, seed=0, k=6, rewire_prob=0.5)
    assert G.graph["params"] == {"k": 6, "rewire_prob": 0.5}


def test_scale_free_override():
    G = generate_network(SCALE_FREE, 50, seed=0, m=3)
    assert G.graph["params"] == {"m": 3}


def test_override_wins_over_avg_degree():
    G = generate_network(SCALE_FREE, 50, avg_degree=10, seed=0, m=1)
    assert G.graph["params"]["m"] == 1


def test_shortcuts_match_generate_network():
    assert edge_set(generate_random(60, 4, 11)) == edge_set(generate_network(RANDOM, 60, 4, 11))
    assert edge_set(generate_small_world(60, 4, 11)) == edge_set(generate_network(SMALL_WORLD, 60, 4, 11))
    assert edge_set(generate_scale_free(60, 4, 11)) == edge_set(generate_network(SCALE_FREE, 60, 4, 11))


@pytest.mark.parametrize("spelling, expected", [
    ("random", RANDOM),
    ("RANDOM", RANDOM),
    ("small-world", SMALL_WORLD),
    ("Small World", SMALL_WORLD),
    (" scale-free ", SCALE_FREE),
    ("scale_free", SCALE_FREE),
])
def test_type_spellings(spelling, expected):
    assert generate_network(spelling, 20, seed=0).graph["network_type"] == expected


@pytest.mark.parametrize("bad_type", ["ring", "", "erdos"])
def test_unknown_type_raises(bad_type):
    with pytest.raises(ValueError, match="unknown network_type"):
        generate_network(bad_type, 20)


def test_non_string_type_raises():
    with pytest.raises(TypeError):
        # ignore TypeError: non-string
        generate_network(None, 20) # type: ignore


@pytest.mark.parametrize("network_type, kwargs", [
    (RANDOM, {"m": 2}),
    (SMALL_WORLD, {"p": 0.1}),
    (SCALE_FREE, {"k": 4}),
    (RANDOM, {"typo": 1}),
])
def test_override_for_wrong_type_raises(network_type, kwargs):
    with pytest.raises(ValueError, match="does not take"):
        generate_network(network_type, 20, **kwargs)


@pytest.mark.parametrize("n", [0, 1, -5, 10_000])
def test_bad_node_count_raises(n):
    with pytest.raises(ValueError, match="node_count"):
        generate_network(RANDOM, n)


@pytest.mark.parametrize("n", [10.5, "50", True])
def test_non_integer_node_count_raises(n):
    with pytest.raises(TypeError):
        generate_network(RANDOM, n)


@pytest.mark.parametrize("k", [0, -1, 10])
def test_bad_avg_degree_raises(k):
    with pytest.raises(ValueError, match="avg_degree"):
        generate_network(RANDOM, 10, avg_degree=k)


def test_bad_seed_raises():
    with pytest.raises(ValueError):
        generate_network(RANDOM, 10, seed=-1)
    with pytest.raises(TypeError):
        # ignore TypeError for bad seed test
        generate_network(RANDOM, 10, seed="42") # type: ignore


@pytest.mark.parametrize("kwargs", [{"k": 3}, {"k": 0}, {"k": 20}, {"rewire_prob": 1.5}])
def test_bad_small_world_overrides_raise(kwargs):
    with pytest.raises(ValueError):
        generate_network(SMALL_WORLD, 20, **kwargs)


@pytest.mark.parametrize("m", [0, 20, 25])
def test_bad_scale_free_m_raises(m):
    with pytest.raises(ValueError):
        generate_network(SCALE_FREE, 20, m=m)


@pytest.mark.parametrize("p", [-0.1, 1.1])
def test_bad_random_p_raises(p):
    with pytest.raises(ValueError):
        generate_network(RANDOM, 20, p=p)


def test_small_world_needs_three_nodes():
    with pytest.raises(ValueError):
        generate_small_world(2, avg_degree=1)


def test_stats_on_known_graph():
    G = nx.Graph([(0, 1), (1, 2), (0, 2), (3, 4)])
    # ignore reportArgumentType: adding node with no edges
    G.add_node(5) # type: ignore
    stats = network_stats(G)
    assert stats == {
        "nodes": 6,
        "edges": 4,
        "avgDegree": pytest.approx(8 / 6),
        "density": pytest.approx(4 / 15),
        "components": 3,
        "largestComponent": 3,
        "maxDegree": 2,
        "topHub": "0",
    }


def test_stats_on_empty_and_edgeless_graphs():
    assert network_stats(nx.Graph())["nodes"] == 0
    assert network_stats(nx.Graph())["topHub"] is None
    G = nx.empty_graph(4)
    stats = network_stats(G)
    assert stats["edges"] == 0 and stats["density"] == 0
    assert stats["components"] == 4 and stats["largestComponent"] == 1


def test_stats_top_hub_is_star_centre():
    stats = network_stats(nx.star_graph(9))
    assert stats["topHub"] == "0" and stats["maxDegree"] == 9


@pytest.mark.parametrize("network_type", NETWORK_TYPES)
def test_frontend_json_shape(network_type):
    G = generate_network(network_type, node_count=25, avg_degree=4, seed=42)
    data = to_frontend_json(G)

    assert set(data) == {"nodes", "edges", "stats", "networkType", "params", "seed"}
    assert data["networkType"] == network_type
    assert data["seed"] == 42

    assert len(data["nodes"]) == 25
    for node in data["nodes"]:
        assert set(node) == {"id", "degree"}
        assert isinstance(node["id"], str)

    assert len(data["edges"]) == G.number_of_edges()
    ids = {n["id"] for n in data["nodes"]}
    for edge in data["edges"]:
        assert set(edge) == {"source", "target"}
        assert edge["source"] in ids and edge["target"] in ids

    for key in ("nodes", "edges", "avgDegree", "density"):
        assert key in data["stats"]

    json.dumps(data)


def test_frontend_json_degrees_match_edges():
    data = to_frontend_json(generate_scale_free(60, seed=3))
    counted = {n["id"]: 0 for n in data["nodes"]}
    for e in data["edges"]:
        counted[e["source"]] += 1
        counted[e["target"]] += 1
    assert counted == {n["id"]: n["degree"] for n in data["nodes"]}


def test_frontend_json_is_sorted_numerically():
    data = to_frontend_json(generate_random(15, avg_degree=4, seed=0))
    assert [n["id"] for n in data["nodes"]] == [str(i) for i in range(15)]
    for e in data["edges"]:
        assert int(e["source"]) < int(e["target"])


def test_frontend_json_on_plain_graph():
    data = to_frontend_json(nx.path_graph(3))
    assert data["edges"] == [{"source": "0", "target": "1"}, {"source": "1", "target": "2"}]
    assert data["networkType"] is None and data["params"] == {}
