"""The match walkthroughs must reproduce exactly what seekers and companies see."""

from tests.test_api import CV_DATA, CV_JS, CV_PY, market, post_job, register_company, register_seeker


def test_walkthroughs_are_admin_only(client, admin):
    seeker = register_seeker(client, "Hana", cv=CV_PY)
    for path, body in (
        ("/api/lab/walkthrough/seeker", {"candidate_id": 1}),
        ("/api/lab/walkthrough/company", {"job_id": 1}),
        ("/api/lab/walkthrough/duplicates", {"signature": "1,2"}),
    ):
        assert client.post(path, headers=seeker, json=body).status_code == 403
    assert (
        client.post("/api/admin/taxonomy/cycle-check", headers=seeker, json={"before": "html", "after": "css"}).status_code == 403
    )


def test_seeker_walkthrough_matches_the_seeker_view(client, admin):
    co = register_company(client, "Acme", admin)
    post_job(client, co)
    post_job(client, co, title="Frontend Developer", description="React, TypeScript and CSS for our web app. 2 years.")
    post_job(client, co, title="Data Scientist", description="Python, pandas and machine learning for analytics. 3 years.")
    hana = register_seeker(client, "Hana", cv=CV_PY)
    seen = client.get("/api/seeker/matches", headers=hana, params={"k": 2}).json()
    cid = client.get("/api/seeker/profile", headers=hana).json()["id"]

    options = client.get("/api/lab/walkthrough/options", headers=admin, params={"kind": "seeker"}).json()
    assert cid in {o["id"] for o in options}
    w = client.post("/api/lab/walkthrough/seeker", headers=admin, json={"candidate_id": cid, "k": 2}).json()
    assert [s["id"] for s in w["stages"]] == ["extract", "pool", "gap", "score", "topk", "path"]
    assert [r["id"] for r in w["result"]] == [m["job"]["id"] for m in seen["results"]]
    assert [r["score"] for r in w["result"]] == [m["match"]["score"] for m in seen["results"]]
    for stage in w["stages"]:
        assert stage["events"], stage["id"]
        assert all(e["panels"] for e in stage["events"]), stage["id"]
    extract = next(s for s in w["stages"] if s["id"] == "extract")
    assert any(e["kind"] == "typo" for e in extract["events"])  # "Javscript"
    assert w["comparison"]["cost"]["heap"]["comparisons"] > 0
    assert w["comparison"]["cost"]["merge_sort"]["comparisons"] > 0
    assert client.post("/api/lab/walkthrough/seeker", headers=admin, json={"candidate_id": 999}).status_code == 404


def test_company_walkthrough_matches_the_company_view(client, admin):
    co, job, seekers = market(client, admin)
    register_seeker(client, "Abel", cv=CV_PY + " Also Django.", open_to_offers=True)
    ranked = client.get(f"/api/company/jobs/{job['id']}/applicants", headers=co).json()
    w = client.post("/api/lab/walkthrough/company", headers=admin, json={"job_id": job["id"]}).json()
    assert [s["id"] for s in w["stages"]] == ["extract", "gap", "score", "topk", "path", "suggested"]
    assert [r["id"] for r in w["result"]] == [a["application_id"] for a in ranked["results"]]
    suggested = next(s for s in w["stages"] if s["id"] == "suggested")
    assert dict(suggested["facts"])["pool after filter"] == "1"


def test_duplicate_walkthrough_matches_the_duplicate_check(client, admin):
    register_seeker(client, "A", cv=CV_DATA + " Worked on churn prediction for a telecom.")
    register_seeker(client, "B", cv=CV_DATA + " Worked on churn prediction for a bank.")
    register_seeker(client, "C", cv=CV_JS)
    check = client.get("/api/admin/duplicates", headers=admin, params={"threshold": 0.3}).json()
    group = check["groups"][0]
    w = client.post(
        "/api/lab/walkthrough/duplicates", headers=admin, json={"signature": group["signature"], "threshold": 0.3}
    ).json()
    assert [s["id"] for s in w["stages"]] == ["fingerprints", "passage", "groups"]
    assert w["subject"]["similarity"] == group["pairs"][0]["similarity"]
    assert client.post("/api/lab/walkthrough/duplicates", headers=admin, json={"signature": "998,999"}).status_code == 404


def test_cycle_check_traces_the_dfs(client, admin):
    ok = client.post("/api/admin/taxonomy/cycle-check", headers=admin, json={"before": "html", "after": "css"}).json()
    bad = client.post("/api/admin/taxonomy/cycle-check", headers=admin, json={"before": "javascript", "after": "html"}).json()
    assert ok["creates_cycle"] is False and ok["events"][-1]["kind"] == "done"
    assert bad["creates_cycle"] is True and bad["cycle"][0] == bad["cycle"][-1]
    assert any(e["kind"] == "cycle" for e in bad["events"])
    # the editor rejects the same edge, so the trace and the rule agree
    edit = client.post(
        "/api/admin/taxonomy",
        headers=admin,
        json={"op": "add_prerequisite", "payload": {"before": "javascript", "after": "html"}},
    )
    assert edit.status_code == 422
    assert (
        client.post("/api/admin/taxonomy/cycle-check", headers=admin, json={"before": "nope", "after": "html"}).status_code == 422
    )
