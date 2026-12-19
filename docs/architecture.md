# Architecture

## Components

```
React frontend (Vite)               FastAPI backend                          Storage
---------------------               ---------------                          -------
Job seeker area      --HTTP-->      api/auth, api/seeker                     SQLite or PostgreSQL
Company area         --HTTP-->      api/company                              (users, companies, candidates,
Admin area and lab   --HTTP-->      api/admin, api/lab                        jobs, applications, requests,
                                    security.py   tokens, roles, owners       notes, notifications, audit)
                                    services/     catalog, extraction,
                                                  matching, workflow,        skills.json plus the
                                                  duplicates, seeding        taxonomy edit log
                                    lab/, benchmarks/, algorithms/
```

The database is the source of truth. At startup the backend loads every candidate with a CV and every job into an in-memory `MatchingEngine`, and every change updates both (`services/catalog.py`).

## Roles

Three roles share one account table: job seeker, company and admin (see `roles.md`). `security.py` provides `require_role` dependencies, so each router admits one role, and every handler checks that the record it touches belongs to the caller. Records owned by someone else answer 404. Lab and benchmark routes are admin only.

Visibility rules live in `services/workflow.py`:

* `visible_job_ids`: open jobs of verified, active companies. Seekers rank only these.
* `suggestion_pool`: seekers with Open to offers on, a CV, an active account, and no application to the job.
* `refresh_lifecycle`: closes jobs past their closing date and expires contact requests older than 14 days. It runs at the start of requests that list jobs or requests, so no scheduler is needed.

## Request flow: ranking applicants for a job

1. `GET /api/company/jobs/{id}/applicants`
2. The handler checks that the job belongs to the signed in company.
3. Each application becomes a candidate record built from its CV snapshot, so a seeker who uploads a new CV later does not change a ranking the company already sees.
4. Each record is scored (`services/matching.py`):
   * **Sem**: embedding cosine similarity, or TF-IDF when embeddings are off
   * **Key**: TF-IDF cosine similarity of the full texts
   * **Cov**: share of required skills the candidate has
   * **Gap**: multiple source Dijkstra from the candidate's skills; each missing skill contributes its distance, capped and scaled
   * **Exp**: years of experience against the requirement
5. The score is `w1*Sem + w2*Key + w3*Cov + w4*(1 - Gap) + w5*Exp`, with weights from `.env`.
6. A binary heap of size k keeps the best applicants (O(n log k)). With `all=true`, an indirect merge sort orders the full list (O(n log n)).

The seeker side uses the same score in the other direction: `rank_vacancies` takes the seeker's skills, collects jobs that share a skill through the hash index, keeps only visible jobs, and returns the top k. Suggested candidates use `rank_candidates` with the pool limited to `suggestion_pool`.

## Skill extraction flow

1. Aho-Corasick scans the lowercase text once against every skill name and alias.
2. Matches inside longer words are dropped (word boundary check). Overlapping matches keep the longest term, so "Spring Boot" wins over "Spring".
3. Remaining words of six or more letters are compared with dictionary terms using a banded edit distance. A distance of 1 (2 for long words) counts as a typo.
4. Each term resolves to a canonical skill id through the union find alias groups built from `skills.json`.
5. Years of experience come from patterns such as "5+ years".

## Simulation Lab design

Every algorithm accepts a `tracer` argument (`algorithms/tracing.py`).

* The application passes `NULL_TRACER`, so tracing costs one method call.
* Benchmarks pass a counting tracer that records counters only.
* The lab passes a recording tracer. Each `tracer.emit` call stores a message, the pseudocode line and a snapshot of the state. Snapshots are built by a function that is only called when events are recorded.

The lab registry (`lab/registry.py`) validates user input, runs the algorithm and turns each snapshot into display panels (graph, grid, text, list, key and value). The frontend renders panels generically, so it needs no code specific to each algorithm. Because the lab runs the same functions as the application, what the user sees is what the system does.

Helpers that emit their own events (the heap inside Dijkstra, the merge sort inside the suffix array) receive a `CountingView` of the tracer: their operations are counted but their snapshots do not mix into the parent's trace.

## Match walkthroughs

The algorithm pages of the Lab run one algorithm at a time on input typed into a box. The match walkthrough (`lab/walkthrough.py`) runs the real pipeline for one seeker, one job or one duplicate group, with a recording tracer on every stage:

| Walkthrough | Stages |
|---|---|
| Job seeker | Read the CV (Aho-Corasick, edit distance, union find) → find jobs that share a skill (hash index) → skill gap (Dijkstra) → score every job → top k (binary heap) → learning path (topological sort) |
| Company | Read the job post → skill gap of one applicant → score every applicant from the CV snapshots → top k → learning path → suggested candidates (hash index, opt in filter) |
| Duplicate CVs | Rolling hash fingerprints → longest shared passage (suffix array and LCP) → groups (union find) |

Each stage calls the same functions the application calls, so the walkthrough's final list equals the seeker's My matches or the company's Applicants tab; the tests check this. Large structures are trimmed for display: the Dijkstra stage draws only the vertices on paths to the missing skills, and steps that change nothing visible are skipped.

Two comparisons come with the seeker and company walkthroughs: the ranking again without the skill gap feature (which items enter or leave the top k), and the operation count of the heap top k against a full merge sort on the same scores.

The taxonomy editor uses the same idea for prerequisites: `cycle_check` traces the three colour DFS that decides whether a new edge closes a cycle.

## Decision boundary

Gale-Shapley, Edmonds-Karp and set cover are exposed only under `/api/lab`, which only admins reach. The scenario endpoints return a note stating that no candidate is assigned, and no seeker or company page calls them.

## Design decisions

| Decision | Reason |
|---|---|
| In-memory engine loaded from the database | Course scale data fits in memory; ranking needs no SQL round trips |
| Custom hash table for the indexes | The course requires our own implementation; the benchmark measures the cost against `dict` |
| TF-IDF implemented in the project | Keeps the keyword baseline transparent and dependency free |
| Embeddings optional | The model is large; the system works fully without it and reports which backend is active |
| Snapshot traces with a cap | Simple backward stepping; the cap (`TRACE_LIMIT`) and small input limits keep responses small |
| Deterministic FNV-1a hashing | Python's string hash changes per process, which would make lab runs and benchmarks irreproducible |
| `create_all` for the schema | Enough for a course project; add Alembic migrations before any production use |
| Signed tokens (JWT) with a short life | Stateless sign in; the role inside the token is checked again against the database on every request |
| Anonymous ids from an HMAC | Stable per company and impossible to reverse without the server key, so two companies cannot link one seeker |
| CV snapshot on each application | A company reviews exactly what the seeker sent |
| Taxonomy edits as a change log | `skills.json` stays the reviewed base; each edit is validated by rebuilding the whole taxonomy (alias groups must stay disjoint, prerequisites acyclic) |
| Lazy expiry of jobs and requests | No scheduler process to run or monitor |
