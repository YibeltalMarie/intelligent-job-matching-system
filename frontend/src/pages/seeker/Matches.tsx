import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, seeker, type EmploymentType, type Job } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { Icon } from "../../components/icons";
import {
  Badge,
  ButtonLink,
  Card,
  EmptyState,
  ErrorCallout,
  Field,
  Loading,
  PageHeader,
  ScoreBar,
  Segmented,
  SkillChips,
  StatusBadge,
  employment,
  fmtDate,
  useAsync,
  years,
} from "../../components/ui";

export function JobMeta({ job }: { job: Pick<Job, "location" | "remote" | "employment_type" | "min_years" | "closing_date"> }) {
  return (
    <div className="job-meta">
        <span>
          <Icon name="map-pin" size={14} />
          {job.location ?? "Location not set"}
          {job.remote && " · Remote possible"}
        </span>
        <span>
          <Icon name="briefcase" size={14} />
          {employment(job.employment_type)}
        </span>
        <span>
          <Icon name="clock" size={14} />
          {job.min_years ? `${years(job.min_years)} or more` : "Open to graduates"}
        </span>
        {job.closing_date && (
          <span>
            <Icon name="info" size={14} />
            Closes {fmtDate(job.closing_date)}
          </span>
        )}
    </div>
  );
}

export default function Matches() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [k, setK] = useState("10");
  const [location, setLocation] = useState("");
  const [remote, setRemote] = useState(false);
  const [type, setType] = useState<"" | EmploymentType>("");
  const [applied, setApplied] = useState({ location: "", remote: false, type: "" as "" | EmploymentType });
  const { data, error, loading } = useAsync(
    () => seeker.matches({ k: Number(k), location: applied.location || undefined, remote: applied.remote || undefined, employment_type: applied.type || undefined }),
    [k, applied],
  );
  const noCv = error instanceof ApiError && error.status === 409;
  const profile = user?.seeker;

  return (
    <>
      <PageHeader
        title={`Your top matches${profile?.name ? `, ${profile.name.split(" ")[0]}` : ""}`}
        description="Open jobs ranked against your active CV. Every score shows the skills you have and the ones you are missing."
        actions={<ButtonLink to="/seeker/cv" icon="file">CV and skills</ButtonLink>}
      />
      {noCv ? (
        <Card>
          <EmptyState icon="upload" title="Upload your CV to see matched jobs" action={<ButtonLink to="/seeker/cv" variant="primary" icon="upload">Upload CV</ButtonLink>}>
            We read your skills and experience from the CV, then rank every open job against them.
          </EmptyState>
        </Card>
      ) : (
        <div className="split">
          <div className="stack">
            <Card>
              <form
                className="row-12"
                style={{ alignItems: "flex-end" }}
                onSubmit={(e) => {
                  e.preventDefault();
                  setApplied({ location, remote, type });
                }}
              >
                <Field label="Location" className="spacer">
                  <div className="input-icon">
                    <Icon name="map-pin" size={16} />
                    <input className="input" value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Any location" />
                  </div>
                </Field>
                <Field label="Employment type">
                  <select className="select" value={type} onChange={(e) => setType(e.target.value as EmploymentType | "")} style={{ minWidth: 150 }}>
                    <option value="">Any</option>
                    <option value="full_time">Full time</option>
                    <option value="part_time">Part time</option>
                    <option value="contract">Contract</option>
                    <option value="internship">Internship</option>
                  </select>
                </Field>
                <label className="check" style={{ height: 40 }}>
                  <input type="checkbox" checked={remote} onChange={(e) => setRemote(e.target.checked)} />
                  Remote only
                </label>
                <button className="btn secondary" type="submit">
                  Apply filters
                </button>
              </form>
            </Card>
            <Card
              flush
              title={
                <div className="row">
                  <h3>Top {k} jobs</h3>
                  {data && <span className="t-small muted">from {data.pool} open jobs</span>}
                </div>
              }
              actions={<Segmented value={k} onChange={setK} options={["5", "10", "20"].map((v) => ({ value: v, label: `Top ${v}` }))} />}
            >
              {loading ? (
                <div style={{ padding: 20 }}>
                  <Loading rows={5} />
                </div>
              ) : error ? (
                <div style={{ padding: 20 }}>
                  <ErrorCallout error={error} />
                </div>
              ) : data && data.results.length === 0 ? (
                <EmptyState icon="search" title="No jobs match these filters">
                  Try another location or employment type, or clear the filters.
                </EmptyState>
              ) : (
                data?.results.map(({ job, match, application_status }, i) => (
                  <div key={job.id} className="job-card" onClick={() => navigate(`/seeker/jobs/${job.id}`)} role="link" tabIndex={0} onKeyDown={(e) => e.key === "Enter" && navigate(`/seeker/jobs/${job.id}`)}>
                    <span className="rank-pill">{i + 1}</span>
                    <span className="logo-sq">{(job.company ?? "?").charAt(0)}</span>
                    <div className="stack-8" style={{ flex: 1, minWidth: 0 }}>
                      <div className="row">
                        <span className="strong">{job.title}</span>
                        <span className="secondary">· {job.company}</span>
                        {application_status && <StatusBadge kind="app" status={application_status} />}
                      </div>
                      <JobMeta job={job} />
                      <div className="row" style={{ gap: 6 }}>
                        <SkillChips skills={match.matched_skills} tone="success" max={4} empty="" />
                        {match.missing_skills.slice(0, 3).map((s) => (
                          <Badge key={s.id} tone="danger">
                            {s.name}
                          </Badge>
                        ))}
                      </div>
                    </div>
                    <div style={{ width: 170 }}>
                      <ScoreBar score={match.score} />
                    </div>
                  </div>
                ))
              )}
            </Card>
          </div>
          <div className="stack">
            <Card title="Your profile" actions={<ButtonLink to="/seeker/profile" size="sm" variant="ghost">Edit</ButtonLink>}>
              <div className="stack-12">
                <dl className="dl">
                  <dt>Skills</dt>
                  <dd>{profile?.skills.length ?? 0} from your CV</dd>
                  <dt>Experience</dt>
                  <dd>{years(profile?.years_experience ?? 0)}</dd>
                  <dt>CV updated</dt>
                  <dd>{fmtDate(profile?.cv_updated_at)}</dd>
                  <dt>Open to offers</dt>
                  <dd>{profile?.open_to_offers ? <Badge tone="success">On</Badge> : <Badge>Off</Badge>}</dd>
                </dl>
                {!profile?.open_to_offers && (
                  <p className="t-small muted">Turn on Open to offers in Settings to let companies find you in their suggested candidates.</p>
                )}
              </div>
            </Card>
            <Card title="How ranking works">
              <p className="t-small secondary">
                Each job gets a score from five parts: meaning of the texts, shared keywords, the share of required skills you hold, how far your skills are from the missing ones on the
                skill graph, and your experience. A binary heap keeps the top {k} without sorting every job.
              </p>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
