"""Fill the database with demo companies, jobs, job seekers and applications.

Usage (from the backend folder):
    python -m scripts.seed_data --candidates 200 --vacancies 30

Existing data is replaced (admin accounts, the audit log and taxonomy edits
are kept). Every demo account uses the password printed at the end.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.services.seeding import seed  # noqa: E402
from app.state import build_state, taxonomy_data_from_db  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--candidates", type=int, default=200)
    parser.add_argument("--vacancies", type=int, default=30)
    parser.add_argument("--duplicates", type=int, default=5, help="near duplicate CVs to plant for detection demos")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--password", default="demo12345", help="password for every demo account")
    args = parser.parse_args()

    init_db()
    settings = get_settings()
    with SessionLocal() as db:
        state = build_state(settings, taxonomy_data_from_db(settings, db))
        summary = seed(
            db,
            state,
            candidates=args.candidates,
            vacancies=args.vacancies,
            duplicates=args.duplicates,
            seed=args.seed,
            password=args.password,
        )
    logins = summary["logins"]
    print(
        f"Seeded {summary['companies']} companies, {summary['seekers']} job seekers, {summary['jobs']} jobs "
        f"and {summary['applications']} applications.\n\n"
        f"Sign in with:\n"
        f"  admin            {logins['admin']} / {settings.admin_password}\n"
        f"  job seeker       {logins['seeker']} / {logins['password']}\n"
        f"  company          {logins['company']} / {logins['password']}\n"
        f"  pending company  {logins['pending_company']} / {logins['password']}"
    )


if __name__ == "__main__":
    main()
