"""End to end tests of the three roles and the rules in the roles and
permissions specification."""

import io
from datetime import date, timedelta

import docx
from sqlalchemy import select

from app.models import ContactRequest
from tests.conftest import auth, login

CV_PY = """Hana Tesfaye
Backend developer with 4 years of experience building REST APIs with Python, Flask and Postgres.
Deployed services with Docker on AWS. Some Javscript."""

CV_JS = """Dawit Bekele
Frontend engineer, 2 years of experience with React, TypeScript, HTML and CSS. Tailwind and Redux."""

CV_DATA = """Selam Girma
Data scientist with 3 years of experience in Python, pandas, scikit-learn and machine learning."""

JOB = """We need a backend engineer with Python, Django, PostgreSQL and REST API experience.
3+ years of experience required."""


# ------------------------------------------------------------------ helpers
def register_seeker(client, name: str, email: str | None = None, cv: str | None = None, open_to_offers: bool = False) -> dict:
    email = email or f"{name.lower()}@test.local"
    r = client.post("/api/auth/register/seeker", json={"name": name, "email": email, "password": "password123"})
    assert r.status_code == 201, r.text
    h = auth(r.json()["access_token"])
    if cv:
        upload_cv(client, h, cv)
    if open_to_offers:
        assert client.patch("/api/seeker/profile", headers=h, json={"open_to_offers": True}).status_code == 200
    return h


def upload_cv(client, h: dict, text: str, filename: str = "cv.txt"):
    r = client.post("/api/seeker/cv", headers=h, files={"file": (filename, text.encode(), "text/plain")})
    assert r.status_code == 200, r.text
    return r.json()


def register_company(client, name: str, admin: dict | None = None) -> dict:
    r = client.post(
        "/api/auth/register/company", json={"company_name": name, "email": f"hr@{name.lower()}.test", "password": "password123"}
    )
    assert r.status_code == 201, r.text
    h = auth(r.json()["access_token"])
    if admin is not None:
        company_id = client.get("/api/company/profile", headers=h).json()["id"]
        assert client.post(f"/api/admin/companies/{company_id}/verify", headers=admin).status_code == 200
    return h


def post_job(client, h: dict, publish: bool = True, **fields) -> dict:
    body = {"title": "Backend Engineer", "description": JOB, "openings": 2} | fields
    r = client.post("/api/company/jobs", headers=h, params={"publish": publish}, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def market(client, admin):
    """One verified company with a job and three seekers who all applied."""
    co = register_company(client, "Acme", admin)
    job = post_job(client, co)
    seekers = {name: register_seeker(client, name, cv=cv) for name, cv in (("Hana", CV_PY), ("Dawit", CV_JS), ("Selam", CV_DATA))}
    for h in seekers.values():
        assert client.post(f"/api/seeker/jobs/{job['id']}/apply", headers=h, json={}).status_code == 201
    return co, job, seekers


# ------------------------------------------------------------------ accounts
def test_health_and_registration_rules(client):
    assert client.get("/api/health").json()["status"] == "ok"
    h = register_seeker(client, "Hana")
    me = client.get("/api/me", headers=h).json()
    assert me["role"] == "seeker" and me["name"] == "Hana" and me["seeker"]["has_cv"] is False
    dup = client.post("/api/auth/register/seeker", json={"name": "X", "email": "HANA@test.local", "password": "password123"})
    assert dup.status_code == 409
    short = client.post("/api/auth/register/seeker", json={"name": "X", "email": "x@test.local", "password": "short"})
    assert short.status_code == 422
    assert client.post("/api/auth/login", json={"email": "hana@test.local", "password": "wrong-password"}).status_code == 401


def test_login_rate_limit(client):
    register_seeker(client, "Hana")
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "hana@test.local", "password": "nope-nope"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "hana@test.local", "password": "password123"}).status_code == 429


def test_roles_are_enforced(client, admin):
    seeker = register_seeker(client, "Hana")
    company = register_company(client, "Acme")
    assert client.get("/api/seeker/profile").status_code == 401
    assert client.get("/api/seeker/profile", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.get("/api/company/jobs", headers=seeker).status_code == 403
    assert client.get("/api/seeker/matches", headers=company).status_code == 403
    for h in (seeker, company):
        assert client.get("/api/admin/overview", headers=h).status_code == 403
        assert client.get("/api/lab/algorithms", headers=h).status_code == 403
        assert client.get("/api/benchmarks/experiments", headers=h).status_code == 403
    assert client.get("/api/lab/algorithms", headers=admin).status_code == 200


# -------------------------------------------------------------------- seeker
def test_cv_upload_extracts_skills_and_keeps_history(client):
    h = register_seeker(client, "Hana")
    body = upload_cv(client, h, CV_PY)
    skills = {s["id"] for s in body["profile"]["skills"]}
    assert {"python", "flask", "postgresql", "docker", "aws", "rest_api", "javascript"} <= skills
    assert body["profile"]["years_experience"] == 4
    assert any(c["skill"] == "javascript" for c in body["corrections"])

    document = docx.Document()
    document.add_paragraph("Mobile developer with Flutter, Dart and Firebase. Kotlin for Android.")
    buf = io.BytesIO()
    document.save(buf)
    r = client.post("/api/seeker/cv", headers=h, files={"file": ("cv.docx", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 200
    cv = client.get("/api/seeker/cv", headers=h).json()
    assert {"flutter", "dart", "kotlin"} <= {s["id"] for s in cv["skills"]}
    assert len(cv["history"]) == 1 and cv["history"][0]["filename"] == "cv.txt"

    r = client.put("/api/seeker/cv/skills", headers=h, json={"skills": ["Flutter", "dart", "Postgres"]})
    assert [s["id"] for s in r.json()["skills"]] == ["flutter", "dart", "postgresql"]
    assert client.put("/api/seeker/cv/skills", headers=h, json={"skills": ["cobolx"]}).status_code == 422
    bad = client.post("/api/seeker/cv", headers=h, files={"file": ("cv.exe", b"MZ", "application/octet-stream")})
    assert bad.status_code == 422


def test_matches_show_only_open_jobs_of_verified_companies(client, admin):
    verified = register_company(client, "Acme", admin)
    pending = register_company(client, "Shady")
    open_job = post_job(client, verified)
    draft = post_job(client, verified, publish=False, title="Draft role")
    hidden = post_job(client, pending, publish=False, title="Pending company role")
    assert client.post(f"/api/company/jobs/{hidden['id']}/publish", headers=pending).status_code == 409

    seeker = register_seeker(client, "Hana")
    assert client.get("/api/seeker/matches", headers=seeker).status_code == 409  # no CV yet
    upload_cv(client, seeker, CV_PY)
    result = client.get("/api/seeker/matches", headers=seeker).json()
    assert [m["job"]["id"] for m in result["results"]] == [open_job["id"]]
    assert result["algorithm"].startswith("binary heap")
    assert client.get(f"/api/seeker/jobs/{draft['id']}", headers=seeker).status_code == 404

    detail = client.get(f"/api/seeker/jobs/{open_job['id']}", headers=seeker).json()
    django_gap = next(g for g in detail["match"]["gap_details"] if g["skill"]["id"] == "django")
    assert django_gap["nearest_known"]["id"] == "flask"  # Dijkstra over related skills
    assert [s["id"] for s in detail["learning_path"]] == ["django"]
    assert "applicants" not in detail["job"]

    remote_only = client.get("/api/seeker/matches", headers=seeker, params={"remote": True}).json()
    assert remote_only["results"] == []


def test_apply_once_and_withdraw_rules(client, admin):
    co, job, seekers = market(client, admin)
    hana = seekers["Hana"]
    assert client.post(f"/api/seeker/jobs/{job['id']}/apply", headers=hana, json={}).status_code == 409
    apps = client.get("/api/seeker/applications", headers=hana).json()
    assert len(apps) == 1 and apps[0]["status"] == "applied"
    r = client.post(f"/api/seeker/applications/{apps[0]['id']}/withdraw", headers=hana)
    assert r.json()["status"] == "withdrawn"
    assert client.post(f"/api/seeker/applications/{apps[0]['id']}/withdraw", headers=hana).status_code == 409
    other = seekers["Dawit"]
    assert client.post(f"/api/seeker/applications/{apps[0]['id']}/withdraw", headers=other).status_code == 404


# ------------------------------------------------------------------- company
def test_applicants_ranking_and_status_flow(client, admin):
    co, job, seekers = market(client, admin)
    ranked = client.get(f"/api/company/jobs/{job['id']}/applicants", headers=co).json()
    assert ranked["algorithm"].startswith("binary heap") and ranked["total_applicants"] == 3
    assert ranked["results"][0]["name"] == "Hana"
    scores = [r["match"]["score"] for r in ranked["results"]]
    assert scores == sorted(scores, reverse=True)
    full = client.get(f"/api/company/jobs/{job['id']}/applicants", headers=co, params={"all": True}).json()
    assert full["algorithm"].startswith("indirect merge sort")

    app_id = ranked["results"][0]["application_id"]
    detail = client.get(f"/api/company/applications/{app_id}", headers=co).json()
    assert detail["status"] == "viewed" and detail["next_statuses"] == ["shortlisted", "rejected"]
    assert "Javscript" in detail["cv_text"]
    bad = client.post(f"/api/company/applications/{app_id}/status", headers=co, json={"status": "hired"})
    assert bad.status_code == 409
    for step in ("shortlisted", "interview", "offered", "hired"):
        r = client.post(f"/api/company/applications/{app_id}/status", headers=co, json={"status": step})
        assert r.status_code == 200, r.text
    assert client.post(f"/api/company/applications/{app_id}/status", headers=co, json={"status": "rejected"}).status_code == 409
    assert (
        client.post(f"/api/company/applications/{app_id}/notes", headers=co, json={"text": "Strong API design"}).status_code
        == 201
    )
    assert client.get(f"/api/company/applications/{app_id}", headers=co).json()["notes"][0]["text"] == "Strong API design"

    hana_apps = client.get("/api/seeker/applications", headers=seekers["Hana"]).json()
    assert hana_apps[0]["status"] == "hired"
    notices = client.get("/api/me/notifications", headers=seekers["Hana"]).json()
    assert any("hired" in n["text"] for n in notices)


def test_snapshot_is_kept_after_new_cv(client, admin):
    co, job, seekers = market(client, admin)
    upload_cv(client, seekers["Hana"], CV_JS)
    ranked = client.get(f"/api/company/jobs/{job['id']}/applicants", headers=co).json()
    top = ranked["results"][0]
    assert top["name"] == "Hana" and "python" in {s["id"] for s in top["match"]["matched_skills"]}


def test_companies_cannot_see_each_other(client, admin):
    co, job, seekers = market(client, admin)
    rival = register_company(client, "Rival", admin)
    ranked = client.get(f"/api/company/jobs/{job['id']}/applicants", headers=co).json()
    app_id = ranked["results"][0]["application_id"]
    cid = ranked["results"][0]["candidate_id"]
    assert client.get(f"/api/company/jobs/{job['id']}", headers=rival).status_code == 404
    assert client.get(f"/api/company/jobs/{job['id']}/applicants", headers=rival).status_code == 404
    assert client.get(f"/api/company/applications/{app_id}", headers=rival).status_code == 404
    assert client.post(f"/api/company/applications/{app_id}/notes", headers=rival, json={"text": "x"}).status_code == 404
    assert client.get(f"/api/company/candidates/{cid}", headers=rival).status_code == 404
    assert client.get(f"/api/company/candidates/{cid}", headers=co).status_code == 200


def test_job_editing_rules(client, admin):
    co = register_company(client, "Acme", admin)
    job = post_job(client, co, publish=False, required_skills=["Postgres", "k8s"], preferred_skills=["docker", "postgres"])
    assert [s["id"] for s in job["required_skills"]] == ["postgresql", "kubernetes"]
    assert [s["id"] for s in job["preferred_skills"]] == ["docker"]
    assert (
        client.post(
            "/api/company/jobs", headers=co, json={"title": "X", "description": JOB, "required_skills": ["cobolx"]}
        ).status_code
        == 422
    )
    r = client.patch(f"/api/company/jobs/{job['id']}", headers=co, json={"required_skills": ["python", "django"], "top_k": 5})
    assert [s["id"] for s in r.json()["required_skills"]] == ["python", "django"] and r.json()["top_k"] == 5
    assert client.post(f"/api/company/jobs/{job['id']}/publish", headers=co).json()["status"] == "open"
    assert client.delete(f"/api/company/jobs/{job['id']}", headers=co).status_code == 409
    assert client.post(f"/api/company/jobs/{job['id']}/close", headers=co).json()["status"] == "closed"
    assert client.patch(f"/api/company/jobs/{job['id']}", headers=co, json={"title": "New"}).status_code == 409


def test_closing_date_closes_job(client, admin):
    co = register_company(client, "Acme", admin)
    job = post_job(client, co, closing_date=str(date.today() - timedelta(days=1)))
    seeker = register_seeker(client, "Hana", cv=CV_PY)
    assert client.get("/api/seeker/matches", headers=seeker).json()["results"] == []
    assert client.get("/api/company/jobs", headers=co).json()[0]["status"] == "closed"
    assert client.post(f"/api/seeker/jobs/{job['id']}/apply", headers=seeker, json={}).status_code == 404


# ------------------------------------------------------- suggested candidates
def test_suggested_pool_contact_and_anonymity(client, admin):
    co = register_company(client, "Acme", admin)
    rival = register_company(client, "Rival", admin)
    job = post_job(client, co)
    rival_job = post_job(client, rival)
    hana = register_seeker(client, "Hana", cv=CV_PY, open_to_offers=True)
    register_seeker(client, "Dawit", cv=CV_JS)  # not opted in
    selam = register_seeker(client, "Selam", cv=CV_DATA, open_to_offers=True)
    assert (
        client.post(f"/api/seeker/jobs/{job['id']}/apply", headers=selam, json={}).status_code == 201
    )  # applied, so not suggested

    pool = client.get(f"/api/company/jobs/{job['id']}/suggested", headers=co).json()
    assert pool["pool"] == 1 and len(pool["results"]) == 1
    card = pool["results"][0]
    assert set(card) >= {"anon_id", "skills", "years_experience", "region", "match"}
    assert "profile" not in card and "name" not in card and "email" not in card
    rival_card = client.get(f"/api/company/jobs/{rival_job['id']}/suggested", headers=rival).json()["results"]
    assert {c["anon_id"] for c in rival_card}.isdisjoint({card["anon_id"]})  # per company anonymous ids

    r = client.post(f"/api/company/jobs/{job['id']}/contact", headers=co, json={"anon_id": card["anon_id"], "message": "Hello"})
    assert r.status_code == 201
    assert client.post(f"/api/company/jobs/{job['id']}/contact", headers=co, json={"anon_id": card["anon_id"]}).status_code == 409
    assert client.post(f"/api/company/jobs/{job['id']}/contact", headers=co, json={"anon_id": "S-FFFFFFFF"}).status_code == 404

    requests = client.get("/api/seeker/contact-requests", headers=hana).json()
    assert requests[0]["company"] == "Acme" and requests[0]["status"] == "sent"
    pending = client.get("/api/company/contact-requests", headers=co).json()[0]
    assert "profile" not in pending
    assert client.post(f"/api/company/contact-requests/{pending['id']}/invite", headers=co).status_code == 409
    assert client.post(f"/api/seeker/contact-requests/{requests[0]['id']}/accept", headers=hana).status_code == 200
    accepted = client.get(f"/api/company/jobs/{job['id']}/suggested", headers=co).json()["results"][0]
    assert accepted["profile"]["name"] == "Hana"
    assert client.get(f"/api/company/candidates/{accepted['profile']['candidate_id']}", headers=co).status_code == 200
    assert client.post(f"/api/company/contact-requests/{pending['id']}/invite", headers=co).json()["invited"] is True

    # turning Open to offers off removes the seeker from the pool at once
    client.patch("/api/seeker/profile", headers=hana, json={"open_to_offers": False})
    assert client.get(f"/api/company/jobs/{job['id']}/suggested", headers=co).json()["pool"] == 0


def test_contact_requests_expire(client, admin):
    from app.database import get_db

    co = register_company(client, "Acme", admin)
    job = post_job(client, co)
    hana = register_seeker(client, "Hana", cv=CV_PY, open_to_offers=True)
    card = client.get(f"/api/company/jobs/{job['id']}/suggested", headers=co).json()["results"][0]
    client.post(f"/api/company/jobs/{job['id']}/contact", headers=co, json={"anon_id": card["anon_id"]})
    db = next(client.app.dependency_overrides[get_db]())
    r = db.scalar(select(ContactRequest))
    r.created_at = r.created_at - timedelta(days=15)
    db.commit()
    db.close()
    request = client.get("/api/seeker/contact-requests", headers=hana).json()[0]
    assert request["status"] == "expired"
    assert client.post(f"/api/seeker/contact-requests/{request['id']}/accept", headers=hana).status_code == 409


def test_account_deletion_anonymizes_applications(client, admin):
    co, job, seekers = market(client, admin)
    assert client.delete("/api/seeker/account", headers=seekers["Dawit"]).status_code == 204
    assert client.get("/api/me", headers=seekers["Dawit"]).status_code == 401
    ranked = client.get(f"/api/company/jobs/{job['id']}/applicants", headers=co).json()
    names = [r["name"] for r in ranked["results"]]
    assert "Dawit" not in names and "Deleted account" in names
    anon = next(r for r in ranked["results"] if r["name"] == "Deleted account")
    detail = client.get(f"/api/company/applications/{anon['application_id']}", headers=co).json()
    assert detail["cv_text"] == "" and detail["applicant"]["email"] is None


# --------------------------------------------------------------------- admin
def test_suspension_blocks_sign_in_and_hides_jobs(client, admin):
    co, job, seekers = market(client, admin)
    users = client.get("/api/admin/users", headers=admin, params={"role": "company"}).json()["items"]
    acme = next(u for u in users if u["name"] == "Acme")
    assert client.post(f"/api/admin/users/{acme['id']}/suspend", headers=admin).status_code == 200
    assert client.get("/api/company/jobs", headers=co).status_code == 403
    assert client.post("/api/auth/login", json={"email": "hr@acme.test", "password": "password123"}).status_code == 403
    selam = seekers["Selam"]
    assert client.get("/api/seeker/matches", headers=selam).json()["results"] == []
    apps = client.get("/api/seeker/applications", headers=selam).json()
    assert client.post(f"/api/seeker/applications/{apps[0]['id']}/withdraw", headers=selam).status_code == 409
    admins = client.get("/api/admin/users", headers=admin, params={"role": "admin"}).json()["items"]
    assert client.post(f"/api/admin/users/{admins[0]['id']}/suspend", headers=admin).status_code == 409
    audit = client.get("/api/admin/audit", headers=admin, params={"action": "user_suspend"}).json()
    assert audit["total"] == 1 and audit["items"][0]["actor"] == "admin@jobmatch.local"


def test_admin_read_only_views(client, admin):
    market(client, admin)
    overview = client.get("/api/admin/overview", headers=admin).json()
    assert overview["users"]["seeker"] == 3 and overview["applications"]["applied"] == 3
    assert client.get("/api/admin/jobs", headers=admin).json()["total"] == 1
    apps = client.get("/api/admin/applications", headers=admin).json()
    assert apps["total"] == 3
    seeker = client.get(f"/api/admin/seekers/{apps['items'][0]['candidate_id']}", headers=admin).json()
    assert seeker["cv_text"] and seeker["applications"]
    pending = client.get("/api/admin/companies", headers=admin, params={"status": "verified"}).json()
    assert [c["name"] for c in pending] == ["Acme"]


def test_taxonomy_edits_rebuild_matching(client, admin):
    r = client.post(
        "/api/admin/taxonomy",
        headers=admin,
        json={"op": "add_skill", "payload": {"name": "Odoo", "category": "framework", "aliases": ["odoo erp"]}},
    )
    assert r.status_code == 201, r.text
    seeker = register_seeker(client, "Hana", cv="ERP developer with 3 years of Odoo ERP and Python.")
    assert "odoo" in {s["id"] for s in client.get("/api/seeker/profile", headers=seeker).json()["skills"]}
    ok = client.post(
        "/api/admin/taxonomy", headers=admin, json={"op": "add_prerequisite", "payload": {"before": "python", "after": "odoo"}}
    )
    assert ok.status_code == 201
    cycle = client.post(
        "/api/admin/taxonomy", headers=admin, json={"op": "add_prerequisite", "payload": {"before": "odoo", "after": "python"}}
    )
    assert cycle.status_code == 422 and "cycle" in cycle.json()["detail"]
    clash = client.post(
        "/api/admin/taxonomy", headers=admin, json={"op": "add_alias", "payload": {"skill_id": "odoo", "alias": "python"}}
    )
    assert clash.status_code == 422
    changes = client.get("/api/admin/taxonomy", headers=admin).json()["changes"]
    assert [c["op"] for c in changes] == ["add_prerequisite", "add_skill"]


def test_duplicates_and_dismissal(client, admin):
    register_seeker(client, "A", cv=CV_DATA + " Worked on churn prediction for a telecom.")
    register_seeker(client, "B", cv=CV_DATA + " Worked on churn prediction for a bank.")
    register_seeker(client, "C", cv=CV_JS)
    result = client.get("/api/admin/duplicates", headers=admin, params={"threshold": 0.3}).json()
    assert len(result["groups"]) == 1
    group = result["groups"][0]
    assert {m["name"] for m in group["members"]} == {"A", "B"}
    assert "machine learning" in group["pairs"][0]["shared_passage"]
    client.post("/api/admin/duplicates/dismiss", headers=admin, json={"signature": group["signature"]})
    assert client.get("/api/admin/duplicates", headers=admin, params={"threshold": 0.3}).json()["groups"] == []


def test_seed_endpoint_creates_demo_logins(client, admin):
    summary = client.post("/api/admin/seed", headers=admin, json={"candidates": 30, "vacancies": 6}).json()
    assert summary["applications"] > 0
    seeker = login(client, "seeker@demo.local", summary["logins"]["password"])
    assert client.get("/api/seeker/matches", headers=seeker).json()["results"]
    company = login(client, "company@demo.local", summary["logins"]["password"])
    assert client.get("/api/company/jobs", headers=company).json()
    pending = login(client, "pending@demo.local", summary["logins"]["password"])
    assert client.get("/api/company/profile", headers=pending).json()["status"] == "pending"
    assert login(client, "admin@jobmatch.local", "admin12345")  # admin survives the reset


# ----------------------------------------------------------- lab (admin only)
def test_lab_runs_every_algorithm(client, admin):
    algorithms = client.get("/api/lab/algorithms", headers=admin).json()
    assert len(algorithms) >= 15
    for algo in algorithms:
        r = client.post(f"/api/lab/run/{algo['id']}", headers=admin, json={"input": algo["example"]})
        assert r.status_code == 200, (algo["id"], r.text)
        body = r.json()
        assert body["events"] and all(e["panels"] for e in body["events"]), algo["id"]
    assert client.post("/api/lab/run/kmp", headers=admin, json={"input": {"text": "", "pattern": "a"}}).status_code == 422
    assert client.post("/api/lab/run/nope", headers=admin, json={"input": {}}).status_code == 404


def test_lab_dataset_examples_and_scenarios(client, admin):
    market(client, admin)
    for algo in ("gale_shapley", "edmonds_karp", "set_cover", "dijkstra", "topological_sort", "aho_corasick"):
        r = client.get(f"/api/lab/examples/{algo}", headers=admin)
        assert r.status_code == 200, (algo, r.text)
        run = client.post(f"/api/lab/run/{algo}", headers=admin, json={"input": r.json()})
        assert run.status_code == 200, (algo, run.text)
    scenario = client.post("/api/lab/scenarios/matching", headers=admin, json={"threshold": 0.2}).json()
    assert scenario["stable"]["blocking_pairs"] == []
    assert scenario["maximum"]["size"] >= scenario["stable"]["size"]
    team = client.post("/api/lab/scenarios/team", headers=admin, json={"required_skills": ["python", "react"]}).json()
    assert len(team["greedy"]) >= len(team["exact"])


def test_benchmark_endpoint(client, admin):
    exps = client.get("/api/benchmarks/experiments", headers=admin).json()
    assert {e["id"] for e in exps} >= {"string_matching", "hash_tables", "topk_vs_sort"}
    r = client.post("/api/benchmarks/run", headers=admin, json={"experiment": "topk_vs_sort", "sizes": [200, 400], "repeats": 1})
    series = r.json()["series"]
    assert len(series) == 3 and all(len(s["points"]) == 2 for s in series)
