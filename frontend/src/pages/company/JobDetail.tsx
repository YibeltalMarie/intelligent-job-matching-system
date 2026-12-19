import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { company, type Job, type SuggestedCard } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { Icon } from "../../components/icons";
import { ContribLegend } from "../../components/MatchExplain";
import {
  Avatar,
  Badge,
  Button,
  ButtonLink,
  Callout,
  Card,
  ConfirmModal,
  EmptyState,
  ErrorCallout,
  Field,
  Loading,
  Modal,
  PageHeader,
  ScoreBar,
  Segmented,
  SkillChips,
  StatusBadge,
  Tabs,
  fmtDate,
  timeAgo,
  useAsync,
  useToast,
  years,
} from "../../components/ui";
import { JobMeta } from "../seeker/Matches";

type Tab = "applicants" | "suggested" | "details";

export default function JobDetail() {
  const id = Number(useParams().id);
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as Tab) ?? "applicants";
  const { data: job, error, loading, reload, setData } = useAsync(() => company.job(id), [id]);
  const [confirm, setConfirm] = useState<"close" | "delete" | null>(null);
  const [publishing, setPublishing] = useState(false);
  const navigate = useNavigate();
  const toast = useToast();
  const { user } = useAuth();

  if (loading) return <Loading rows={6} />;
  if (error || !job) return <ErrorCallout error={error ?? "Job not found"} />;

  const publish = async () => {
    setPublishing(true);
    try {
      setData(await company.publish(job.id));
      toast("Job published. Job seekers can now see it in their matches.");
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setPublishing(false);
    }
  };

  return (
    <>
      <PageHeader
        crumbs={[{ label: "Jobs", to: "/company/jobs" }, { label: job.title }]}
        title={
          <div className="row-12">
            <h1>{job.title}</h1>
            <StatusBadge kind="job" status={job.status} />
          </div>
        }
        description={<JobMeta job={job} />}
        actions={
          <>
            {job.status !== "closed" && (
              <ButtonLink to={`/company/jobs/${job.id}/edit`} icon="edit">
                Edit
              </ButtonLink>
            )}
            {job.status === "draft" && (
              <>
                <Button variant="ghost" icon="trash" onClick={() => setConfirm("delete")}>
                  Delete
                </Button>
                <Button variant="primary" icon="send" busy={publishing} disabled={user?.company?.status !== "verified"} onClick={publish}>
                  Publish
                </Button>
              </>
            )}
            {job.status === "open" && (
              <Button variant="danger" onClick={() => setConfirm("close")}>
                Close job
              </Button>
            )}
          </>
        }
      />
      <Tabs
        value={tab}
        onChange={(t) => setParams({ tab: t }, { replace: true })}
        tabs={[
          { value: "applicants", label: "Applicants", count: job.applicants },
          { value: "suggested", label: "Suggested candidates" },
          { value: "details", label: "Job details" },
        ]}
      />
      {tab === "applicants" && <Applicants job={job} />}
      {tab === "suggested" && <Suggested job={job} />}
      {tab === "details" && <Details job={job} />}
      {confirm === "close" && (
        <ConfirmModal
          title="Close this job?"
          confirm="Close job"
          tone="danger"
          onClose={() => setConfirm(null)}
          onConfirm={async () => {
            await company.close(job.id);
            toast("Job closed");
            reload();
          }}
        >
          The job leaves every seeker's matches and stops taking applications. You can still update the applicants you have.
        </ConfirmModal>
      )}
      {confirm === "delete" && (
        <ConfirmModal
          title="Delete this draft?"
          confirm="Delete"
          tone="danger"
          onClose={() => setConfirm(null)}
          onConfirm={async () => {
            await company.deleteJob(job.id);
            toast("Draft deleted");
            navigate("/company/jobs");
          }}
        >
          The draft is removed permanently.
        </ConfirmModal>
      )}
    </>
  );
}

function Applicants({ job }: { job: Job }) {
  const [scope, setScope] = useState<"k" | "all">("k");
  const [showClosed, setShowClosed] = useState(false);
  const { data, error, loading } = useAsync(() => company.applicants(job.id, { all: scope === "all" || undefined, include_closed: showClosed || undefined }), [job.id, scope, showClosed]);
  const navigate = useNavigate();

  return (
    <Card
      flush
      title={
        <div className="row">
          <h3>{scope === "k" ? `Top ${job.top_k} applicants` : "All applicants"}</h3>
          {data && <span className="t-small muted">{data.algorithm}</span>}
        </div>
      }
      actions={
        <div className="row-12">
          <label className="check t-small">
            <input type="checkbox" checked={showClosed} onChange={(e) => setShowClosed(e.target.checked)} />
            Include rejected and withdrawn
          </label>
          <Segmented
            value={scope}
            onChange={setScope}
            options={[
              { value: "k", label: `Top ${job.top_k}` },
              { value: "all", label: "Full ranking" },
            ]}
          />
        </div>
      }
    >
      {loading ? (
        <div style={{ padding: 20 }}>
          <Loading />
        </div>
      ) : error ? (
        <div style={{ padding: 20 }}>
          <ErrorCallout error={error} />
        </div>
      ) : !data?.results.length ? (
        job.status === "draft" ? (
          <EmptyState icon="send" title="Publish the job to receive applicants">
            Drafts are not visible to job seekers.
          </EmptyState>
        ) : (
          <EmptyState icon="users" title="No applicants yet" action={<ButtonLink to={`/company/jobs/${job.id}?tab=suggested`} icon="sparkles">See suggested candidates</ButtonLink>}>
            While you wait, look at seekers who opted in to be found.
          </EmptyState>
        )
      ) : (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Candidate</th>
                  <th>Match score</th>
                  <th>Matched</th>
                  <th>Missing</th>
                  <th>Status</th>
                  <th>Applied</th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((a, i) => (
                  <tr key={a.application_id} className="clickable" onClick={() => navigate(`/company/applications/${a.application_id}`)}>
                    <td className="rank">{i + 1}</td>
                    <td>
                      <div className="row-12" style={{ flexWrap: "nowrap" }}>
                        <Avatar name={a.name} anon={!a.candidate_id} />
                        <div style={{ minWidth: 0 }}>
                          <div className="strong truncate">{a.name}</div>
                          <div className="t-small muted truncate">
                            {a.headline ?? "No headline"} · {years(a.years_experience)}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td style={{ width: 190 }}>
                      <ScoreBar score={a.match.score} />
                    </td>
                    <td style={{ maxWidth: 260 }}>
                      <SkillChips skills={a.match.matched_skills} tone="success" max={3} empty="None" />
                    </td>
                    <td style={{ maxWidth: 200 }}>
                      <SkillChips skills={a.match.missing_skills} tone="danger" max={2} empty="None" />
                    </td>
                    <td>
                      <StatusBadge kind="app" status={a.status} />
                    </td>
                    <td className="t-small muted nowrap">{timeAgo(a.applied_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="row-between" style={{ padding: "12px 20px", borderTop: "1px solid var(--border-default)" }}>
            <span className="t-small muted">
              {data.total_applicants} applied in total. Scores use the CV each person sent with the application.
            </span>
            <ContribLegend />
          </div>
        </>
      )}
    </Card>
  );
}

function Suggested({ job }: { job: Job }) {
  const { data, error, loading, reload } = useAsync(() => company.suggested(job.id), [job.id]);
  const [contacting, setContacting] = useState<SuggestedCard | null>(null);
  const [inviting, setInviting] = useState<number | null>(null);
  const { user } = useAuth();
  const toast = useToast();
  const verified = user?.company?.status === "verified";

  return (
    <div className="stack">
      <Callout icon="lock">
        These job seekers turned on Open to offers and have not applied. You see an anonymous ID, skills, experience, region and match score. Their name and CV open only if they accept your contact
        request.
      </Callout>
      {!verified && <Callout tone="warning">Contacting candidates opens after an administrator verifies your company.</Callout>}
      <ErrorCallout error={error} />
      {loading ? (
        <Loading />
      ) : !data?.results.length ? (
        <Card>
          <EmptyState icon="sparkles" title="No suggested candidates for this job">
            Nobody in the opt in pool matches yet. The pool grows as more seekers turn on Open to offers.
          </EmptyState>
        </Card>
      ) : (
        <>
          <span className="t-small muted">
            Top {data.k} of {data.pool} opted in seekers · {data.algorithm}
          </span>
          <div className="grid-2">
            {data.results.map((c) => (
              <Card key={c.anon_id}>
                <div className="stack-12">
                  <div className="row-12">
                    <Avatar name={c.profile?.name ?? "?"} anon={!c.profile} />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      {c.profile ? (
                        <Link to={`/company/candidates/${c.profile.candidate_id}`} className="strong">
                          {c.profile.name}
                        </Link>
                      ) : (
                        <span className="strong mono">{c.anon_id}</span>
                      )}
                      <div className="t-small muted">
                        {c.region ?? "Region not shared"} · {years(c.years_experience)}
                      </div>
                    </div>
                    {c.contact && <StatusBadge kind="contact" status={c.contact.status} />}
                  </div>
                  <ScoreBar score={c.match.score} />
                  <div className="stack-8">
                    <span className="t-overline">Matched for this job</span>
                    <SkillChips skills={c.match.matched_skills} tone="success" max={6} empty="None of the required skills" />
                  </div>
                  {c.match.missing_skills.length > 0 && (
                    <div className="stack-8">
                      <span className="t-overline">Missing</span>
                      <SkillChips skills={c.match.missing_skills} tone="danger" max={4} />
                    </div>
                  )}
                  <div className="row" style={{ justifyContent: "flex-end" }}>
                    {!c.contact ? (
                      <Button size="sm" variant="primary" icon="mail" disabled={!verified} onClick={() => setContacting(c)}>
                        Request contact
                      </Button>
                    ) : c.contact.status === "accepted" ? (
                      c.contact.invited ? (
                        <Badge tone="success" icon="check">
                          Invited to apply
                        </Badge>
                      ) : (
                        <Button
                          size="sm"
                          icon="send"
                          busy={inviting === c.contact.id}
                          onClick={async () => {
                            setInviting(c.contact!.id);
                            try {
                              await company.invite(c.contact!.id);
                              toast("Invitation sent");
                              reload();
                            } finally {
                              setInviting(null);
                            }
                          }}
                        >
                          Invite to apply
                        </Button>
                      )
                    ) : (
                      <span className="t-small muted">Request {c.contact.status}</span>
                    )}
                  </div>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
      {contacting && <ContactModal job={job} card={contacting} onClose={() => setContacting(null)} onDone={reload} />}
    </div>
  );
}

function ContactModal({ job, card, onClose, onDone }: { job: Job; card: SuggestedCard; onClose: () => void; onDone: () => void }) {
  const [message, setMessage] = useState(`Hello, your profile looks like a good fit for our ${job.title} role. Would you like to talk?`);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const toast = useToast();
  return (
    <Modal
      title={`Contact ${card.anon_id}`}
      description="The candidate sees your company name, the job and this message. They can accept or decline. Requests expire after 14 days."
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            icon="send"
            busy={busy}
            onClick={async () => {
              setBusy(true);
              try {
                await company.contact(job.id, card.anon_id, message);
                toast("Contact request sent");
                onClose();
                onDone();
              } catch (e) {
                setError(e);
                setBusy(false);
              }
            }}
          >
            Send request
          </Button>
        </>
      }
    >
      <div className="stack">
        <ErrorCallout error={error} />
        <Field label="Message">
          <textarea className="textarea" rows={4} maxLength={1000} value={message} onChange={(e) => setMessage(e.target.value)} />
        </Field>
      </div>
    </Modal>
  );
}

function Details({ job }: { job: Job }) {
  return (
    <div className="split">
      <Card title="Description">
        <div className="prose">{job.description}</div>
      </Card>
      <Card title="Format">
        <div className="stack">
          <div className="stack-8">
            <span className="t-overline">Required skills</span>
            <SkillChips skills={job.required_skills} tone="brand" />
          </div>
          <div className="stack-8">
            <span className="t-overline">Preferred skills</span>
            <SkillChips skills={job.preferred_skills} empty="Not specified" />
          </div>
          <dl className="dl">
            <dt>Openings</dt>
            <dd>{job.openings}</dd>
            <dt>Top k</dt>
            <dd>{job.top_k}</dd>
            <dt>Published</dt>
            <dd>{fmtDate(job.published_at)}</dd>
            <dt>Closing date</dt>
            <dd>{fmtDate(job.closing_date)}</dd>
          </dl>
          <span className="t-caption muted row" style={{ gap: 6 }}>
            <Icon name="info" size={12} /> Created {fmtDate(job.created_at)}
          </span>
        </div>
      </Card>
    </div>
  );
}
