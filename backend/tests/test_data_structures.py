import random

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.algorithms import (
    BinaryHeap,
    ChainedHashTable,
    LinearProbingHashTable,
    UnionFind,
    argsort,
    merge_sort,
    top_k,
)
from app.algorithms.hash_table import stable_hash

# ------------------------------------------------------------------ hash tables
TABLES = [ChainedHashTable, LinearProbingHashTable]


@pytest.mark.parametrize("cls", TABLES)
def test_hash_table_basic_operations(cls):
    t = cls(capacity=4)
    for i in range(100):
        t.put(f"k{i}", i)
    assert len(t) == 100
    assert all(t.get(f"k{i}") == i for i in range(100))
    t.put("k5", 500)
    assert t.get("k5") == 500 and len(t) == 100
    assert t.delete("k5") and not t.delete("k5")
    assert "k5" not in t and t.get("k5", "missing") == "missing"
    assert len(t) == 99


@pytest.mark.parametrize("cls", TABLES)
def test_hash_table_forced_collisions(cls):
    # integer keys that are equal modulo the capacity all collide at first
    t = cls(capacity=8, max_load=0.9 if cls is ChainedHashTable else 0.6)
    keys = [8 * i for i in range(5)]
    for k in keys:
        t.put(k, str(k))
    assert sorted(k for k, _ in t.items()) == keys


def test_linear_probing_delete_keeps_probe_chain():
    t = LinearProbingHashTable(capacity=16, max_load=0.9)
    # three keys in one cluster starting at slot 0
    for k in (0, 16, 32):
        t.put(k, k)
    t.delete(16)  # leaves a tombstone in the middle of the cluster
    assert t.get(32) == 32
    t.put(48, 48)  # reuses the tombstone
    assert t.get(48) == 48 and t.get(32) == 32 and len(t) == 3


@pytest.mark.parametrize("cls", TABLES)
@settings(max_examples=60)
@given(ops=st.lists(st.tuples(st.sampled_from(["put", "del"]), st.integers(0, 30), st.integers()), max_size=120))
def test_hash_table_behaves_like_dict(cls, ops):
    t, ref = cls(capacity=2), {}
    for op, k, v in ops:
        if op == "put":
            t.put(k, v)
            ref[k] = v
        else:
            assert t.delete(k) == (k in ref)
            ref.pop(k, None)
    assert dict(t.items()) == ref
    assert len(t) == len(ref)


def test_stable_hash_is_deterministic():
    assert stable_hash("python") == stable_hash("python")
    assert stable_hash(("a", 1)) == stable_hash(("a", 1))


# --------------------------------------------------------------------- heaps
@settings(max_examples=150)
@given(st.lists(st.integers(-50, 50), max_size=60))
def test_heap_pops_in_order(values):
    h = BinaryHeap(values)
    assert [h.pop() for _ in range(len(values))] == sorted(values)
    hmax = BinaryHeap(key=lambda x: x, max_heap=True)
    for v in values:
        hmax.push(v)
    assert [hmax.pop() for _ in range(len(values))] == sorted(values, reverse=True)


def test_heap_empty_raises():
    with pytest.raises(IndexError):
        BinaryHeap().pop()


@settings(max_examples=150)
@given(st.lists(st.integers(0, 20), max_size=50), st.integers(0, 60))
def test_top_k_matches_sorted(values, k):
    assert top_k(values, k) == sorted(values, reverse=True)[:k]


def test_top_k_duplicate_scores_and_edge_cases():
    assert top_k([5, 5, 5], 2) == [5, 5]
    assert top_k([1, 2], 0) == []
    assert top_k([1, 2], 10) == [2, 1]


# --------------------------------------------------------------- merge sort
@settings(max_examples=150)
@given(st.lists(st.integers(-20, 20), max_size=80))
def test_merge_sort_matches_sorted(values):
    assert merge_sort(values) == sorted(values)
    assert merge_sort(values, reverse=True) == sorted(values, reverse=True)


def test_merge_sort_is_stable():
    records = [("b", 2), ("a", 1), ("c", 2), ("d", 1), ("e", 2)]
    assert merge_sort(records, key=lambda r: r[1]) == sorted(records, key=lambda r: r[1])
    # descending must keep the original order of ties as well
    assert merge_sort(records, key=lambda r: r[1], reverse=True) == sorted(records, key=lambda r: r[1], reverse=True)


def test_argsort_is_indirect():
    scores = [0.3, 0.9, 0.1]
    assert argsort(scores, reverse=True) == [1, 0, 2]
    assert scores == [0.3, 0.9, 0.1]  # input untouched


def test_merge_sort_sorted_and_reverse_inputs():
    data = list(range(200))
    assert merge_sort(data) == data
    assert merge_sort(data[::-1]) == data


# ---------------------------------------------------------------- union find
def test_union_find_groups_aliases():
    uf = UnionFind()
    uf.union("postgres", "postgresql")
    uf.union("psql", "postgres")
    uf.union("js", "javascript")
    assert uf.find("psql") == uf.find("postgresql")
    assert uf.find("js") != uf.find("psql")
    assert sorted(len(g) for g in uf.groups().values()) == [2, 3]


def test_union_find_long_chain_compresses():
    uf = UnionFind(range(1000))
    for i in range(999):
        uf.union(i, i + 1)
    root = uf.find(0)
    assert all(uf.find(i) == root for i in range(1000))
    assert max(uf.rank.values()) <= 10  # union by rank keeps trees shallow


@settings(max_examples=100)
@given(st.lists(st.tuples(st.integers(0, 15), st.integers(0, 15)), max_size=40))
def test_union_find_matches_naive_components(pairs):
    uf = UnionFind(range(16))
    comp = {i: {i} for i in range(16)}
    for a, b in pairs:
        uf.union(a, b)
        if comp[a] is not comp[b]:
            merged = comp[a] | comp[b]
            for x in merged:
                comp[x] = merged
    for a in range(16):
        for b in range(16):
            assert (uf.find(a) == uf.find(b)) == (b in comp[a])


def test_random_large_heap_and_sort_agree():
    rng = random.Random(7)
    values = [rng.random() for _ in range(2000)]
    assert merge_sort(values, reverse=True)[:25] == top_k(values, 25)
