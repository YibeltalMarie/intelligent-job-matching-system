# Common tasks. Run from the project root. On Windows, run the commands
# shown in README.md directly (or use Git Bash / WSL for make).

PY ?= python

.PHONY: install backend frontend seed test lint bench evaluate docker

install:            ## install backend (dev) and frontend dependencies
	cd backend && $(PY) -m pip install -r requirements-dev.txt
	cd frontend && npm install

backend:            ## run the API on http://localhost:8000
	cd backend && uvicorn app.main:app --reload --port 8000

frontend:           ## run the web app on http://localhost:5173
	cd frontend && npm run dev

seed:               ## replace all data with demo accounts, jobs and applications
	cd backend && $(PY) -m scripts.seed_data

test:               ## run all backend tests and the frontend type check
	cd backend && $(PY) -m pytest
	cd frontend && npm run typecheck

lint:
	cd backend && ruff check . && ruff format --check .

bench:              ## run every performance experiment and save CSV/JSON results
	cd backend && $(PY) -m scripts.run_benchmarks

evaluate:           ## pipeline check with silver labels (synthetic data only)
	cd backend && $(PY) -m scripts.evaluate silver --out silver_labels.csv && $(PY) -m scripts.evaluate run silver_labels.csv

docker:             ## full stack with PostgreSQL
	docker compose up --build
