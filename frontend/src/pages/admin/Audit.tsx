import { useState } from "react";
import { admin } from "../../api";
import { Button, Card, EmptyState, ErrorCallout, Loading, PageHeader, fmtDate, useAsync } from "../../components/ui";
import { describeAudit } from "./Overview";

const PAGE = 50;
const ACTIONS = [
  "sign_in",
  "register",
  "company_verified",
  "company_rejected",
  "user_suspend",
  "user_restore",
  "application_status",
  "job_create",
  "job_publish",
  "job_close",
  "taxonomy_edit",
  "duplicates_dismiss",
  "delete_account",
  "seed",
];

export default function Audit() {
  const [action, setAction] = useState("");
  const [offset, setOffset] = useState(0);
  const { data, error, loading } = useAsync(() => admin.audit({ action: action || undefined, offset, limit: PAGE }), [action, offset]);
  return (
    <>
      <PageHeader title="Audit log" description="Who did what and when: sign ins, verifications, suspensions, status changes and taxonomy edits." />
      <Card flush>
        <div className="card-header">
          <span className="spacer" />
          <select
            className="select"
            style={{ width: 240 }}
            value={action}
            onChange={(e) => {
              setAction(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All actions</option>
            {ACTIONS.map((a) => (
              <option key={a} value={a}>
                {describeAudit({ action: a } as never)}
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
          <EmptyState icon="list" title="No entries" />
        ) : (
          <>
            <table className="table">
              <thead>
                <tr>
                  <th>When</th>
                  <th>Who</th>
                  <th>What</th>
                  <th>Target</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((a) => (
                  <tr key={a.id}>
                    <td className="t-small muted nowrap">{fmtDate(a.created_at, true)}</td>
                    <td className="t-small">{a.actor ?? "System"}</td>
                    <td className="t-small">{describeAudit(a)}</td>
                    <td className="mono">{a.target ?? "–"}</td>
                    <td className="mono t-caption secondary" style={{ maxWidth: 320, wordBreak: "break-word" }}>
                      {Object.keys(a.detail).length ? Object.entries(a.detail).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : String(v)}`).join(" · ") : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="row-between" style={{ padding: "12px 20px", borderTop: "1px solid var(--border-default)" }}>
              <span className="t-small muted">
                {offset + 1} to {Math.min(offset + PAGE, data.total)} of {data.total}
              </span>
              <div className="row">
                <Button size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
                  Previous
                </Button>
                <Button size="sm" disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>
                  Next
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </>
  );
}
