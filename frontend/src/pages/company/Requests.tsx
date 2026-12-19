import { useState } from "react";
import { Link } from "react-router-dom";
import { company } from "../../api";
import { Avatar, Button, Card, EmptyState, ErrorCallout, Loading, PageHeader, StatusBadge, Tabs, timeAgo, useAsync, useToast } from "../../components/ui";

export default function Requests() {
  const { data, error, loading, reload } = useAsync(company.contacts, []);
  const [tab, setTab] = useState<"all" | "accepted" | "sent">("all");
  const [busy, setBusy] = useState<number | null>(null);
  const toast = useToast();
  const rows = data?.filter((r) => tab === "all" || r.status === tab) ?? [];
  return (
    <>
      <PageHeader title="Contact requests" description="Requests you sent to suggested candidates. An accepted request opens the full profile." />
      <ErrorCallout error={error} />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { value: "all", label: "All", count: data?.length ?? 0 },
          { value: "accepted", label: "Accepted", count: data?.filter((r) => r.status === "accepted").length ?? 0 },
          { value: "sent", label: "Waiting", count: data?.filter((r) => r.status === "sent").length ?? 0 },
        ]}
      />
      <Card flush>
        {loading ? (
          <div style={{ padding: 20 }}>
            <Loading />
          </div>
        ) : rows.length === 0 ? (
          <EmptyState icon="mail" title="No contact requests here">
            Open a job and use its Suggested candidates tab to reach seekers who opted in.
          </EmptyState>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Job</th>
                <th>Status</th>
                <th>Sent</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>
                    <div className="row-12">
                      <Avatar name={r.profile?.name ?? "?"} anon={!r.profile} />
                      {r.profile ? (
                        <div>
                          <Link to={`/company/candidates/${r.profile.candidate_id}`} className="strong">
                            {r.profile.name}
                          </Link>
                          <div className="t-small muted">{r.profile.email}</div>
                        </div>
                      ) : (
                        <span className="mono strong">{r.anon_id}</span>
                      )}
                    </div>
                  </td>
                  <td>
                    <Link to={`/company/jobs/${r.job.id}?tab=suggested`}>{r.job.title}</Link>
                  </td>
                  <td>
                    <StatusBadge kind="contact" status={r.status} />
                  </td>
                  <td className="t-small muted nowrap">{timeAgo(r.created_at)}</td>
                  <td className="right">
                    {r.status === "accepted" &&
                      (r.invited ? (
                        <span className="t-small muted">Invited to apply</span>
                      ) : (
                        <Button
                          size="sm"
                          icon="send"
                          busy={busy === r.id}
                          onClick={async () => {
                            setBusy(r.id);
                            try {
                              await company.invite(r.id);
                              toast("Invitation sent");
                              reload();
                            } finally {
                              setBusy(null);
                            }
                          }}
                        >
                          Invite to apply
                        </Button>
                      ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
