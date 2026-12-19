import { useState } from "react";
import { admin, type AppStatus, type AuditEntry, type SeedSummary } from "../../api";
import { Button, Callout, Card, ConfirmModal, ErrorCallout, Field, Loading, PageHeader, StatCard, label, timeAgo, useAsync } from "../../components/ui";

const STATUSES: AppStatus[] = ["applied", "viewed", "shortlisted", "interview", "offered", "hired", "rejected", "withdrawn"];

export function describeAudit(a: AuditEntry) {
  const words: Record<string, string> = {
    sign_in: "signed in",
    register: "registered",
    seed: "loaded demo data",
    company_verified: "verified a company",
    company_rejected: "rejected a company",
    user_suspend: "suspended a user",
    user_restore: "restored a user",
    taxonomy_edit: "edited the taxonomy",
    application_status: "changed an application status",
    job_create: "created a job",
    job_publish: "published a job",
    job_close: "closed a job",
    duplicates_dismiss: "dismissed a duplicate group",
    delete_account: "deleted their account",
    password_change: "changed their password",
  };
  return words[a.action] ?? label(a.action);
}

export default function Overview() {
  const { data, error, loading, reload } = useAsync(admin.overview, []);
  const [seed, setSeed] = useState({ candidates: 120, vacancies: 24 });
  const [confirming, setConfirming] = useState(false);
  const [summary, setSummary] = useState<SeedSummary | null>(null);

  if (loading) return <Loading rows={6} />;
  if (error || !data) return <ErrorCallout error={error} />;
  const appTotal = Object.values(data.applications).reduce((a, b) => a + (b ?? 0), 0);
  const max = Math.max(1, ...STATUSES.map((s) => data.applications[s] ?? 0));

  return (
    <>
      <PageHeader title="Overview" description="Platform activity, data health and the demo data controls." />
      <div className="stack-24">
        <div className="grid-4">
          <StatCard label="Job seekers" value={data.users.seeker ?? 0} help={`${data.seekers_with_cv} with a CV · ${data.open_to_offers} open to offers`} icon="users" to="/admin/users" />
          <StatCard
            label="Companies"
            value={data.users.company ?? 0}
            help={data.companies.pending ? `${data.companies.pending} waiting for verification` : "All verified"}
            icon="building"
            to="/admin/companies"
          />
          <StatCard label="Open jobs" value={data.jobs.open ?? 0} help={`${data.jobs.draft ?? 0} drafts · ${data.jobs.closed ?? 0} closed`} icon="briefcase" to="/admin/jobs" />
          <StatCard label="Applications" value={appTotal} help={`${data.suspended} suspended accounts`} icon="inbox" />
        </div>
        <div className="grid-2">
          <Card title="Applications by status">
            <div className="stack-8">
              {STATUSES.map((s) => (
                <div key={s} className="hbar">
                  <span className="secondary">{label(s)}</span>
                  <div className="track">
                    <span style={{ width: `${((data.applications[s] ?? 0) / max) * 100}%` }} />
                  </div>
                  <span className="right strong">{data.applications[s] ?? 0}</span>
                </div>
              ))}
            </div>
          </Card>
          <Card title="Recent activity" subtitle="From the audit log">
            <div className="stack-12">
              {data.recent_activity.length === 0 && <p className="t-small muted">No activity yet.</p>}
              {data.recent_activity.map((a) => (
                <div key={a.id} className="row-between t-small">
                  <span>
                    <span className="strong">{a.actor ?? "System"}</span> <span className="secondary">{describeAudit(a)}</span>
                  </span>
                  <span className="muted nowrap">{timeAgo(a.created_at)}</span>
                </div>
              ))}
            </div>
          </Card>
        </div>
        <div className="grid-2">
          <Card title="Demo data" subtitle="Replaces every company, job seeker, job and application. Admin accounts, the audit log and taxonomy edits stay.">
            <div className="stack">
              <div className="form-grid">
                <Field label="Job seekers">
                  <input className="input" type="number" min={10} max={600} value={seed.candidates} onChange={(e) => setSeed({ ...seed, candidates: Number(e.target.value) })} />
                </Field>
                <Field label="Jobs">
                  <input className="input" type="number" min={3} max={120} value={seed.vacancies} onChange={(e) => setSeed({ ...seed, vacancies: Number(e.target.value) })} />
                </Field>
              </div>
              <div>
                <Button variant="danger" icon="layers" onClick={() => setConfirming(true)}>
                  Reset and load demo data
                </Button>
              </div>
              {summary && (
                <Callout tone="success">
                  Loaded {summary.companies} companies, {summary.seekers} job seekers, {summary.jobs} jobs and {summary.applications} applications. Demo logins: {summary.logins.seeker},{" "}
                  {summary.logins.company} and {summary.logins.pending_company}, password <b>{summary.logins.password}</b>.
                </Callout>
              )}
            </div>
          </Card>
          <Card title="Matching engine">
            <dl className="dl">
              <dt>Skills</dt>
              <dd>{data.skills}</dd>
              <dt>Related links</dt>
              <dd>{data.related_edges} (Dijkstra graph)</dd>
              <dt>Prerequisites</dt>
              <dd>{data.prerequisite_edges} (topological sort)</dd>
              <dt>Semantic model</dt>
              <dd>{data.semantic_backend}</dd>
            </dl>
          </Card>
        </div>
      </div>
      {confirming && (
        <ConfirmModal
          title="Reset all data?"
          confirm="Reset and load"
          tone="danger"
          onClose={() => setConfirming(false)}
          onConfirm={async () => {
            setSummary(await admin.seed({ ...seed, reset: true }));
            reload();
          }}
        >
          Every company, job seeker, job, application and contact request is deleted and replaced with generated demo data. This cannot be undone.
        </ConfirmModal>
      )}
    </>
  );
}
