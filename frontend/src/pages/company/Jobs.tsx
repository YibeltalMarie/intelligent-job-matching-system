import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { company, type JobStatus } from "../../api";
import { Badge, ButtonLink, Card, EmptyState, ErrorCallout, Loading, PageHeader, SkillChips, StatusBadge, Tabs, employment, fmtDate, useAsync } from "../../components/ui";

export default function Jobs() {
  const { data, error, loading } = useAsync(() => company.jobs(), []);
  const [tab, setTab] = useState<"all" | JobStatus>("all");
  const navigate = useNavigate();
  const count = (s: JobStatus) => data?.filter((j) => j.status === s).length ?? 0;
  const rows = data?.filter((j) => tab === "all" || j.status === tab) ?? [];

  return (
    <>
      <PageHeader title="Jobs" description="Drafts, open and closed jobs. Open a job to see its ranked applicants." actions={<ButtonLink to="/company/jobs/new" variant="primary" icon="plus">Post a job</ButtonLink>} />
      <ErrorCallout error={error} />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { value: "all", label: "All", count: data?.length ?? 0 },
          { value: "open", label: "Open", count: count("open") },
          { value: "draft", label: "Drafts", count: count("draft") },
          { value: "closed", label: "Closed", count: count("closed") },
        ]}
      />
      <Card flush>
        {loading ? (
          <div style={{ padding: 20 }}>
            <Loading />
          </div>
        ) : rows.length === 0 ? (
          <EmptyState icon="briefcase" title="No jobs here yet" action={<ButtonLink to="/company/jobs/new" variant="primary" icon="plus">Post a job</ButtonLink>}>
            Post a job in the system format and the ranking does the first pass for you.
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Job</th>
                  <th>Status</th>
                  <th>Required skills</th>
                  <th className="right">Applicants</th>
                  <th>Closes</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((j) => (
                  <tr key={j.id} className="clickable" onClick={() => navigate(`/company/jobs/${j.id}`)}>
                    <td>
                      <div className="strong">{j.title}</div>
                      <div className="t-small muted">
                        {j.location ?? "No location"} · {employment(j.employment_type)}
                      </div>
                    </td>
                    <td>
                      <StatusBadge kind="job" status={j.status} />
                    </td>
                    <td style={{ maxWidth: 320 }}>
                      <SkillChips skills={j.required_skills} max={3} />
                    </td>
                    <td className="right">
                      <span className="strong">{j.applicants ?? 0}</span>
                      {(j.awaiting_review ?? 0) > 0 && (
                        <span style={{ marginLeft: 8 }}>
                          <Badge tone="info">{j.awaiting_review} new</Badge>
                        </span>
                      )}
                    </td>
                    <td className="t-small muted nowrap">{fmtDate(j.closing_date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
