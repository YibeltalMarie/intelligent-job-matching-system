import { useState } from "react";
import { admin, type CompanyStatus } from "../../api";
import { Avatar, Badge, Button, Card, EmptyState, ErrorCallout, Loading, PageHeader, StatusBadge, Tabs, fmtDate, useAsync, useToast } from "../../components/ui";

export default function Companies() {
  const [tab, setTab] = useState<"pending" | CompanyStatus | "all">("pending");
  const { data, error, loading, reload } = useAsync(() => admin.companies(), []);
  const [busy, setBusy] = useState<number | null>(null);
  const toast = useToast();
  const rows = data?.filter((c) => tab === "all" || c.status === tab) ?? [];
  const act = async (id: number, verify: boolean) => {
    setBusy(id);
    try {
      await (verify ? admin.verify(id) : admin.reject(id));
      toast(verify ? "Company verified. It can now publish jobs." : "Company rejected");
      reload();
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setBusy(null);
    }
  };
  const count = (s: CompanyStatus) => data?.filter((c) => c.status === s).length ?? 0;

  return (
    <>
      <PageHeader title="Companies" description="Verify new companies before their jobs go public." />
      <ErrorCallout error={error} />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { value: "pending", label: "Waiting", count: count("pending") },
          { value: "verified", label: "Verified", count: count("verified") },
          { value: "rejected", label: "Rejected", count: count("rejected") },
          { value: "all", label: "All", count: data?.length ?? 0 },
        ]}
      />
      <Card flush>
        {loading ? (
          <div style={{ padding: 20 }}>
            <Loading />
          </div>
        ) : rows.length === 0 ? (
          <EmptyState icon="building" title={tab === "pending" ? "No company is waiting" : "No companies here"}>
            {tab === "pending" ? "New company registrations appear here for verification." : ""}
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Company</th>
                  <th>Contact</th>
                  <th>Status</th>
                  <th className="right">Jobs</th>
                  <th>Registered</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <div className="row-12">
                        <Avatar name={c.name} />
                        <div>
                          <div className="strong">{c.name}</div>
                          <div className="t-small muted">
                            {c.website ? (
                              <a href={c.website} target="_blank" rel="noreferrer">
                                {c.website.replace(/^https?:\/\//, "")}
                              </a>
                            ) : (
                              "No website"
                            )}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="t-small">{c.email}</td>
                    <td>
                      <div className="row">
                        <StatusBadge kind="company" status={c.status} />
                        {c.suspended && <Badge tone="danger">Suspended</Badge>}
                      </div>
                    </td>
                    <td className="right">{c.jobs}</td>
                    <td className="t-small muted nowrap">{fmtDate(c.created_at)}</td>
                    <td className="right nowrap">
                      {c.status !== "verified" && (
                        <Button size="sm" variant="primary" icon="check" busy={busy === c.id} onClick={() => act(c.id, true)}>
                          Verify
                        </Button>
                      )}{" "}
                      {c.status === "pending" && (
                        <Button size="sm" variant="ghost" disabled={busy === c.id} onClick={() => act(c.id, false)}>
                          Reject
                        </Button>
                      )}
                    </td>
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
