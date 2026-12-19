# REST API

Interactive documentation with request examples: http://localhost:8000/docs (Swagger UI) and http://localhost:8000/redoc.

Every endpoint except `/api/health`, sign in and registration needs a token: send `Authorization: Bearer <access_token>`. A token is valid for 60 minutes (`TOKEN_MINUTES`). Each group below is open to one role only; any other role gets 403. A record owned by someone else answers 404, so ids cannot be probed.

## Accounts (any role)

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Status and active semantic backend (no token) |
| POST | `/api/auth/register/seeker` | `name`, `email`, `password` (8 to 72 bytes), optional `location`; returns a token |
| POST | `/api/auth/register/company` | `company_name`, `email`, `password`, optional `website`, `location`; returns a token |
| POST | `/api/auth/login` | `email`, `password`; 5 failed attempts per minute per email, then 429 |
| GET | `/api/me` | The signed in account, its profile and unread notification count |
| POST | `/api/me/password` | `current_password`, `new_password` |
| GET | `/api/me/notifications` | Latest 50 notifications |
| POST | `/api/me/notifications/read` | Mark all as read |
| GET | `/api/skills` | Skill names for pickers |
| POST | `/api/skills/extract` | `{"text": "..."}` returns skills, typo corrections and years |

## Job seeker

| Method | Path | Description |
|---|---|---|
| GET, PATCH | `/api/seeker/profile` | Profile: name, headline, location, phone, years, `remote_ok`, `open_to_offers` |
| DELETE | `/api/seeker/account` | Deletes the account; applications stay with companies, anonymous |
| POST | `/api/seeker/cv` | Multipart `file` (PDF, DOCX, TXT up to 5 MB); returns the profile and typo corrections |
| GET | `/api/seeker/cv` | Active CV, skills and history |
| PUT | `/api/seeker/cv/skills` | `{"skills": [...]}` names or aliases from the taxonomy |
| GET | `/api/seeker/matches?k=&location=&remote=&employment_type=` | Top k open jobs of verified companies (409 before a CV is uploaded) |
| GET | `/api/seeker/jobs/{id}` | Job, the seeker's match, learning path and application |
| POST | `/api/seeker/jobs/{id}/apply` | Optional `cover_note`; stores a snapshot of the CV |
| GET | `/api/seeker/applications` | Own applications with status |
| POST | `/api/seeker/applications/{id}/withdraw` | Allowed while Applied, Viewed or Shortlisted |
| GET | `/api/seeker/contact-requests` | Requests from companies |
| POST | `/api/seeker/contact-requests/{id}/accept` or `/decline` | Respond to a request |

## Company

| Method | Path | Description |
|---|---|---|
| GET, PATCH | `/api/company/profile` | Name, website, location, about; `status` is pending, verified or rejected |
| GET | `/api/company/overview` | Counts, applications by status, recent applications |
| GET, POST | `/api/company/jobs` | List own jobs; create with `?publish=true` to publish at once (verified companies only) |
| GET, PATCH, DELETE | `/api/company/jobs/{id}` | Read, edit (not when closed), delete (drafts only) |
| POST | `/api/company/jobs/{id}/publish` and `/close` | Draft to open, open to closed |
| GET | `/api/company/jobs/{id}/applicants?k=&all=&include_closed=` | Applicants ranked on their CV snapshots: binary heap top k, or merge sort with `all=true` |
| GET | `/api/company/applications/{id}` | Full application; the first open marks it Viewed |
| POST | `/api/company/applications/{id}/status` | `shortlisted`, `interview`, `offered`, `hired` or `rejected`, one step at a time |
| POST | `/api/company/applications/{id}/notes` | Private note |
| GET | `/api/company/jobs/{id}/suggested?k=` | Opted in seekers who have not applied, as anonymous cards |
| POST | `/api/company/jobs/{id}/contact` | `anon_id`, `message`; one request per seeker per job |
| GET | `/api/company/contact-requests` | Sent requests; accepted ones include the profile |
| POST | `/api/company/contact-requests/{id}/invite` | Invite an accepted contact to apply |
| GET | `/api/company/candidates/{id}` | Full profile, only for applicants and accepted contacts |

A job body uses these fields: `title`, `description`, `required_skills`, `preferred_skills`, `min_years`, `location`, `remote`, `employment_type` (full_time, part_time, contract, internship), `openings`, `top_k`, `closing_date`. When `required_skills` is left out, skills are extracted from the description.

## Admin

| Method | Path | Description |
|---|---|---|
| GET | `/api/admin/overview` | Platform counts and recent audit entries |
| GET | `/api/admin/companies?status=` | Companies with contact email and job count |
| POST | `/api/admin/companies/{id}/verify` and `/reject` | Verification |
| GET | `/api/admin/users?role=&q=&suspended=&offset=&limit=` | Every account |
| POST | `/api/admin/users/{id}/suspend` and `/restore` | Admin accounts cannot be suspended |
| GET | `/api/admin/seekers/{id}` | Read only seeker profile with CV and applications |
| GET | `/api/admin/jobs` and `/api/admin/applications` | Read only lists with filters and paging |
| GET | `/api/admin/duplicates?threshold=` | Groups of similar CVs with the shared passage |
| POST | `/api/admin/duplicates/dismiss` | `{"signature": "12,40"}` marks a group as not duplicates |
| GET, POST | `/api/admin/taxonomy` | Read the taxonomy and edit log; post `{"op": ..., "payload": {...}}` with op `add_skill`, `add_alias`, `add_related`, `remove_related`, `add_prerequisite` or `remove_prerequisite` |
| POST | `/api/admin/taxonomy/cycle-check` | `before`, `after`: the DFS trace that decides whether a new prerequisite creates a cycle |
| POST | `/api/admin/seed` | `candidates`, `vacancies`, `reset`; loads demo data |
| GET | `/api/admin/audit?action=&offset=&limit=` | Audit log |

## Simulation Lab and benchmarks (admin)

| Method | Path | Description |
|---|---|---|
| GET | `/api/lab/algorithms` | Algorithms with pseudocode, complexity and example input |
| POST | `/api/lab/run/{algorithm_id}` | `{"input": {...}}` returns the result and every trace event with its panels |
| GET | `/api/lab/examples/{algorithm_id}` | Lab input built from the current dataset |
| POST | `/api/lab/scenarios/matching` | Gale-Shapley against Edmonds-Karp on current data |
| POST | `/api/lab/scenarios/team` | `{"required_skills": [...]}` set cover team, exact and greedy |
| GET | `/api/lab/walkthrough/options?kind=seeker\|company&q=` | Seekers with a CV, or jobs, to pick for a walkthrough |
| POST | `/api/lab/walkthrough/seeker` | `candidate_id`, `k`, optional `job_id`: the seeker's top k jobs stage by stage |
| POST | `/api/lab/walkthrough/company` | `job_id`, optional `k` and `application_id`: ranked applicants and the suggested pool stage by stage |
| GET | `/api/lab/walkthrough/duplicates` | Groups of similar CVs |
| POST | `/api/lab/walkthrough/duplicates` | `signature`: fingerprints, shared passage and union find for one group |
| GET | `/api/benchmarks/experiments` | Available experiments |
| POST | `/api/benchmarks/run` | `{"experiment": "topk_vs_sort", "sizes": [1000, 5000], "repeats": 3}` |

## Errors

Errors carry a `detail` message: 401 without a valid token, 403 for the wrong role or a suspended account, 404 for unknown or foreign ids, 409 for a rule conflict (applying twice, publishing before verification, a move the status flow does not allow), 413 for oversized uploads, 422 for invalid input, 429 after too many failed sign ins.
