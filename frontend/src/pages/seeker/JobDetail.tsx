import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { seeker } from "../../api";
import { Icon } from "../../components/icons";
import { MatchExplain } from "../../components/MatchExplain";
import {
  Button,
  ButtonLink,
  Callout,
  Card,
  ErrorCallout,
  Field,
  Loading,
  Modal,
  PageHeader,
  SkillChips,
  StatusBadge,
  fmtDate,
  useAsync,
  useToast,
} from "../../components/ui";
import { JobMeta } from "./Matches";

export default function JobDetail() {
  const id = Number(useParams().id);
  const { data, error, loading, reload } = useAsync(() => seeker.job(id), [id]);
  const [applying, setApplying] = useState(false);

  if (loading) return <Loading rows={6} />;
  if (error || !data) return <ErrorCallout error={error ?? "Job not found"} />;
  const { job, match, learning_path, application } = data;

  return (
    <>
      <PageHeader
        crumbs={[{ label: "My matches", to: "/seeker" }, { label: job.title }]}
        title={job.title}
        description={
          <span className="row" style={{ gap: 6 }}>
            <Icon name="building" size={14} /> {job.company}
            {job.company_website && (
              <a href={job.company_website} target="_blank" rel="noreferrer" className="row" style={{ gap: 4 }}>
                website <Icon name="external" size={12} />
              </a>
            )}
          </span>
        }
        actions={
          application ? (
            <StatusBadge kind="app" status={application.status} />
          ) : data.can_apply ? (
            <Button variant="primary" icon="send" onClick={() => setApplying(true)}>
              Apply
            </Button>
          ) : job.status !== "open" ? (
            <StatusBadge kind="job" status={job.status} />
          ) : null
        }
      />
      <div className="split">
        <div className="stack">
          {application && (
            <Callout tone="success">
              You applied on {fmtDate(application.created_at)}. Current status: <b>{application.status}</b>. Track it in <Link to="/seeker/applications">My applications</Link>.
            </Callout>
          )}
          <Card>
            <div className="stack">
              <JobMeta job={job} />
              <div className="grid-2">
                <div className="stack-8">
                  <span className="t-overline">Required skills</span>
                  <SkillChips skills={job.required_skills} tone="brand" />
                </div>
                <div className="stack-8">
                  <span className="t-overline">Nice to have</span>
                  <SkillChips skills={job.preferred_skills} empty="Not specified" />
                </div>
              </div>
              <hr className="divider" style={{ margin: 0 }} />
              <div className="prose">{job.description}</div>
            </div>
          </Card>
        </div>
        <Card title="Your match" subtitle="Calculated from your active CV">
          {match ? (
            <MatchExplain match={match} learningPath={learning_path} />
          ) : (
            <p className="t-small muted">
              Upload your CV to see how well you match. <ButtonLink to="/seeker/cv" size="sm">Upload CV</ButtonLink>
            </p>
          )}
        </Card>
      </div>
      {applying && <ApplyModal jobId={job.id} title={job.title} company={job.company ?? ""} onClose={() => setApplying(false)} onDone={reload} />}
    </>
  );
}

function ApplyModal({ jobId, title, company, onClose, onDone }: { jobId: number; title: string; company: string; onClose: () => void; onDone: () => void }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const toast = useToast();
  return (
    <Modal
      title={`Apply for ${title}`}
      description={`${company} will see your profile and a copy of your current CV.`}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            busy={busy}
            icon="send"
            onClick={async () => {
              setBusy(true);
              try {
                await seeker.apply(jobId, note || undefined);
                toast("Application sent");
                onClose();
                onDone();
              } catch (e) {
                setError(e);
                setBusy(false);
              }
            }}
          >
            Send application
          </Button>
        </>
      }
    >
      <div className="stack">
        <ErrorCallout error={error} />
        <Field label="Short note (optional)" help="Up to 2000 characters.">
          <textarea className="textarea" rows={5} maxLength={2000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Why this role interests you" />
        </Field>
        <p className="t-small muted">If you upload a new CV later, this application keeps the CV you send now.</p>
      </div>
    </Modal>
  );
}
