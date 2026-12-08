# Network Generation & Topology
## `backend/network_generator.py`
Owner: Justin Dela Cruz

This module builds the three network models the simulator compares and returns them as NetworkX graphs:

| `network_type` | Model | Built with |
| --- | --- | --- |
| `random` | Erdős–Rényi G(n, p) | `nx.gnp_random_graph` |
| `small_world` | Watts–Strogatz (ring lattice with random rewiring) | `nx.watts_strogatz_graph` |
| `scale_free` | Barabási–Albert (preferential attachment) | `nx.barabasi_albert_graph` |

The module depends only on NetworkX and the Python standard library. It imports no other project module, so other modules can use it and its tests can run whatever state the rest of the backend is in.

Each Network Model section covers the relevant algorithm, its pseudocode, and example usage of the model showing input and output.

---

## Network Models

Source: Easley & Kleinberg, *Networks, Crowds, and Markets* (`networks-book.pdf`).

The pseudocode describes what the NetworkX 3.6 generator actually runs, using this module's parameter names. The textbook versions of the second and third models differ from the NetworkX versions. Each subsection notes the differences.

### `random`: Erdős–Rényi G(n, p)
#### Input and Output
```text
input:  
    node_count, 
    avg_degree, 
    seed, 
    [p]

output: 
    nx.Graph(
        nodes, 
        edges, 
        node state, 
        params["p"], 
        stats
    )
```

#### Example usage:

```python
from backend.network_generator import generate_random

G = generate_random(node_count=10, avg_degree=4, seed=42)

G.graph["params"]          # {"p": 0.444...}  (4 / (10 - 1))
dict(G.degree)             # {0: 5, 1: 5, 2: 5, 3: 5, 4: 2, 5: 3, 6: 3, 7: 3, 8: 4, 9: 7}
G.graph["stats"]           # {"nodes": 10, "edges": 21, "avgDegree": 4.2, ...}
```
#### Explanation
**Definition:** The simplest random graph model is $G_{n,p}$:

- $n$ vertices
- Each possible edge $\{u, v\} \in E$ exists independently with probability $0 \le p \le 1$.
  - For every possible pair of vertices, flip a biased coin: heads → add an edge, tails → no edge.
  - Each edge decision is made independently of all others.

It is the baseline model for large networks: what network structure looks like without design or social structure.

**Giant Component Theorem (1961):** If $p \ge \frac{\ln 64}{n}$, then $G_{n,p}$ contains a giant component with high probability. If the largest component has size $X \le \frac{n}{2}$, the vertex set can be split into two large sets $A$ and $B$ with $\frac{n}{4} \le |A|, |B| \le \frac{3n}{4}$, and the probability that no edges exist between them is $\Pr[X \le n/2] \le 2^{-n/8}$. 
In short, as $p$ increases, small components merge suddenly, not gradually.

**Connectivity threshold:** Let $p = \frac{c \ln n}{n}$ where $c > 0$ is a constant. Then

$$\lim_{n \to \infty} \Pr(G_{n,p} \text{ is connected}) = \begin{cases} 1 & c > 1 \\ 0 & c < 1 \end{cases}$$

Connectivity emerges suddenly, and the threshold depends logarithmically on $n$.

**Pseudocode** (`nx.gnp_random_graph(n, p, seed)`):

```text
GNP(n, p):
    G ← graph with nodes 0 .. n-1 and no edges
    if p ≥ 1: return complete graph on n nodes
    if p ≤ 0: return G
    for each unordered pair {u, v} with u < v:      # n(n-1)/2 coin flips
        if random() < p:
            add edge {u, v} to G
    return G
```

**In this simulator:** `p = avg_degree / (n - 1)`, so the expected degree is `avg_degree`. With the default `n = 50` and `avg_degree = 4`, `p = 4/49 ≈ 0.082`. That is just under the theorem's sufficient condition ($\ln 64 / 50 \approx 0.083$) and gives $c = pn / \ln n \approx 1.04$, right at the connectivity threshold. The defaults therefore sit where connectivity "snaps" in, and lower `avg_degree` values fall below it. That is why random graphs at low degree often have isolated devices.


---

### `small_world`: Watts–Strogatz
#### Input and Output
```text
input:  
    node_count, 
    avg_degree, 
    seed, 
    [k], 
    [rewire_prob]

output: 
    nx.Graph(
        nodes, 
        edges, 
        node state, 
        params["k"], 
        params["rewire_prob"], 
        stats
    )
```

#### Example usage:

```python
from backend.network_generator import generate_small_world

G = generate_small_world(node_count=10, avg_degree=4, seed=42)

G.graph["params"]          # {"k": 4, "rewire_prob": 0.1}
dict(G.degree)             # {0: 4, 1: 5, 2: 4, 3: 3, 4: 5, 5: 4, 6: 5, 7: 3, 8: 4, 9: 3}
G.graph["stats"]           # {"nodes": 10, "edges": 20, "avgDegree": 4.0, ...}  (exactly k)
```

#### Explanation

**Source:** "The Small-World Phenomenon", §20.2 "Structure and Randomness", pp. 613–616.

**Phenomenon:** The path of friends connecting any two people is surprisingly short ("six degrees of separation", Milgram's 1960s experiment). Real networks are highly clustered and have short average path lengths. Examples include the Internet, social networks, P2P overlays and the power grid.

**Definition:** Nodes on a grid link to every node within $r$ steps (homophily, which creates triangles) and to $k$ random nodes (weak ties, which create shortcuts). The result is highly clustered but has short paths: a little randomness is enough to make the world "small".

**Difference from NetworkX:** The textbook paraphrases the model as a 2-D grid with *added* random links. NetworkX implements Watts and Strogatz's original 1998 construction: a 1-D ring lattice whose edges are *rewired* with probability `rewire_prob`. Both start from a clustered structure and add a little randomness. Rewiring keeps the edge count fixed, which is why the average degree is exactly `k`.

**Pseudocode** (`nx.watts_strogatz_graph(n, k, rewire_prob, seed)`):

```text
WATTS_STROGATZ(n, k, β):                       # β = rewire_prob, k even
    if k = n: return complete graph on n nodes
    G ← graph with nodes 0 .. n-1 and no edges

    # 1. Ring lattice: link each node to k/2 neighbours on each side
    for j in 1 .. k/2:
        for u in 0 .. n-1:
            add edge {u, (u + j) mod n}

    # 2. Rewire: the near end of each lattice edge stays, the far end moves
    for j in 1 .. k/2:                          # by distance on the ring
        for u in 0 .. n-1:                      # by node label
            v ← (u + j) mod n
            if random() < β:
                w ← uniform random node
                while w = u or {u, w} ∈ G:       # no self-loops or duplicate edges
                    if deg(u) ≥ n - 1: skip this edge   # u already linked to everyone
                    w ← uniform random node
                remove edge {u, v}; add edge {u, w}
    return G
```

**In this simulator:** `k = avg_degree` rounded half-up to an even number, and `rewire_prob = 0.1` by default. A small β keeps most lattice triangles (high clustering) and adds enough long-range shortcuts to shorten paths. `rewire_prob = 0` gives the plain ring lattice, and `rewire_prob = 1` gives a graph close to a random graph.

---

### `scale_free`: Barabási–Albert (preferential attachment)
#### Input and Output
```text
input:  
    node_count, 
    avg_degree, 
    seed, 
    [m]

output: 
    nx.Graph(
        nodes, 
        edges, 
        node state, 
        params["m"], 
        stats
    )
```

#### Example usage:

```python
from backend.network_generator import generate_scale_free

G = generate_scale_free(node_count=10, avg_degree=4, seed=42)

G.graph["params"]          # {"m": 2}
dict(G.degree)             # {0: 6, 1: 6, 2: 2, 3: 3, 4: 4, 5: 2, 6: 3, 7: 2, 8: 2, 9: 2}  (hubs 0 and 1)
G.graph["stats"]           # {"nodes": 10, "edges": 16, "avgDegree": 3.2, ...}  (m * (n - m) edges)
```

#### Explanation

**Source:** Not in the slides. Textbook §18.3 "Rich-Get-Richer Models", pp. 547–548.

**Definition (textbook):** A model for how Web pages create links:

1. Pages are created in order and named $1, 2, 3, \ldots, N$.
2. When page $j$ is created, it links to an earlier page:
   - (a) With probability $p$, page $j$ chooses a page $i$ uniformly at random from all earlier pages and links to it.
   - (b) With probability $1 - p$, page $j$ chooses a page $\ell$ with probability proportional to $\ell$'s current number of in-links, and links to $\ell$.

Rule (b) is the "rich-get-richer" dynamic, also known as **preferential attachment**: a node's chance of gaining a link is proportional to its current popularity. Over many pages, the fraction of pages with $k$ in-links follows a power law $1/k^c$, so a few hubs collect most of the links.

**Difference from NetworkX:** The textbook model is directed, each page creates one link, and it mixes uniform choice (probability $p$) with preferential choice. Barabási–Albert, the model NetworkX implements (textbook reference [42]), is the pure preferential case ($p = 0$) on an undirected graph. Each new node attaches with `m` edges, and the probability of choosing a target is proportional to its total degree.

**Pseudocode** (`nx.barabasi_albert_graph(n, m, seed)`):

```text
BARABASI_ALBERT(n, m):                          # 1 ≤ m < n
    G ← star graph on nodes 0 .. m             # node 0 is the centre, m edges
    R ← list with each node repeated deg(node) times
    for s in m+1 .. n-1:                        # add the remaining nodes one at a time
        T ← empty set
        while |T| < m:                          # m distinct targets
            add a uniform random element of R to T   # Pr[pick v] ∝ deg(v)
        for t in T: add edge {s, t}
        append each t in T to R                 # each target gained 1 degree
        append s to R m times                   # new node has degree m
    return G
```

Sampling uniformly from `R`, where each node appears once per edge, is what makes the choice proportional to degree.

**In this simulator:** `m = avg_degree / 2` rounded half-up. The graph has exactly $m(n - m)$ edges, so the average degree is $2m(n - m)/n \approx 2m$. Every new node attaches to the existing connected graph, so the result is always connected. Early nodes get a head start and become the hubs that `topHub` reports.

---

## Setup and tests

```bash
pip install -r requirements.txt
pytest
```

`pytest.ini` at the repository root sets `pythonpath = .` and `testpaths = tests`. That lets a plain `pytest` import the `backend` package. Without it, run `python -m pytest` instead.

To see the graphs the tests build, run `pytest --draw-graphs`. See [Visualising test graphs](#visualising-test-graphs-pytest---draw-graphs).

---

## Quick start

```python
from backend.network_generator import generate_network, to_frontend_json

G = generate_network("scale_free", node_count=100, avg_degree=4, seed=42)

G.number_of_nodes()        # 100
G.graph["stats"]           # {"nodes": 100, "edges": 196, "avgDegree": 3.92, ...}
G.nodes[0]["state"]        # "vulnerable"

payload = to_frontend_json(G)   # response body for POST /api/network
```

For owner of Backend API, Service Resilience & Experiments; wire it to the API:

```python
@app.post("/api/network")
def network(body: dict):
    G = generate_network(
        body["networkType"],
        node_count=body["nodeCount"],
        avg_degree=body["avgDegree"],
        seed=body["seed"],
    )
    return to_frontend_json(G)
```

---

## Public API

### `generate_network(network_type, node_count=50, avg_degree=4, seed=None, **topology_params) -> nx.Graph`

Builds a network of the requested type.

| Argument | Type | Meaning |
| --- | --- | --- |
| `network_type` | `str` | `"random"`, `"small_world"` or `"scale_free"`. Case, hyphens and spaces don't matter, so `"Small-World"` and `" scale free "` also work. |
| `node_count` | `int` | Number of devices. Nodes are labelled `0 .. node_count - 1`. Allowed range: 2 to 5000. The frontend itself limits this to 5–500. |
| `avg_degree` | `int` or `float` | Target average connections per device, greater than 0 and at most `node_count - 1`. Each topology turns it into its own parameter (see below), so all three types can be compared at a similar average degree. |
| `seed` | `int >= 0` or `None` | Random seed. The same arguments and seed always give the same graph. `None` gives a different graph on every call. |
| `**topology_params` | keyword overrides | Optional settings for one topology, listed in the next table. A setting that doesn't belong to the chosen type raises `ValueError`. Passing `None` means "derive it from `avg_degree`". |

Per-topology overrides:

| Type | Keyword | Meaning | Default |
| --- | --- | --- | --- |
| `random` | `p` | Probability that any pair of nodes is connected, 0 to 1 | `avg_degree / (node_count - 1)`, capped at 1 |
| `small_world` | `k` | Number of ring neighbours per node. Must be even, at least 2 and less than `node_count`. | `avg_degree` rounded half-up to an even number, at least 2 |
| `small_world` | `rewire_prob` | Probability of rewiring each edge, 0 to 1 | `0.1` |
| `scale_free` | `m` | Edges each new node attaches with, from 1 to `node_count - 1` | `avg_degree / 2` rounded half-up, at least 1 |

An override wins over `avg_degree`. For example, `generate_network("scale_free", 50, avg_degree=10, m=1)` uses `m = 1`.

**Return value:** an undirected `nx.Graph` with no self-loops or multi-edges.

- Every node has the attribute `state = "vulnerable"`.
- `G.graph` holds what was used and measured:

| Key | Content |
| --- | --- |
| `G.graph["network_type"]` | Normalised type name, such as `"small_world"` |
| `G.graph["params"]` | The exact parameters passed to NetworkX, such as `{"k": 4, "rewire_prob": 0.1}` |
| `G.graph["seed"]` | The seed used |
| `G.graph["stats"]` | `network_stats(G)` at creation time. It isn't updated if the graph is changed later, so call `network_stats(G)` again after changes such as quarantine removing edges. |

**Errors:**

| Error | When |
| --- | --- |
| `ValueError` | Unknown network type, an override that doesn't belong to the type, or any value out of range. The message names the argument and the allowed range. |
| `TypeError` | A value of the wrong type: a non-string type name, a non-integer `node_count` / `seed` / `k` / `m` (including `bool` and `10.5`), or a non-numeric `avg_degree` / `p` / `rewire_prob` (including NaN). |

For editors and type checkers, `generate_network` has `typing.overload` signatures for each network type, so autocomplete shows only the keywords that type accepts.

### Shortcut functions

Each is the same as calling `generate_network` with that type:

```python
generate_random(node_count=50, avg_degree=4, seed=None, *, p=None)
generate_small_world(node_count=50, avg_degree=4, seed=None, *, k=None, rewire_prob=0.1)
generate_scale_free(node_count=50, avg_degree=4, seed=None, *, m=None)
```

### `network_stats(G) -> dict`

Returns basic statistics for any undirected graph, including graphs not made by this module and graphs changed after creation. The key names follow the frontend contract, so the dict can go straight back to the frontend.

| Key | Meaning |
| --- | --- |
| `nodes` | Number of nodes |
| `edges` | Number of edges |
| `avgDegree` | `2 * edges / nodes` |
| `density` | `edges / (nodes * (nodes - 1) / 2)` |
| `components` | Number of connected components |
| `largestComponent` | Number of nodes in the largest component |
| `maxDegree` | Highest degree |
| `topHub` | Id (as a string) of the node with the highest degree. The lowest id wins a tie. |

On an empty graph every count is 0 and `topHub` is `None`. On a graph with no edges, density is 0 and every node is its own component.

### `to_frontend_json(G) -> dict`

Turns a graph into the `POST /api/network` response body described in `frontend/README.md`:

```json
{
  "nodes": [{"id": "0", "degree": 36}, {"id": "1", "degree": 20}],
  "edges": [{"source": "0", "target": "1"}],
  "stats": {"nodes": 100, "edges": 196, "avgDegree": 3.92, "density": 0.0396,
            "components": 1, "largestComponent": 100, "maxDegree": 36, "topHub": "0"},
  "networkType": "scale_free",
  "params": {"m": 2},
  "seed": 42
}
```

- Node ids are integers inside NetworkX and strings in the JSON, because Cytoscape.js uses string ids. To find a node from a frontend id, use `int(id)`.
- Nodes are sorted by id. Each edge lists the smaller id as `source`, and edges are sorted. The same graph therefore always gives identical JSON, which keeps demos and tests repeatable.
- `networkType`, `params` and `seed` are `None` / `{}` for graphs not made by `generate_network`.
- The frontend only reads `nodes`, `edges` and `stats`. The other keys are extra information.

### Constants

| Name | Value |
| --- | --- |
| `RANDOM`, `SMALL_WORLD`, `SCALE_FREE` | `"random"`, `"small_world"`, `"scale_free"` |
| `NETWORK_TYPES` | Tuple of the three names above |
| `DEFAULT_NODE_COUNT`, `DEFAULT_AVG_DEGREE`, `DEFAULT_REWIRE_PROB` | `50`, `4`, `0.1` (same as the frontend defaults) |
| `MIN_NODES`, `MAX_NODES` | `2`, `5000` |
| `INITIAL_STATE` | `"vulnerable"` |

---

## How `avg_degree` maps to each topology

Team rule 6 asks for "similar average degrees when possible" when comparing networks. The frontend sends a single `avgDegree`, so each model converts it:

| `avg_degree` | random: actual average (n = 100, seed 42) | small_world: `k` (exact average) | scale_free: `m` (average about 2m) |
| --- | --- | --- | --- |
| 1 | 1.1 | 2 | 1 (1.98) |
| 2 | 1.8 | 2 | 1 (1.98) |
| 3 | 2.8 | 4 | 2 (3.92) |
| 4 | 3.5 | 4 | 2 (3.92) |
| 7 | 6.4 | 8 | 4 (7.68) |
| 20 | 19.7 | 20 | 10 (18.0) |

Things to know:

- **random:** the average degree is `avg_degree` *on average*, so one draw varies around it. At low degree the graph is often disconnected and has isolated devices. That's realistic, and the frontend handles it: an isolated Patient Zero spreads nothing.
- **small_world:** rewiring keeps the number of edges, so the average degree is exactly `k`. An odd `avg_degree` is rounded half-up to the next even number (3 becomes 4). For very small graphs `k` is capped at the largest even number below `node_count`. A small-world graph needs at least 3 nodes.
- **scale_free:** the first `m` nodes start with no links, so the average degree is `2m * (n - m) / n`, slightly below `2m` for small graphs. Hubs appear: the highest degree is usually several times the average. These graphs are always connected.
- **Rounding:** values are rounded half-up (2.5 becomes 3) on purpose. Python's built-in `round()` rounds 2.5 to 2 (banker's rounding), which would make odd degrees inconsistent.

---

## Design decisions

- **Decoupled:** no imports from other backend modules. Propagation, defenses and analysis get a plain `nx.Graph` and can rely only on NetworkX.
- **Integer node ids in Python, strings at the API edge:** the simulation and analysis code work with NetworkX ints. Only `to_frontend_json` converts them to strings.
- **Initial state on the graph:** every node starts as `"vulnerable"`, so propagation and defenses can read and update `G.nodes[n]["state"]` directly.
- **Reproducibility:** the seed is passed straight to the NetworkX generator. Combined with sorted JSON output, the same request always gives the same network for repeatable demos and experiments.
- **Validation up front:** every argument is checked before NetworkX is called, so mistakes give a clear message instead of a NetworkX error.
- **Wider size range than the UI:** the backend accepts 2 to 5000 nodes so experiments and tests can try other sizes.

---

## Tests (`tests/test_network_generator.py`)

There are 93 test cases (pytest parametrisations included), grouped as follows:

| Group | What is checked |
| --- | --- |
| Basic shape | Node counts 10/50/100/500 for every type, labels `0..n-1`, undirected, no self-loops or multi-edges, every node `"vulnerable"`, `G.graph` metadata present |
| Reproducibility | Same seed gives an identical graph and identical JSON. A different seed gives a different graph. |
| Average degree | Random graphs average within 5% of the target over 10 seeds. `k` and `m` mapping tables. The BA edge count is exactly `m * (n - m)`. Scale-free graphs have hubs. With `rewire_prob = 0` a small-world graph is a ring lattice. Scale-free and unrewired small-world graphs are connected. Small graphs cap `k`. |
| Overrides | `p = 0` and `p = 1` give empty and complete graphs. `k`, `rewire_prob` and `m` overrides are recorded in `params`. Overrides win over `avg_degree`. Shortcuts match `generate_network`. Alternative type spellings work. |
| Validation | Unknown types, overrides on the wrong type, out-of-range and wrong-type values for every argument |
| `network_stats` | Exact values on a hand-built graph, empty and edgeless graphs, a star graph's hub |
| `to_frontend_json` | Keys and types, string ids, every edge refers to real nodes, degrees match edges, numeric sort order, JSON serialisable, plain graphs not made by the module |

### Visualising test graphs (`pytest --draw-graphs`)

```bash
pytest --draw-graphs
```

With this opt-in flag, the run draws every graph the tests produce. It writes them to a single scrollable HTML page and opens that page in the default browser. The page path is also printed at the end of the run: `.pytest_cache/d/graph_report/index.html`, which git ignores.

- Each test that built at least one graph gets a section headed with its full test ID, e.g. `test_node_count_and_labels[10-random]`. If a test built more than one graph, they appear side by side, numbered `#1`, `#2`, …
- Each graph's caption shows the network type (or "hand-built graph"), node and edge counts, topology parameters and seed.
- Tests that only check for raised errors never get a graph back, so they don't appear. Out of 93 tests, 64 produce graphs (90 graphs in total).
- Graphs with 30 nodes or fewer show node labels.

How it works: `tests/conftest.py` contains an autouse fixture. During each test it wraps `network_stats`, both in `backend.network_generator` and in the test module that imported it. Every graph generated by `generate_network`, passed to `to_frontend_json` or given to `network_stats` directly goes through that function, so it gets recorded with no changes to the test file. Without the flag the fixture does nothing and the tests run as usual.

Notes:

- It needs `matplotlib`, which is listed in `requirements.txt` and is imported only when the flag is set. The backend module itself still depends only on NetworkX.
- Node positions come from `nx.forceatlas2_layout`, which needs only numpy. `spring_layout` would need scipy for graphs with 500 or more nodes.
- Expect the run to take about 30 seconds instead of under 1. Most of that time goes on laying out the 500-node graphs.
