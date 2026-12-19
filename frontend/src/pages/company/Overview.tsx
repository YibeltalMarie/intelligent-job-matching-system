import { useNavigate } from "react-router-dom";
import { company, type AppStatus } from "../../api";
import { Avatar, ButtonLink, Callout, Card, EmptyState, ErrorCallout, Loading, PageHeader, StatCard, StatusBadge, label, timeAgo, useAsync } from "../../components/ui";

const PIPELINE: AppStatus[] = ["applied", "viewed", "shortlisted", "interview", "offered", "hired", "rejected", "withdrawn"];

export default function Overview() {
  const { data, error, loading } = useAsync(company.overview, []);
  const navigate = useNavigate();
  if (loading) return <Loading rows={6} />;
  if (error || !data) return <ErrorCallout error={error} />;
  const max = Math.max(1, ...Object.values(data.by_status).map((v) => v ?? 0));
  const pending = data.company.status !== "verified";

  return (
    <>
      <PageHeader
        title={data.company.name}
        description="Your jobs, the people who applied and what needs your attention."
        actions={<ButtonLink to="/company/jobs/new" variant="primary" icon="plus">Post a job</ButtonLink>}
      />
      {pending && (
        <div style={{ marginBottom: 16 }}>
          <Callout tone={data.company.status === "rejected" ? "danger" : "warning"}>
            {data.company.status === "rejected"
              ? "An administrator did not verify your company. Contact the administrator to sort it out."
              : "An administrator is reviewing your company. You can prepare job drafts now and publish them once you are verified."}
          </Callout>
        </div>
      )}
      <div className="stack-24">
        <div className="grid-4">
          <StatCard label="Open jobs" value={data.jobs.open ?? 0} help={`${data.jobs.draft ?? 0} drafts, ${data.jobs.closed ?? 0} closed`} icon="briefcase" to="/company/jobs" />
          <StatCard label="Applications" value={data.applications} help="Across all your jobs" icon="users" />
          <StatCard label="Awaiting review" value={data.awaiting_review} help="Applied and not opened yet" icon="inbox" />
          <StatCard label="Contact requests" value={data.pending_contacts} help="Waiting for a reply" icon="mail" to="/company/requests" />
        </div>
        <div className="grid-2">
          <Card title="Hiring pipeline" subtitle="Applications by status">
            <div className="stack-8">
              {PIPELINE.map((s) => (
                <div key={s} className="hbar">
                  <span className="secondary">{label(s)}</span>
                  <div className="track">
                    <span style={{ width: `${((data.by_status[s] ?? 0) / max) * 100}%` }} />
                  </div>
                  <span className="right strong">{data.by_status[s] ?? 0}</span>
                </div>
              ))}
            </div>
          </Card>
          <Card title="Recent applications" flush>
            {data.recent.length === 0 ? (
              <EmptyState icon="users" title="No applications yet">
                Publish a job and applicants will show up here, ranked for you.
              </EmptyState>
            ) : (
              <table className="table">
                <tbody>
                  {data.recent.map((a) => (
                    <tr key={a.id} className="clickable" onClick={() => navigate(`/company/applications/${a.id}`)}>
                      <td>
                        <div className="row-12">
                          <Avatar name={a.name} anon={!a.candidate_id} />
                          <div>
                            <div className="strong">{a.name}</div>
                            <div className="t-small muted">{a.job}</div>
                          </div>
                        </div>
                      </td>
                      <td>
                        <StatusBadge kind="app" status={a.status} />
                      </td>
                      <td className="t-small muted right nowrap">{timeAgo(a.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
