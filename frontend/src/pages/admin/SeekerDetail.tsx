import { useParams } from "react-router-dom";
import { admin } from "../../api";
import { Avatar, Badge, Card, ErrorCallout, Loading, PageHeader, SkillChips, StatusBadge, fmtDate, useAsync, years } from "../../components/ui";

export default function SeekerDetail() {
  const id = Number(useParams().id);
  const { data, error, loading } = useAsync(() => admin.seeker(id), [id]);
  if (loading) return <Loading rows={5} />;
  if (error || !data) return <ErrorCallout error={error ?? "Seeker not found"} />;
  return (
    <>
      <PageHeader
        crumbs={[{ label: "Users", to: "/admin/users" }, { label: data.name }]}
        title={
          <div className="row-12">
            <Avatar name={data.name} size="lg" />
            <div>
              <h1>{data.name}</h1>
              <p className="secondary">
                {data.headline ?? "No headline"} · {data.email}
              </p>
            </div>
          </div>
        }
        actions={<Badge tone="neutral">Read only</Badge>}
      />
      <div className="split">
        <div className="stack">
          <Card title="Skills">
            <SkillChips skills={data.skills} />
          </Card>
          <Card title="Active CV" subtitle={data.cv_filename ? `${data.cv_filename} · ${fmtDate(data.cv_updated_at)}` : "No CV uploaded"}>
            {data.cv_text ? <div className="cv-box">{data.cv_text}</div> : <p className="t-small muted">This seeker has not uploaded a CV.</p>}
          </Card>
        </div>
        <div className="stack">
          <Card title="Profile">
            <dl className="dl">
              <dt>Location</dt>
              <dd>{data.location ?? "–"}</dd>
              <dt>Experience</dt>
              <dd>{years(data.years_experience)}</dd>
              <dt>Open to offers</dt>
              <dd>{data.open_to_offers ? "Yes" : "No"}</dd>
              <dt>Joined</dt>
              <dd>{fmtDate(data.created_at)}</dd>
            </dl>
          </Card>
          <Card title="Applications" flush>
            {data.applications.length === 0 ? (
              <p className="t-small muted" style={{ padding: 20 }}>
                No applications.
              </p>
            ) : (
              <table className="table">
                <tbody>
                  {data.applications.map((a) => (
                    <tr key={a.id}>
                      <td>
                        <div className="strong t-small">{a.job}</div>
                        <div className="t-caption muted">{a.company}</div>
                      </td>
                      <td className="right">
                        <StatusBadge kind="app" status={a.status} />
                      </td>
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
