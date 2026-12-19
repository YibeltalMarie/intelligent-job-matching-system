import { useParams } from "react-router-dom";
import { company } from "../../api";
import { Avatar, Card, ErrorCallout, Loading, PageHeader, SkillChips, fmtDate, useAsync, years } from "../../components/ui";

/** Full profile of a seeker who applied to this company or accepted its contact request. */
export default function CandidateProfile() {
  const id = Number(useParams().id);
  const { data, error, loading } = useAsync(() => company.candidate(id), [id]);
  if (loading) return <Loading rows={5} />;
  if (error || !data) return <ErrorCallout error={error ?? "Candidate not found"} />;
  return (
    <>
      <PageHeader
        crumbs={[{ label: "Contact requests", to: "/company/requests" }, { label: data.name }]}
        title={
          <div className="row-12">
            <Avatar name={data.name} size="lg" />
            <div>
              <h1>{data.name}</h1>
              <p className="secondary">{data.headline ?? "No headline"}</p>
            </div>
          </div>
        }
      />
      <div className="split">
        <div className="stack">
          <Card title="Skills">
            <SkillChips skills={data.skills} />
          </Card>
          {data.cv_text && (
            <Card title="Current CV" subtitle={`Updated ${fmtDate(data.cv_updated_at)}`}>
              <div className="cv-box">{data.cv_text}</div>
            </Card>
          )}
        </div>
        <Card title="Contact">
          <dl className="dl">
            <dt>Email</dt>
            <dd>{data.email ? <a href={`mailto:${data.email}`}>{data.email}</a> : "–"}</dd>
            <dt>Phone</dt>
            <dd>{data.phone ?? "–"}</dd>
            <dt>Location</dt>
            <dd>{data.location ?? "–"}</dd>
            <dt>Experience</dt>
            <dd>{years(data.years_experience)}</dd>
            <dt>Remote</dt>
            <dd>{data.remote_ok ? "Open to remote work" : "Prefers on site"}</dd>
          </dl>
        </Card>
      </div>
    </>
  );
}
