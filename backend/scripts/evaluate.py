"""Evaluate ranking quality against relevance labels.

Labels are a CSV file with the columns vacancy_id, candidate_id, grade
(0 = not relevant, 1 = partly relevant, 2 = relevant).

Usage (from the backend folder):
    # 1. export a labeling sheet: top 20 candidates for 30 vacancies
    python -m scripts.evaluate export-sheet --vacancies 30 --per-vacancy 20 --out labels_todo.csv

    # 2. two team members fill in the grade column independently, then:
    python -m scripts.evaluate agreement labels_annotator1.csv labels_annotator2.csv

    # 3. evaluate every ranking mode on the agreed labels
    python -m scripts.evaluate run labels_final.csv

    # pipeline test only: silver labels derived from synthetic roles
    python -m scripts.evaluate silver --out silver_labels.csv
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Candidate, Vacancy  # noqa: E402
from app.services.evaluation import cohens_kappa, evaluate  # noqa: E402
from app.services.matching import MODES  # noqa: E402
from app.services.synthetic import silver_grade  # noqa: E402
from app.state import build_state, taxonomy_data_from_db  # noqa: E402


def _load_state():
    init_db()
    settings = get_settings()
    with SessionLocal() as db:
        state = build_state(settings, taxonomy_data_from_db(settings, db))
        state.catalog.load_engine(db)
    return state


def read_labels(path: Path) -> dict[int, dict[int, int]]:
    labels: dict[int, dict[int, int]] = defaultdict(dict)
    with path.open() as fh:
        for row in csv.DictReader(fh):
            if row.get("grade", "").strip() == "":
                continue
            labels[int(row["vacancy_id"])][int(row["candidate_id"])] = int(row["grade"])
    return labels


def cmd_export(args) -> None:
    state = _load_state()
    vacancies = sorted(vid for vid, _ in state.engine.vacancies.items())
    rng = random.Random(args.seed)
    chosen = rng.sample(vacancies, k=min(args.vacancies, len(vacancies)))
    with open(args.out, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["vacancy_id", "vacancy_title", "candidate_id", "candidate_name", "candidate_headline", "grade"])
        for vid in chosen:
            v = state.engine.get_vacancy(vid)
            # pool from two modes so labels are not biased toward one method
            ids = [m.candidate_id for m in state.engine.rank_candidates(vid, k=args.per_vacancy)]
            ids += [m.candidate_id for m in state.engine.rank_candidates(vid, k=args.per_vacancy, mode="keyword")]
            for cid in list(dict.fromkeys(ids))[: args.per_vacancy]:
                c = state.engine.get_candidate(cid)
                writer.writerow([vid, v.title, cid, c.name, c.headline or "", ""])
    print(f"Wrote labeling sheet to {args.out}. Fill the 'grade' column with 0, 1 or 2.")


def cmd_silver(args) -> None:
    init_db()
    with SessionLocal() as db, open(args.out, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["vacancy_id", "candidate_id", "grade"])
        candidates = list(db.scalars(select(Candidate)))
        for v in db.scalars(select(Vacancy)):
            for c in candidates:
                grade = silver_grade((c.meta or {}).get("role"), (v.meta or {}).get("role"))
                writer.writerow([v.id, c.id, grade])
    print(f"Wrote silver labels to {args.out} (synthetic data only; not a substitute for human labels).")


def cmd_agreement(args) -> None:
    a, b = read_labels(Path(args.first)), read_labels(Path(args.second))
    pairs = [(a[v][c], b[v][c]) for v in a for c in a[v] if c in b.get(v, {})]
    if not pairs:
        sys.exit("No overlapping labeled pairs.")
    kappa = cohens_kappa([x for x, _ in pairs], [y for _, y in pairs])
    agree = sum(1 for x, y in pairs if x == y) / len(pairs)
    print(f"Pairs: {len(pairs)}  raw agreement: {agree:.3f}  Cohen's kappa: {kappa:.3f}")


def cmd_run(args) -> None:
    state = _load_state()
    labels = read_labels(Path(args.labels))
    vids = sorted(labels)
    rng = random.Random(args.seed)
    rng.shuffle(vids)
    split = int(len(vids) * args.validation)
    groups = {"validation": vids[:split], "test": vids[split:]} if args.validation > 0 else {"all": vids}
    print(f"Semantic backend: {state.engine.semantic_backend}")
    for name, ids in groups.items():
        print(f"\n{name} set: {len(ids)} vacancies")
        print(f"{'mode':<10}" + "".join(f"{m:>14}" for m in ["precision@5", "precision@10", "recall@10", "mrr", "ndcg@10"]))
        for mode in MODES:
            rankings = {vid: [m.candidate_id for m in state.engine.rank_candidates(vid, k=None, mode=mode)] for vid in ids}
            res = evaluate(rankings, {vid: labels[vid] for vid in ids})
            print(
                f"{mode:<10}"
                + "".join(f"{res.get(k, 0):>14.4f}" for k in ["precision@5", "precision@10", "recall@10", "mrr", "ndcg@10"])
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("export-sheet")
    p.add_argument("--vacancies", type=int, default=30)
    p.add_argument("--per-vacancy", type=int, default=20)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out", default="labels_todo.csv")
    p.set_defaults(func=cmd_export)
    p = sub.add_parser("silver")
    p.add_argument("--out", default="silver_labels.csv")
    p.set_defaults(func=cmd_silver)
    p = sub.add_parser("agreement")
    p.add_argument("first")
    p.add_argument("second")
    p.set_defaults(func=cmd_agreement)
    p = sub.add_parser("run")
    p.add_argument("labels")
    p.add_argument("--validation", type=float, default=0.4, help="share of vacancies used for tuning (0 = none)")
    p.add_argument("--seed", type=int, default=1)
    p.set_defaults(func=cmd_run)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
