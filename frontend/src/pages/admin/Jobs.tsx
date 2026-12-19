import { useState } from "react";
import { Link } from "react-router-dom";
import { admin } from "../../api";
import { Icon } from "../../components/icons";
import { Button, Card, EmptyState, ErrorCallout, Loading, PageHeader, SkillChips, StatusBadge, Tabs, fmtDate, useAsync } from "../../components/ui";

const PAGE = 25;

export default function Jobs() {
  const [tab, setTab] = useState<"jobs" | "applications">("jobs");
  return (
    <>
      <PageHeader title="Jobs and applications" description="A read only view of every job post and application on the platform." />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { value: "jobs", label: "Jobs" },
          { value: "applications", label: "Applications" },
        ]}
      />
      {tab === "jobs" ? <JobList /> : <ApplicationList />}
    </>
  );
}

function Pager({ offset, total, onChange }: { offset: number; total: number; onChange: (o: number) => void }) {
  return (
    <div className="row-between" style={{ padding: "12px 20px", borderTop: "1px solid var(--border-default)" }}>
      <span className="t-small muted">
        {total ? offset + 1 : 0} to {Math.min(offset + PAGE, total)} of {total}
      </span>
      <div className="row">
        <Button size="sm" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - PAGE))}>
          Previous
        </Button>
        <Button size="sm" disabled={offset + PAGE >= total} onClick={() => onChange(offset + PAGE)}>
          Next
        </Button>
      </div>
    </div>
  );
}

function JobList() {
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const { data, error, loading } = useAsync(() => admin.jobs({ status: status || undefined, q: query || undefined, offset, limit: PAGE }), [status, query, offset]);
  return (
    <Card flush>
      <div className="card-header">
        <form
          className="input-icon"
          style={{ flex: 1 }}
          onSubmit={(e) => {
            e.preventDefault();
            setOffset(0);
            setQuery(q);
          }}
        >
          <Icon name="search" size={16} />
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by title or company" />
        </form>
        <select
          className="select"
          style={{ width: 160 }}
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setOffset(0);
          }}
        >
          <option value="">All statuses</option>
          <option value="open">Open</option>
          <option value="draft">Draft</option>
          <option value="closed">Closed</option>
        </select>
      </div>
      <ErrorCallout error={error} />
      {loading ? (
        <div style={{ padding: 20 }}>
          <Loading />
        </div>
      ) : !data?.items.length ? (
        <EmptyState icon="briefcase" title="No jobs found" />
      ) : (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Job</th>
                  <th>Status</th>
                  <th>Required skills</th>
                  <th className="right">Applicants</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((j) => (
                  <tr key={j.id}>
                    <td>
                      <div className="strong">{j.title}</div>
                      <div className="t-small muted">{j.company}</div>
                    </td>
                    <td>
                      <StatusBadge kind="job" status={j.status} />
                    </td>
                    <td style={{ maxWidth: 340 }}>
                      <SkillChips skills={j.required_skills} max={4} />
                    </td>
                    <td className="right">{j.applicants}</td>
                    <td className="t-small muted nowrap">{fmtDate(j.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager offset={offset} total={data.total} onChange={setOffset} />
        </>
      )}
    </Card>
  );
}

function ApplicationList() {
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const { data, error, loading } = useAsync(() => admin.applications({ status: status || undefined, offset, limit: PAGE }), [status, offset]);
  return (
    <Card flush>
      <div className="card-header">
        <span className="spacer" />
        <select
          className="select"
          style={{ width: 180 }}
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setOffset(0);
          }}
        >
          <option value="">All statuses</option>
          {["applied", "viewed", "shortlisted", "interview", "offered", "hired", "rejected", "withdrawn"].map((s) => (
            <option key={s} value={s}>
              {s.charAt(0).toUpperCase() + s.slice(1)}
            </option>
          ))}
        </select>
      </div>
      <ErrorCallout error={error} />
      {loading ? (
        <div style={{ padding: 20 }}>
          <Loading />
        </div>
      ) : !data?.items.length ? (
        <EmptyState icon="inbox" title="No applications found" />
      ) : (
        <>
          <table className="table">
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Job</th>
                <th>Status</th>
                <th>Applied</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((a) => (
                <tr key={a.id}>
                  <td>{a.candidate_id ? <Link to={`/admin/seekers/${a.candidate_id}`}>{a.candidate}</Link> : <span className="muted">{a.candidate}</span>}</td>
                  <td>
                    <div>{a.job}</div>
                    <div className="t-small muted">{a.company}</div>
                  </td>
                  <td>
                    <StatusBadge kind="app" status={a.status} />
                  </td>
                  <td className="t-small muted nowrap">{fmtDate(a.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager offset={offset} total={data.total} onChange={setOffset} />
        </>
      )}
    </Card>
  );
}
