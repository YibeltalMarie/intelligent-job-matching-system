import { useState } from "react";
import { Link } from "react-router-dom";
import { admin, type DuplicateGroup } from "../../api";
import { Avatar, Badge, Button, Callout, Card, EmptyState, ErrorCallout, Loading, PageHeader, fmtDate, useAsync, useToast } from "../../components/ui";

export default function Duplicates() {
  const [threshold, setThreshold] = useState(0.45);
  const [applied, setApplied] = useState(0.45);
  const { data, error, loading, reload } = useAsync(() => admin.duplicates(applied), [applied]);
  const toast = useToast();

  return (
    <>
      <PageHeader
        title="Duplicate check"
        description="CVs that share long passages. Rabin-Karp fingerprints find candidate pairs, a suffix array finds the longest shared passage, and union find groups the copies."
      />
      <div className="stack">
        <Card>
          <div className="row-12">
            <span className="strong t-small">Similarity threshold</span>
            <input type="range" className="range" style={{ width: 240 }} min={0.1} max={0.9} step={0.05} value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} />
            <span className="mono">{threshold.toFixed(2)}</span>
            <Button variant="primary" size="sm" onClick={() => setApplied(threshold)}>
              Run check
            </Button>
            <span className="spacer" />
            {data && <span className="t-small muted">{data.dismissed} groups marked as not duplicates</span>}
          </div>
        </Card>
        <ErrorCallout error={error} />
        {loading ? (
          <Loading />
        ) : !data?.groups.length ? (
          <Card>
            <EmptyState icon="check-circle" title="No duplicate CVs at this threshold">
              Lower the threshold to see looser similarities.
            </EmptyState>
          </Card>
        ) : (
          data.groups.map((g) => <Group key={g.signature} group={g} onDone={reload} onToast={toast} />)
        )}
      </div>
    </>
  );
}

function Group({ group, onDone, onToast }: { group: DuplicateGroup; onDone: () => void; onToast: (t: string, e?: boolean) => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const best = group.pairs.reduce((a, b) => (b.similarity > a.similarity ? b : a), group.pairs[0]);
  const keepFirst = [...group.members].sort((a, b) => a.created_at.localeCompare(b.created_at));
  const run = async (key: string, fn: () => Promise<unknown>, message: string) => {
    setBusy(key);
    try {
      await fn();
      onToast(message);
      onDone();
    } catch (e) {
      onToast((e as Error).message, true);
    } finally {
      setBusy(null);
    }
  };
  return (
    <Card
      title={`${group.members.length} similar CVs`}
      subtitle={best ? `Highest similarity ${(best.similarity * 100).toFixed(0)}% · longest shared passage ${best.shared_length} characters` : undefined}
      actions={
        <div className="row">
          <Link to={`/admin/walkthrough?kind=duplicates&signature=${group.signature}`} className="btn secondary sm">
            How it was found
          </Link>
          <Button size="sm" variant="ghost" busy={busy === "dismiss"} onClick={() => run("dismiss", () => admin.dismiss(group.signature), "Group marked as not duplicates")}>
            Not duplicates
          </Button>
        </div>
      }
    >
      <div className="stack">
        <table className="table">
          <tbody>
            {keepFirst.map((m, i) => (
              <tr key={m.candidate_id}>
                <td>
                  <div className="row-12">
                    <Avatar name={m.name} />
                    <div>
                      <Link to={`/admin/seekers/${m.candidate_id}`} className="strong">
                        {m.name}
                      </Link>
                      <div className="t-small muted">{m.email}</div>
                    </div>
                  </div>
                </td>
                <td className="t-small muted">Joined {fmtDate(m.created_at)}</td>
                <td>{i === 0 ? <Badge tone="info">Oldest</Badge> : m.suspended ? <Badge tone="danger">Suspended</Badge> : null}</td>
                <td className="right">
                  {m.user_id && !m.suspended && i > 0 && (
                    <Button size="sm" variant="danger" busy={busy === `s${m.user_id}`} onClick={() => run(`s${m.user_id}`, () => admin.suspend(m.user_id!), `${m.name} suspended`)}>
                      Suspend copy
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {best && (
          <Callout icon="copy">
            <span className="mono t-small">“{best.shared_passage}”</span>
          </Callout>
        )}
      </div>
    </Card>
  );
}
