# Algorithms

Every algorithm lives in `backend/app/algorithms`, is written without library help, exposes `PSEUDOCODE` for the lab and accepts a `tracer`. Tests compare each one with a brute force version or NetworkX on thousands of random inputs (Hypothesis).

| Algorithm | Chapter | File | Used in the system | Time | Tests |
|---|---|---|---|---|---|
| Aho-Corasick | 6 | `aho_corasick.py` | Skill extraction | O(m) build, O(n + z) search | naive search, classic he/she/hers case |
| KMP | 6 | `kmp.py` | Benchmark baseline | O(n + m) | regex reference |
| Rabin-Karp | 6 | `rabin_karp.py` | Baseline; CV fingerprints | O(n + m) expected | naive search, tiny modulus |
| Edit distance | DP | `edit_distance.py` | Typo correction (banded version) | O(ab) | brute force recursion |
| Suffix array, LCP | 6 | `suffix_array.py` | Duplicate CV passage | O(n log² n), LCP O(n) | naive sorted suffixes, brute LCS |
| Union find | 2 | `union_find.py` | Skill aliases; duplicate groups | O(α(n)) amortized | naive components |
| Hash tables | 2 | `hash_table.py` | Skill index, record lookup | O(1) average | behaves like `dict` under random operations |
| Binary heap, top k | 2 | `binary_heap.py` | Top k ranking; Dijkstra queue | O(n log k) | `sorted` reference |
| Merge sort (indirect) | 3 | `merge_sort.py` | Full ranking; suffix array | O(n log n), stable | `sorted`, stability check |
| BFS, DFS | 4 | `traversal.py` | Edmonds-Karp paths; lab | O(V + E) | NetworkX levels |
| Dijkstra | 4 | `dijkstra.py` | Skill gap distance | O((V + E) log V) | NetworkX multi source |
| Topological sort | 4 | `topological_sort.py` | Learning paths; taxonomy check | O(V + E) | NetworkX acyclicity |
| Gale-Shapley | 1 | `gale_shapley.py` | Lab scenario | O(nm) | no blocking pairs, capacities |
| Edmonds-Karp | 4 | `edmonds_karp.py` | Lab scenario | O(VE²) | NetworkX maximum flow |
| Set cover | 5 | `set_cover.py` | Lab scenario (team formation) | O(2^c · s) exact, greedy polynomial | brute force minimum |

## Notes on specific choices

**Aho-Corasick word boundaries.** The automaton finds substrings, so "go" would match inside "going". The extractor discards matches next to letters or digits and skips one letter skill names (C, R), which still match through longer aliases such as "c programming".

**Banded edit distance.** Only cells within `limit` of the diagonal can stay within the limit, so the correction step costs O(limit · length) per comparison and returns early once every cell in a row exceeds the limit. Candidates are also filtered by length and first letter before any comparison.

**Multiple source Dijkstra.** Starting the search from all of the candidate's skills at once gives, for every required skill, the distance to the nearest skill the candidate already has, in a single run. Results are cached per skill set.

**Indirect merge sort.** `argsort` moves only an integer index array, so large candidate records never move. Ties keep their input order, which makes rankings deterministic.

**Gale-Shapley with capacities.** Either side may have capacities as long as the other side has capacity 1 (the hospitals and residents setting). `blocking_pairs` verifies stability and is used in tests and in the scenario page.

**Edmonds-Karp with antiparallel edges.** The implementation tracks net flow per vertex pair, so an edge u→v and an edge v→u with their own capacities are handled correctly (a case the property tests found).

**Set cover pruning.** Before exact search, candidates whose relevant skills are a subset of another candidate's are dropped. This never changes the optimum and shrinks the search space.

## Lab only algorithms

Gale-Shapley, Edmonds-Karp and set cover run under `/api/lab` only. See the decision boundary in the proposal and in `architecture.md`.
