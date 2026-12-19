import itertools

import networkx as nx
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.algorithms import (
    CycleError,
    Graph,
    Tracer,
    UncoverableError,
    bfs,
    blocking_pairs,
    dfs,
    dijkstra,
    edmonds_karp,
    exact_set_cover,
    find_cycle,
    gale_shapley,
    greedy_set_cover,
    kahn_topological_sort,
    learning_path,
    max_bipartite_matching,
    path_to,
)

edge_lists = st.lists(
    st.tuples(st.integers(0, 9), st.integers(0, 9), st.integers(0, 20)),
    max_size=35,
)


# --------------------------------------------------------------- traversal
def test_bfs_and_dfs_orders():
    g = Graph.from_edges([("A", "B"), ("A", "C"), ("B", "D"), ("C", "D"), ("D", "E")])
    order, parent = bfs(g, "A")
    assert order == ["A", "B", "C", "D", "E"]
    assert parent["E"] == "D"
    order, parent = dfs(g, "A")
    assert order[0] == "A" and set(order) == {"A", "B", "C", "D", "E"}
    for v in order[1:]:
        assert parent[v] in g.neighbors(v)


def test_traversal_disconnected_and_missing_source():
    g = Graph.from_edges([(1, 2)], vertices=[3])
    assert bfs(g, 3)[0] == [3]
    assert bfs(g, 99) == ([], {})


@settings(max_examples=100)
@given(edge_lists)
def test_bfs_levels_match_networkx(edges):
    g = Graph.from_edges([(u, v) for u, v, _ in edges if u != v], vertices=[0])
    ref = nx.Graph()
    ref.add_node(0)
    ref.add_edges_from((u, v) for u, v, _ in edges if u != v)
    order, parent = bfs(g, 0)
    assert set(order) == nx.node_connected_component(ref, 0)
    depth = nx.single_source_shortest_path_length(ref, 0)
    for v in order:
        assert len(path_to(parent, v)) - 1 == depth[v]


# ---------------------------------------------------------------- dijkstra
@settings(max_examples=150)
@given(edge_lists, st.lists(st.integers(0, 9), min_size=1, max_size=3))
def test_dijkstra_matches_networkx_multi_source(edges, sources):
    g = Graph.from_edges(edges, vertices=range(10))
    ref = nx.Graph()
    ref.add_nodes_from(range(10))
    for u, v, w in edges:
        # Graph keeps the last weight for a repeated edge; mirror that
        ref.add_edge(u, v, weight=w)
    dist, parent = dijkstra(g, sources)
    expected = nx.multi_source_dijkstra_path_length(ref, set(sources))
    assert dist == pytest.approx(expected)
    for v in dist:
        path = path_to(parent, v)
        assert path[0] in sources and path[-1] == v


def test_dijkstra_unreachable_and_cap():
    g = Graph.from_edges([("a", "b", 1), ("b", "c", 5)], vertices=["z"])
    dist, _ = dijkstra(g, "a")
    assert dist == {"a": 0, "b": 1, "c": 6}
    capped, _ = dijkstra(g, "a", max_distance=2)
    assert capped == {"a": 0, "b": 1}


def test_negative_weights_rejected():
    with pytest.raises(ValueError):
        Graph().add_edge(1, 2, -1)


# ------------------------------------------------------- topological sort
def test_topological_sort_and_learning_path():
    g = Graph.from_edges([("python", "django"), ("django", "drf"), ("sql", "django")], directed=True)
    order = kahn_topological_sort(g)
    for u, v, _ in g.edges():
        assert order.index(u) < order.index(v)
    assert learning_path(g, ["drf"], known=["python"]) in (["sql", "django", "drf"],)


def test_topological_sort_detects_cycle():
    g = Graph.from_edges([(1, 2), (2, 3), (3, 1), (0, 1)], directed=True)
    with pytest.raises(CycleError) as err:
        kahn_topological_sort(g)
    cycle = err.value.cycle
    assert cycle[0] == cycle[-1]
    for a, b in itertools.pairwise(cycle):
        assert b in g.neighbors(a)


@settings(max_examples=150)
@given(st.lists(st.tuples(st.integers(0, 8), st.integers(0, 8)), max_size=25))
def test_topological_sort_matches_networkx_acyclicity(edges):
    g = Graph.from_edges(edges, directed=True, vertices=range(9))
    ref = nx.DiGraph(edges)
    ref.add_nodes_from(range(9))
    if nx.is_directed_acyclic_graph(ref):
        order = kahn_topological_sort(g)
        pos = {v: i for i, v in enumerate(order)}
        assert all(pos[u] < pos[v] for u, v in edges)
        assert find_cycle(g) is None
    else:
        with pytest.raises(CycleError):
            kahn_topological_sort(g)
        assert find_cycle(g) is not None


# ----------------------------------------------------------- gale-shapley
def test_gale_shapley_classic_instance():
    men = {"A": ["X", "Y", "Z"], "B": ["Y", "X", "Z"], "C": ["X", "Y", "Z"]}
    women = {"X": ["B", "A", "C"], "Y": ["A", "B", "C"], "Z": ["A", "B", "C"]}
    matching = gale_shapley(men, women)
    assert blocking_pairs(men, women, matching) == []
    assert matching == {"X": ["A"], "Y": ["B"], "Z": ["C"]}


@st.composite
def market(draw):
    candidates = [f"c{i}" for i in range(draw(st.integers(1, 7)))]
    vacancies = [f"v{i}" for i in range(draw(st.integers(1, 4)))]
    cprefs = {c: draw(st.permutations(vacancies)) for c in candidates}
    vprefs = {v: draw(st.permutations(candidates)) for v in vacancies}
    # randomly drop some acceptable pairs
    cprefs = {c: [v for v in p if draw(st.booleans()) or True] for c, p in cprefs.items()}
    caps = {v: draw(st.integers(1, 3)) for v in vacancies}
    return cprefs, vprefs, caps


@settings(max_examples=200)
@given(market())
def test_gale_shapley_is_stable_and_respects_capacity(data):
    cprefs, vprefs, caps = data
    matching = gale_shapley(cprefs, vprefs, receiver_capacity=caps)
    assert all(len(ps) <= caps[v] for v, ps in matching.items())
    matched = [p for ps in matching.values() for p in ps]
    assert len(matched) == len(set(matched))
    assert blocking_pairs(cprefs, vprefs, matching, receiver_capacity=caps) == []


@settings(max_examples=150)
@given(market())
def test_gale_shapley_vacancies_proposing(data):
    cprefs, vprefs, caps = data
    matching = gale_shapley(vprefs, cprefs, proposer_capacity=caps)
    # convert {candidate: [vacancy]} to {vacancy: [candidates]} and check stability
    by_vacancy = {v: [] for v in vprefs}
    for c, vs in matching.items():
        for v in vs:
            by_vacancy[v].append(c)
    assert blocking_pairs(cprefs, vprefs, by_vacancy, receiver_capacity=caps) == []


def test_gale_shapley_unequal_lists():
    cprefs = {"c1": ["v1"], "c2": ["v1", "v2"]}
    vprefs = {"v1": ["c2"], "v2": ["c1", "c2"]}
    matching = gale_shapley(cprefs, vprefs)
    assert matching == {"v1": ["c2"], "v2": []}
    assert blocking_pairs(cprefs, vprefs, matching) == []


# ----------------------------------------------------------- edmonds-karp
@settings(max_examples=150)
@given(st.lists(st.tuples(st.integers(0, 6), st.integers(0, 6), st.integers(1, 9)), max_size=25))
def test_edmonds_karp_matches_networkx(edges):
    capacity = {}
    ref = nx.DiGraph()
    ref.add_nodes_from(range(7))
    for u, v, c in edges:
        if u == v:
            continue
        capacity.setdefault(u, {})[v] = c
        ref.add_edge(u, v, capacity=c)
    value, flow = edmonds_karp(capacity, 0, 6)
    assert value == nx.maximum_flow_value(ref, 0, 6)
    for u, nbrs in flow.items():
        for v, f in nbrs.items():
            assert 0 <= f <= capacity[u][v]


def test_bipartite_matching_with_capacities():
    edges = [("c1", "v1"), ("c2", "v1"), ("c3", "v1"), ("c3", "v2")]
    size, pairs = max_bipartite_matching(edges, right_capacity={"v1": 2})
    assert size == 3
    assert len({c for c, _ in pairs}) == 3


def test_bipartite_matching_no_edges():
    assert max_bipartite_matching([]) == (0, [])


def test_flow_trace_has_paths():
    tracer = Tracer()
    max_bipartite_matching([("a", "x"), ("b", "x"), ("b", "y")], tracer=tracer)
    assert tracer.counters["augmentations"] == 2


# --------------------------------------------------------------- set cover
def brute_min_cover(universe, sets):
    names = list(sets)
    for k in range(0, len(names) + 1):
        for combo in itertools.combinations(names, k):
            if universe <= set().union(*(sets[n] for n in combo)):
                return k
    return None


@settings(max_examples=150)
@given(st.lists(st.sets(st.integers(0, 6), max_size=4), min_size=1, max_size=7))
def test_set_cover_exact_is_minimum_and_greedy_is_valid(subsets):
    sets = {f"s{i}": set(s) for i, s in enumerate(subsets)}
    universe = set().union(*sets.values())
    exact = exact_set_cover(universe, sets)
    assert universe <= set().union(*(sets[n] for n in exact)) if exact else not universe
    assert len(exact) == brute_min_cover(universe, sets)
    greedy = greedy_set_cover(universe, sets)
    assert universe <= set().union(*(sets[n] for n in greedy)) if greedy else not universe
    assert len(greedy) >= len(exact)


def test_set_cover_uncoverable():
    with pytest.raises(UncoverableError):
        greedy_set_cover({1, 2, 3}, {"a": {1}, "b": {2}})
    with pytest.raises(UncoverableError):
        exact_set_cover({1, 2, 3}, {"a": {1}, "b": {2}})
