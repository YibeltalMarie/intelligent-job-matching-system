# Intelligent Job Matching and Candidate Ranking System

Course project for **SWEG5012 Advanced Algorithms and Problem Solving**.

Job seekers upload a CV and see the open jobs that fit them best. Companies post jobs and get their applicants ranked, plus suggested candidates who chose to be found. Every score is explained: matched skills, missing skills, the distance to each missing skill and a learning path. An admin area holds an **Algorithm Simulation Lab**: an algorithm map, a **match walkthrough** that replays the real pipeline behind one seeker's top k jobs, one job's ranked applicants or one group of copied CVs, step players for every algorithm on its own, and **benchmarks** that compare measured performance with theoretical complexity.

All course algorithms are implemented from scratch in `backend/app/algorithms` and tested against reference implementations.

## Roles

| Role | Can do | Cannot see |
|---|---|---|
| Job seeker | Upload a CV, fix its skills, see top k matched jobs, apply, withdraw, answer contact requests | Other seekers, applicant counts, rankings |
| Company | Post jobs, rank applicants, move statuses, keep private notes, contact suggested candidates | Other companies' data, seekers who neither applied nor opted in |
| Admin | Verify companies, suspend accounts, read all data, check duplicate CVs, edit the skill taxonomy, run the lab | Company notes |

Details, status flows and security rules: `docs/roles.md`.

## Algorithms in the system

| Area | Algorithms |
|---|---|
| Skill extraction from CVs and job posts | Aho-Corasick, edit distance, union find, hash table |
| Candidate pool and indexes | Hash table (separate chaining, linear probing) |
| Score | TF-IDF, Dijkstra for the skill gap |
| Ranking (both directions) | Binary heap top k, indirect merge sort |
| Learning paths | Topological sort, DFS cycle detection |
| Duplicate CVs | Rabin-Karp fingerprints, suffix array with LCP, union find |
| Scenario analyses (lab only) | Gale-Shapley, Edmonds-Karp (BFS), set cover (exact and greedy) |
| Simulation Lab | Algorithm map; match walkthroughs for seekers, companies and duplicate CVs; 15 algorithms with your own input |
| Benchmarks | 8 experiments: time and operation counts against input size |

The application only ranks and recommends. It never assigns candidates or makes hiring decisions; the matching algorithms run only inside the lab.

## Tech stack

Python 3.11 or newer (3.12 recommended), FastAPI, SQLAlchemy (SQLite or PostgreSQL), bcrypt and JWT for sign in, React 18 with TypeScript and Vite, Recharts. Optional: Sentence-BERT embeddings through `sentence-transformers`.

## Project layout

```
backend/
  app/
    algorithms/     course algorithms, each with tracing hooks and pseudocode
    api/            auth, seeker, company, admin, lab endpoints
    services/       taxonomy, extraction, matching, workflow rules, duplicates, seeding
    lab/            Simulation Lab registry, layouts and match walkthroughs
    benchmarks/     performance experiments
    security.py     passwords, tokens, role and owner checks
    data/skills.json  skill taxonomy (aliases, related skills, prerequisites)
  scripts/          seed_data, run_benchmarks, evaluate
  tests/            unit, property based and API tests
frontend/
  src/pages/        auth, seeker, company and admin pages
  src/components/   design system components (match the Figma library)
  src/styles/       design tokens and styles
  src/lab/          step player and panel renderers
docs/               architecture, roles, algorithms, API, evaluation
```

## Quick start (local development)

You need Python 3.11 or newer and Node.js 20 or newer.

**1. Backend**

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                  # Windows: copy .env.example .env
python -m scripts.seed_data           # demo companies, seekers, jobs and applications
uvicorn app.main:app --reload --port 8000
```

The API runs at http://localhost:8000 and its interactive docs at http://localhost:8000/docs. If pip reports "from versions: none", it could not reach the package index; run the command again with `--retries 10 --timeout 60`.

**2. Frontend** (in a second terminal)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Sample files to try the CV upload are in `backend/samples/`. If Vite fails with `Cannot find module @rollup/rollup-...`, delete `node_modules` and `package-lock.json` and run `npm install` again.

**3. Sign in**

The seed script creates these accounts. The sign in page also has one click demo buttons.

| Role | Email | Password |
|---|---|---|
| Admin | admin@jobmatch.local | admin12345 |
| Job seeker | seeker@demo.local | demo12345 |
| Company (verified) | company@demo.local | demo12345 |
| Company (waiting for verification) | pending@demo.local | demo12345 |

Change `ADMIN_EMAIL`, `ADMIN_PASSWORD` and `SECRET_KEY` in `backend/.env` before anyone else can reach the server. The admin can reload demo data from the Overview page at any time.

**4. Tests**

```bash
cd backend && pytest          # 87 tests: algorithms, services, roles, permissions and walkthroughs
cd frontend && npm run build  # type check and production build
```

## Running with Docker (PostgreSQL)

```bash
docker compose up --build
docker compose exec backend python -m scripts.seed_data
```

Open http://localhost:8080. The API is on port 8000.

## Optional: semantic embeddings

```bash
cd backend
pip install -r requirements-ml.txt
```

Set `ENABLE_EMBEDDINGS=true` in `backend/.env` and restart the API. The first start downloads the model (about 90 MB). Without embeddings the semantic feature uses TF-IDF similarity, and the admin overview shows which one is active.

## Presenting the algorithms

Sign in as admin and open the Simulation Lab section of the sidebar:

1. **Algorithm map**: one diagram of the matching pipeline and the algorithms around it.
2. **Match walkthrough**: pick a seeker (or a job, or a duplicate group) and step through each stage on real data. The final list is the same one the seeker or company sees.
3. **Algorithms**: any single algorithm with your own input.
4. **Skill taxonomy**, Prereq tab: "Check with DFS" shows the cycle check step by step.

## Benchmarks and evaluation

```bash
cd backend
python -m scripts.run_benchmarks                       # writes results/*.csv and results/benchmarks.json
python -m scripts.evaluate export-sheet --out labels_todo.csv
python -m scripts.evaluate agreement labels_a.csv labels_b.csv
python -m scripts.evaluate run labels_final.csv
```

See `docs/evaluation.md` for the labeling procedure from the proposal (30 vacancies, 20 candidates each, two annotators, Cohen's kappa).

## Documentation

* `docs/roles.md`: the three roles, status flows and security rules
* `docs/architecture.md`: components, data flow and design decisions
* `docs/algorithms.md`: every algorithm, its file, its role, its complexity and its tests
* `docs/api.md`: REST endpoints by role
* `docs/evaluation.md`: labeling and metrics
