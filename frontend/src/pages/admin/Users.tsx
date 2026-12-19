import { useState } from "react";
import { Link } from "react-router-dom";
import { admin, type AdminUser, type Role } from "../../api";
import { Icon } from "../../components/icons";
import { Avatar, Badge, Button, Card, ConfirmModal, EmptyState, ErrorCallout, Loading, PageHeader, Segmented, fmtDate, timeAgo, useAsync, useToast } from "../../components/ui";

const PAGE = 25;

export default function Users() {
  const [role, setRole] = useState<"all" | Role>("all");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const { data, error, loading, reload } = useAsync(() => admin.users({ role: role === "all" ? undefined : role, q: query || undefined, offset, limit: PAGE }), [role, query, offset]);
  const [target, setTarget] = useState<AdminUser | null>(null);
  const toast = useToast();

  return (
    <>
      <PageHeader title="Users" description="Every account. Suspended accounts cannot sign in, and their jobs or profile are hidden." />
      <Card flush>
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <form
            className="input-icon"
            style={{ flex: 1, minWidth: 240 }}
            onSubmit={(e) => {
              e.preventDefault();
              setOffset(0);
              setQuery(q);
            }}
          >
            <Icon name="search" size={16} />
            <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name or email" />
          </form>
          <Segmented
            value={role}
            onChange={(r) => {
              setRole(r);
              setOffset(0);
            }}
            options={[
              { value: "all", label: "All" },
              { value: "seeker", label: "Job seekers" },
              { value: "company", label: "Companies" },
              { value: "admin", label: "Admins" },
            ]}
          />
        </div>
        <ErrorCallout error={error} />
        {loading ? (
          <div style={{ padding: 20 }}>
            <Loading />
          </div>
        ) : !data?.items.length ? (
          <EmptyState icon="users" title="No users found" />
        ) : (
          <>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Last sign in</th>
                    <th>Joined</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((u) => (
                    <tr key={u.id}>
                      <td>
                        <div className="row-12">
                          <Avatar name={u.name} />
                          <div>
                            <div className="strong">{u.name}</div>
                            <div className="t-small muted">{u.email}</div>
                          </div>
                        </div>
                      </td>
                      <td>
                        <Badge tone={u.role === "admin" ? "highlight" : u.role === "company" ? "info" : "neutral"}>{u.role === "seeker" ? "Job seeker" : u.role === "company" ? "Company" : "Admin"}</Badge>
                      </td>
                      <td>{u.suspended ? <Badge tone="danger">Suspended</Badge> : <Badge tone="success">Active</Badge>}</td>
                      <td className="t-small muted nowrap">{u.last_login_at ? timeAgo(u.last_login_at) : "Never"}</td>
                      <td className="t-small muted nowrap">{fmtDate(u.created_at)}</td>
                      <td className="right nowrap">
                        {u.candidate_id && (
                          <Link to={`/admin/seekers/${u.candidate_id}`} className="btn ghost sm">
                            View
                          </Link>
                        )}{" "}
                        {u.role !== "admin" && (
                          <Button size="sm" variant={u.suspended ? "secondary" : "ghost"} onClick={() => setTarget(u)}>
                            {u.suspended ? "Restore" : "Suspend"}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
      {target && (
        <ConfirmModal
          title={target.suspended ? `Restore ${target.name}?` : `Suspend ${target.name}?`}
          confirm={target.suspended ? "Restore" : "Suspend"}
          tone={target.suspended ? "primary" : "danger"}
          onClose={() => setTarget(null)}
          onConfirm={async () => {
            await (target.suspended ? admin.restore(target.id) : admin.suspend(target.id));
            toast(target.suspended ? "Account restored" : "Account suspended");
            reload();
          }}
        >
          {target.suspended
            ? "The account can sign in again and its jobs or profile become visible."
            : target.role === "company"
              ? "The company cannot sign in, and its jobs disappear from every seeker's matches. Its applicants keep read only access."
              : "The job seeker cannot sign in and disappears from suggested candidates."}
        </ConfirmModal>
      )}
    </>
  );
}
