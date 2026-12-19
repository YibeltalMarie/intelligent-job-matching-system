import { useState } from "react";
import { Link } from "react-router-dom";
import { seeker } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { Avatar, Button, ButtonLink, Callout, Card, EmptyState, ErrorCallout, Loading, PageHeader, StatusBadge, timeAgo, useAsync, useToast } from "../../components/ui";

export default function Requests() {
  const { user } = useAuth();
  const { data, error, loading, reload } = useAsync(seeker.contacts, []);
  const [busy, setBusy] = useState<number | null>(null);
  const toast = useToast();
  const respond = async (id: number, accept: boolean) => {
    setBusy(id);
    try {
      await seeker.respond(id, accept);
      toast(accept ? "Contact accepted. The company can now see your profile." : "Request declined");
      reload();
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setBusy(null);
    }
  };
  return (
    <>
      <PageHeader title="Contact requests" description="Companies that found you in their suggested candidates. They see your full profile only if you accept." />
      {!user?.seeker?.open_to_offers && (
        <div style={{ marginBottom: 16 }}>
          <Callout>
            Open to offers is off, so companies cannot find you right now. <Link to="/seeker/profile">Turn it on in Settings.</Link>
          </Callout>
        </div>
      )}
      <ErrorCallout error={error} />
      {loading ? (
        <Loading />
      ) : !data?.length ? (
        <Card>
          <EmptyState icon="mail" title="No contact requests yet">
            When a company wants to reach you about a job, the request appears here.
          </EmptyState>
        </Card>
      ) : (
        <div className="stack">
          {data.map((r) => (
            <Card key={r.id}>
              <div className="row-12" style={{ alignItems: "flex-start" }}>
                <Avatar name={r.company} />
                <div className="stack-8" style={{ flex: 1, minWidth: 0 }}>
                  <div className="row">
                    <span className="strong">{r.company}</span>
                    <span className="secondary">about {r.job.title}</span>
                    <StatusBadge kind="contact" status={r.status} />
                  </div>
                  {r.message && <p className="secondary">“{r.message}”</p>}
                  <span className="t-caption muted">{timeAgo(r.created_at)} · requests expire after 14 days</span>
                  {r.invited && (
                    <Callout tone="success">
                      {r.company} invites you to apply. <Link to={`/seeker/jobs/${r.job.id}`}>Open the job</Link>
                    </Callout>
                  )}
                </div>
                {r.status === "sent" ? (
                  <div className="row">
                    <Button size="sm" onClick={() => respond(r.id, false)} disabled={busy === r.id}>
                      Decline
                    </Button>
                    <Button size="sm" variant="primary" onClick={() => respond(r.id, true)} busy={busy === r.id}>
                      Accept
                    </Button>
                  </div>
                ) : (
                  r.job.status === "open" && <ButtonLink size="sm" to={`/seeker/jobs/${r.job.id}`}>View job</ButtonLink>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
