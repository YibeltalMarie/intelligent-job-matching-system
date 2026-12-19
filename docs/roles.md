# Roles and permissions

The system has three roles. Each role signs in to its own area, and the backend checks the role and the owner on every request.

| Role | Who | Main goal |
|---|---|---|
| Job seeker | A person looking for work | Find the jobs that fit their CV and apply |
| Company | An employer, one login per company | Rank applicants and find suggested candidates for each job |
| Admin | The project team and the course instructor | Run the platform, keep the data clean, demonstrate the algorithms |

## Job seeker

* Registers, keeps one profile and one active CV. A new CV moves the previous one to the history.
* Reviews the skills read from the CV and corrects them.
* Sees the top k open jobs (5, 10 or 20) with the match score, matched and missing skills and a learning path.
* Applies once per job. The application keeps a snapshot of the CV.
* Withdraws while the status is Applied, Viewed or Shortlisted.
* Turns Open to offers on or off, and accepts or declines contact requests.
* Deletes the account. Applications stay with the company, anonymous.
* Never sees another seeker, applicant counts or rankings.

## Company

* Registers and waits for an admin to verify it. Until then it can only save drafts.
* Posts jobs in the system format, edits them, closes them. Jobs close on their own after the closing date.
* Sees the top k applicants per job, ranked on the CV each applicant sent, with the score breakdown.
* Moves an application one step at a time and writes private notes.
* Sees suggested candidates: opted in seekers who have not applied, shown as anonymous cards (ID, skills, years, region, score). The anonymous ID differs per company.
* Sends one contact request per seeker per job. An accepted request opens the full profile.
* Never sees another company's drafts, applicants, notes or requests.

## Admin

* Verifies or rejects companies, suspends and restores accounts.
* Reads every seeker, company, job and application.
* Runs the duplicate CV check and the taxonomy editor.
* Loads demo data and reads the audit log.
* Uses the Simulation Lab, scenarios and benchmarks, which are admin only.
* Cannot apply, post jobs or change a company's statuses and notes.

## Application statuses

Applied → Viewed → Shortlisted → Interview → Offered → Hired. The system sets Viewed when the company first opens the application. The company can reject at any step from Viewed to Offered. Hired, Rejected and Withdrawn are final.

## Contact requests

Sent → Accepted, Declined, or Expired after 14 days (`CONTACT_EXPIRY_DAYS`).

## Security

* bcrypt password hashes, signed tokens valid for 60 minutes.
* Role check on every endpoint and owner check on every job, application, note and request. A foreign record answers 404.
* Uploads are checked for type and size; only extracted text is stored.
* Five failed sign ins per minute per email, then a one minute wait.
* Sign ins, verifications, suspensions, status changes and taxonomy edits go to the audit log.
