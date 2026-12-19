import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { seeker, type AppStatus, type SeekerApplication } from "../../api";
import {
  Button,
  ButtonLink,
  Card,
  ConfirmModal,
  EmptyState,
  ErrorCallout,
  Loading,
  PageHeader,
  StatusBadge,
  Tabs,
  fmtDate,
  label,
  useAsync,
  useToast,
} from "../../components/ui";

const FLOW: AppStatus[] = ["applied", "viewed", "shortlisted", "interview", "offered", "hired"];
const WITHDRAWABLE = new Set<AppStatus>(["applied", "viewed", "shortlisted"]);

function Progress({ status }: { status: AppStatus }) {
  if (status === "rejected" || status === "withdrawn") return <span className="t-small muted">Closed as {status}</span>;
  const at = FLOW.indexOf(status);
  return (
    <div className="steps">
      {FLOW.map((s, i) => (
        <span key={s} className="row" style={{ gap: 6 }}>
          {i > 0 && <span className="sep" />}
          <span className={`step ${i < at ? "done" : i === at ? "current" : ""}`}>
            <i />
            {label(s)}
          </span>
        </span>
      ))}
    </div>
  );
}

export default function Applications() {
  const { data, error, loading, reload } = useAsync(seeker.applications, []);
  const [tab, setTab] = useState<"active" | "closed">("active");
  const [withdrawing, setWithdrawing] = useState<SeekerApplication | null>(null);
  const navigate = useNavigate();
  const toast = useToast();
  const active = data?.filter((a) => !["rejected", "withdrawn", "hired"].includes(a.status)) ?? [];
  const closed = data?.filter((a) => ["rejected", "withdrawn", "hired"].includes(a.status)) ?? [];
  const rows = tab === "active" ? active : closed;

  return (
    <>
      <PageHeader title="My applications" description="Every job you applied to and where it stands. Companies update the status as they review." />
      <ErrorCallout error={error} />
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { value: "active", label: "In progress", count: active.length },
          { value: "closed", label: "Finished", count: closed.length },
        ]}
      />
      <Card flush>
        {loading ? (
          <div style={{ padding: 20 }}>
            <Loading />
          </div>
        ) : rows.length === 0 ? (
          <EmptyState icon="briefcase" title={tab === "active" ? "No applications in progress" : "Nothing finished yet"} action={tab === "active" && <ButtonLink to="/seeker" variant="primary" icon="sparkles">See my matches</ButtonLink>}>
            {tab === "active" ? "Apply to a matched job and it will show up here." : "Hired, rejected and withdrawn applications show up here."}
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Job</th>
                  <th>Status</th>
                  <th>Progress</th>
                  <th>Applied</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rows.map((a) => (
                  <tr key={a.id} className="clickable" onClick={() => navigate(`/seeker/jobs/${a.job.id}`)}>
                    <td>
                      <div className="strong">{a.job.title}</div>
                      <div className="t-small muted">{a.job.company}</div>
                    </td>
                    <td>
                      <StatusBadge kind="app" status={a.status} />
                    </td>
                    <td>
                      <Progress status={a.status} />
                    </td>
                    <td className="t-small muted nowrap">{fmtDate(a.created_at)}</td>
                    <td className="right" onClick={(e) => e.stopPropagation()}>
                      {WITHDRAWABLE.has(a.status) && (
                        <Button size="sm" variant="ghost" onClick={() => setWithdrawing(a)}>
                          Withdraw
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
      {withdrawing && (
        <ConfirmModal
          title="Withdraw this application?"
          confirm="Withdraw"
          tone="danger"
          onClose={() => setWithdrawing(null)}
          onConfirm={async () => {
            await seeker.withdraw(withdrawing.id);
            toast("Application withdrawn");
            reload();
          }}
        >
          {withdrawing.job.company} will see that you withdrew from {withdrawing.job.title}. You cannot apply to the same job again.
        </ConfirmModal>
      )}
    </>
  );
}
