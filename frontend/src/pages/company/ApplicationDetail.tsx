import { useState } from "react";
import { useParams } from "react-router-dom";
import { company, type AppStatus } from "../../api";
import { MatchExplain } from "../../components/MatchExplain";
import { Avatar, Button, Callout, Card, ConfirmModal, ErrorCallout, Loading, PageHeader, SkillChips, StatusBadge, fmtDate, label, timeAgo, useAsync, useToast, years } from "../../components/ui";

const MOVE_LABEL: Partial<Record<AppStatus, string>> = {
  shortlisted: "Shortlist",
  interview: "Move to interview",
  offered: "Make an offer",
  hired: "Mark as hired",
  rejected: "Reject",
};

export default function ApplicationDetail() {
  const id = Number(useParams().id);
  const { data, error, loading, setData } = useAsync(() => company.application(id), [id]);
  const [moving, setMoving] = useState<AppStatus | null>(null);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const toast = useToast();

  if (loading) return <Loading rows={6} />;
  if (error || !data) return <ErrorCallout error={error ?? "Application not found"} />;
  const anon = !data.applicant.candidate_id;

  const move = async (status: AppStatus) => {
    const r = await company.setStatus(data.id, status);
    setData({ ...data, status: r.status, next_statuses: r.next_statuses });
    toast(`Status changed to ${status}. The candidate is notified.`);
  };

  return (
    <>
      <PageHeader
        crumbs={[{ label: "Jobs", to: "/company/jobs" }, { label: data.job.title, to: `/company/jobs/${data.job.id}` }, { label: data.applicant.name }]}
        title={
          <div className="row-12">
            <Avatar name={data.applicant.name} size="lg" anon={anon} />
            <div>
              <h1>{data.applicant.name}</h1>
              <p className="secondary">
                {data.applicant.headline ?? "No headline"} · applied {timeAgo(data.applied_at)} for {data.job.title}
              </p>
            </div>
          </div>
        }
        actions={
          <>
            <StatusBadge kind="app" status={data.status} />
            {data.next_statuses.map((s) =>
              s === "rejected" ? (
                <Button key={s} variant="danger" onClick={() => setMoving(s)}>
                  {MOVE_LABEL[s]}
                </Button>
              ) : (
                <Button key={s} variant="primary" icon="check" onClick={() => setMoving(s)}>
                  {MOVE_LABEL[s] ?? label(s)}
                </Button>
              ),
            )}
          </>
        }
      />
      <div className="split">
        <div className="stack">
          {anon && <Callout>This person deleted their account. The application stays, without name, contact details or CV.</Callout>}
          {!anon && (
            <Card title="Contact and profile">
              <dl className="dl">
                <dt>Email</dt>
                <dd>{data.applicant.email ? <a href={`mailto:${data.applicant.email}`}>{data.applicant.email}</a> : "–"}</dd>
                <dt>Phone</dt>
                <dd>{data.applicant.phone ?? "–"}</dd>
                <dt>Location</dt>
                <dd>{data.applicant.location ?? "–"}</dd>
                <dt>Experience</dt>
                <dd>{years(data.years_experience)} (from the CV sent)</dd>
              </dl>
            </Card>
          )}
          {data.cover_note && (
            <Card title="Note from the candidate">
              <p className="prose">{data.cover_note}</p>
            </Card>
          )}
          <Card title="Skills in the CV sent" subtitle={`${data.skills.length} skills`}>
            <SkillChips skills={data.skills} />
          </Card>
          {data.cv_text && (
            <Card title="CV sent with the application" subtitle={`Snapshot from ${fmtDate(data.applied_at, true)}`}>
              <div className="cv-box">{data.cv_text}</div>
            </Card>
          )}
        </div>
        <div className="stack">
          <Card title="Match for this job">
            <MatchExplain match={data.match} learningPath={data.learning_path} />
          </Card>
          <Card title="Private notes" subtitle="Only your company sees these.">
            <div className="stack-12">
              {data.notes.length === 0 && <p className="t-small muted">No notes yet.</p>}
              {data.notes.map((n) => (
                <div key={n.id} className="stack-8" style={{ gap: 2, paddingBottom: 10, borderBottom: "1px solid var(--border-default)" }}>
                  <p className="t-small" style={{ whiteSpace: "pre-wrap" }}>
                    {n.text}
                  </p>
                  <span className="t-caption muted">{fmtDate(n.created_at, true)}</span>
                </div>
              ))}
              <form
                className="stack-8"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!note.trim()) return;
                  setSaving(true);
                  try {
                    const n = await company.addNote(data.id, note.trim());
                    setData({ ...data, notes: [...data.notes, n] });
                    setNote("");
                  } catch (err) {
                    toast((err as Error).message, true);
                  } finally {
                    setSaving(false);
                  }
                }}
              >
                <textarea className="textarea" rows={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note for your team" />
                <div>
                  <Button size="sm" type="submit" busy={saving} icon="plus" disabled={!note.trim()}>
                    Add note
                  </Button>
                </div>
              </form>
            </div>
          </Card>
        </div>
      </div>
      {moving && (
        <ConfirmModal
          title={moving === "rejected" ? "Reject this application?" : `${MOVE_LABEL[moving]}?`}
          confirm={MOVE_LABEL[moving] ?? "Confirm"}
          tone={moving === "rejected" ? "danger" : "primary"}
          onClose={() => setMoving(null)}
          onConfirm={() => move(moving)}
        >
          {moving === "rejected" ? "Rejected is final. " : moving === "hired" ? "Hired is final. " : ""}
          {data.applicant.name} gets a notification about the new status.
        </ConfirmModal>
      )}
    </>
  );
}
