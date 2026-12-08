"""Opt-in graph visualisation: `pytest --draw-graphs` collects every graph a test
builds or computes stats for, then opens one scrollable HTML page with each
graph labelled by the test that produced it."""

import base64
import html
import io
import webbrowser

import networkx as nx
import pytest

import backend.network_generator as ng


_recorded: list[tuple[str, list[nx.Graph]]] = []


def pytest_addoption(parser):
    parser.addoption(
        "--draw-graphs",
        action="store_true",
        help="draw every graph a test produces into one HTML page and open it",
    )


@pytest.fixture(autouse=True)
def _record_graphs(request, monkeypatch):
    if not request.config.getoption("--draw-graphs"):
        yield
        return

    graphs: list[nx.Graph] = []
    original = ng.network_stats

    def recording_stats(G):
        if not any(G is seen for seen in graphs):
            graphs.append(G)
        return original(G)

    # generate_network and to_frontend_json look network_stats up in the backend
    # module; tests that imported it by name look it up in their own module.
    monkeypatch.setattr(ng, "network_stats", recording_stats)
    if getattr(request.module, "network_stats", None) is original:
        monkeypatch.setattr(request.module, "network_stats", recording_stats)

    yield

    if graphs:
        _recorded.append((request.node.nodeid, graphs))


def pytest_terminal_summary(terminalreporter, config):
    if not config.getoption("--draw-graphs") or not _recorded:
        return

    path = config.cache.mkdir("graph_report") / "index.html"
    path.write_text(_build_page(_recorded), encoding="utf-8")
    count = sum(len(graphs) for _, graphs in _recorded)
    terminalreporter.write_line(f"Drew {count} graphs from {len(_recorded)} tests: {path}")
    webbrowser.open(path.as_uri())


def _build_page(recorded):
    sections = []
    for nodeid, graphs in recorded:
        figures = "".join(
            f'<figure><img src="data:image/png;base64,{_draw(G)}">'
            f"<figcaption>#{i} &middot; {html.escape(_caption(G))}</figcaption></figure>"
            for i, G in enumerate(graphs, 1)
        )
        sections.append(f"<section><h2>{html.escape(nodeid)}</h2>{figures}</section>")

    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Test graphs</title><style>"
        "body{font-family:sans-serif;margin:24px;background:#fafafa}"
        "section{background:#fff;border:1px solid #ddd;border-radius:6px;padding:12px;margin-bottom:16px}"
        "h2{font-size:15px;font-family:monospace;margin:0 0 8px}"
        "figure{display:inline-block;margin:0 12px 8px 0;text-align:center}"
        "figcaption{font-size:12px;color:#555}"
        "</style></head><body><h1>Graphs produced by tests</h1>"
        + "".join(sections)
        + "</body></html>"
    )


def _caption(G):
    kind = G.graph.get("network_type", "hand-built graph")
    params = G.graph.get("params")
    seed = G.graph.get("seed")
    parts = [kind, f"{G.number_of_nodes()} nodes", f"{G.number_of_edges()} edges"]
    if params:
        parts.append(", ".join(f"{k}={v:.3g}" for k, v in params.items()))
    if seed is not None:
        parts.append(f"seed={seed}")
    return " | ".join(parts)


def _draw(G):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    small = G.number_of_nodes() <= 30
    fig, ax = plt.subplots(figsize=(4, 4))
    nx.draw(
        G,
        nx.forceatlas2_layout(G, seed=0),  # spring_layout needs scipy at 500+ nodes
        ax=ax,
        node_size=150 if small else 12,
        width=0.6 if small else 0.2,
        with_labels=small,
        font_size=7,
    )
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=80)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")
