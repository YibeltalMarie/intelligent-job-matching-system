"""Course algorithms, implemented from scratch.

Every module exposes a ``PSEUDOCODE`` list (shown in the Simulation Lab) and
accepts an optional ``tracer`` argument (see ``tracing.py``).
"""

from .aho_corasick import AhoCorasick, Match
from .binary_heap import BinaryHeap, top_k
from .dijkstra import dijkstra, path_to
from .edit_distance import bounded_edit_distance, edit_distance, edit_distance_with_trace
from .edmonds_karp import edmonds_karp, max_bipartite_matching
from .gale_shapley import blocking_pairs, gale_shapley
from .graph import Graph
from .hash_table import ChainedHashTable, LinearProbingHashTable
from .kmp import kmp_search, prefix_function
from .merge_sort import argsort, merge_sort
from .rabin_karp import fingerprints, jaccard, rabin_karp_search
from .set_cover import UncoverableError, exact_set_cover, greedy_set_cover
from .suffix_array import lcp_array, longest_common_substring, suffix_array
from .topological_sort import CycleError, find_cycle, kahn_topological_sort, learning_path
from .tracing import NULL_TRACER, Tracer
from .traversal import bfs, connected_components, dfs
from .union_find import UnionFind

__all__ = [
    "NULL_TRACER",
    "AhoCorasick",
    "BinaryHeap",
    "ChainedHashTable",
    "CycleError",
    "Graph",
    "LinearProbingHashTable",
    "Match",
    "Tracer",
    "UncoverableError",
    "UnionFind",
    "argsort",
    "bfs",
    "blocking_pairs",
    "bounded_edit_distance",
    "connected_components",
    "dfs",
    "dijkstra",
    "edit_distance",
    "edit_distance_with_trace",
    "edmonds_karp",
    "exact_set_cover",
    "find_cycle",
    "fingerprints",
    "gale_shapley",
    "greedy_set_cover",
    "jaccard",
    "kahn_topological_sort",
    "kmp_search",
    "lcp_array",
    "learning_path",
    "longest_common_substring",
    "max_bipartite_matching",
    "merge_sort",
    "path_to",
    "prefix_function",
    "rabin_karp_search",
    "suffix_array",
    "top_k",
]
