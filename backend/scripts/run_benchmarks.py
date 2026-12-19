"""Run the performance experiments and save the results.

Usage (from the backend folder):
    python -m scripts.run_benchmarks                 # all experiments, default sizes
    python -m scripts.run_benchmarks --only hash_tables topk_vs_sort --repeats 5

Writes results/benchmarks.json and one CSV per experiment.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.benchmarks.experiments import EXPERIMENTS, run_experiment  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", choices=sorted(EXPERIMENTS), help="experiments to run")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    results = []
    for exp_id in args.only or list(EXPERIMENTS):
        exp = EXPERIMENTS[exp_id]
        print(f"Running {exp.title} ...", flush=True)
        result = run_experiment(exp, repeats=args.repeats)
        results.append(result)
        with (args.out / f"{exp_id}.csv").open("w", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["algorithm", exp.x_label, "time_ms", "ops"])
            for s in result["series"]:
                for p in s["points"]:
                    writer.writerow([s["name"], p["x"], p["time_ms"], p["ops"]])
        for s in result["series"]:
            pts = ", ".join(f"{p['x']}: {p['time_ms']:.2f} ms" for p in s["points"])
            print(f"  {s['name']:<26} {pts}")
    (args.out / "benchmarks.json").write_text(json.dumps(results, indent=2))
    print(f"Saved results to {args.out.resolve()}")


if __name__ == "__main__":
    main()
