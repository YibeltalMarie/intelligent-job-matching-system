import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { lab, type Comparison, type DuplicateOption, type DuplicateWalkthrough, type MatchWalkthrough, type Stage, type WalkthroughOption } from "../../api";
import { Icon } from "../../components/icons";
import { Badge, Button, ButtonLink, Callout, Card, ErrorCallout, Field, Loading, PageHeader, ScoreBar, Segmented, useAsync } from "../../components/ui";
import { StepPlayer } from "../../lab/StepPlayer";

type Kind = "seeker" | "company" | "duplicates";

const ALGO_NAME: Record<string, string> = {
  aho_corasick: "Aho-Corasick",
  edit_distance: "Edit distance",
  union_find: "Union find",
  hash_table: "Hash table",
  dijkstra: "Dijkstra",
  tfidf: "TF-IDF",
  binary_heap: "Binary heap",
  topological_sort: "Topological sort",
  rabin_karp: "Rabin-Karp",
  suffix_array: "Suffix array and LCP",
};

const INTRO: Record<Kind, string> = {
  seeker: "Pick a job seeker and watch the real pipeline that builds their top k matched jobs, stage by stage.",
  company: "Pick a job and watch how its applicants are ranked and how its suggested candidates are found.",
  duplicates: "Pick a group of similar CVs and watch how the duplicate check found them.",
};

export default function Walkthrough() {
  const [params, setParams] = useSearchParams();
  const kind = (params.get("kind") as Kind) ?? "seeker";
  const setKind = (k: Kind) => setParams({ kind: k });

  return (
    <>
      <PageHeader
        crumbs={[{ label: "Simulation Lab" }, { label: "Match walkthrough" }]}
        title="Match walkthrough"
        description="Every stage runs the same code the application uses, on real data, so the result at the end is exactly what the user sees."
        actions={<ButtonLink to="/admin/map" icon="layers">Algorithm map</ButtonLink>}
      />
      <div className="stack">
        <Segmented
          value={kind}
          onChange={setKind}
          options={[
            { value: "seeker", label: "Job seeker: top k jobs" },
            { value: "company", label: "Company: ranked applicants" },
            { value: "duplicates", label: "Duplicate CVs" },
          ]}
        />
        <p className="secondary">{INTRO[kind]}</p>
        {kind === "duplicates" ? <DuplicateMode key="d" /> : <MatchMode key={kind} kind={kind} />}
      </div>
    </>
  );
}

// ------------------------------------------------------------ seeker / company
function MatchMode({ kind }: { kind: "seeker" | "company" }) {
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const options = useAsync(() => lab.walkthroughOptions(kind, query || undefined), [kind, query]);
  const [selected, setSelected] = useState<number | null>(params.get("id") ? Number(params.get("id")) : null);
  const [k, setK] = useState(kind === "seeker" ? "10" : "");
  const [data, setData] = useState<MatchWalkthrough | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (selected === null && options.data?.length) setSelected(options.data[0].id);
  }, [options.data, selected]);

  const run = async (id = selected, chosen?: number | null) => {
    if (id === null) return;
    setBusy(true);
    setError(null);
    try {
      const result =
        kind === "seeker"
          ? await lab.seekerWalkthrough(id, Number(k) || 10, chosen)
          : await lab.companyWalkthrough(id, k ? Number(k) : null, chosen);
      setData(result);
      setParams({ kind, id: String(id) }, { replace: true });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (params.get("id")) void run(Number(params.get("id")));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="stack">
      <Card>
        <form
          className="row-12"
          style={{ alignItems: "flex-end" }}
          onSubmit={(e) => {
            e.preventDefault();
            void run();
          }}
        >
          <Field label="Search" className="spacer">
            <div className="input-icon">
              <Icon name="search" size={16} />
              <input
                className="input"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    setQuery(q);
                  }
                }}
                placeholder={kind === "seeker" ? "Name or headline, then Enter" : "Job title or company, then Enter"}
              />
            </div>
          </Field>
          <Field label={kind === "seeker" ? "Job seeker" : "Job"} className="spacer">
            <select className="select" value={selected ?? ""} onChange={(e) => setSelected(Number(e.target.value))}>
              {options.data?.map((o: WalkthroughOption) => (
                <option key={o.id} value={o.id}>
                  {o.label} · {o.detail}
                </option>
              ))}
            </select>
          </Field>
          <Field label="k">
            <input className="input" type="number" min={1} max={30} value={k} placeholder="job's k" onChange={(e) => setK(e.target.value)} style={{ width: 96 }} />
          </Field>
          <Button variant="primary" icon="play" type="submit" busy={busy} disabled={selected === null}>
            Run walkthrough
          </Button>
        </form>
      </Card>
      <ErrorCallout error={error ?? options.error} />
      {busy && !data && <Loading rows={4} />}
      {data && <MatchResult data={data} onChoose={(id) => void run(selected, id)} busy={busy} />}
    </div>
  );
}

function MatchResult({ data, onChoose, busy }: { data: MatchWalkthrough; onChoose: (id: number) => void; busy: boolean }) {
  const subject = data.kind === "seeker" ? `${data.subject.name}` : `${data.subject.title} · ${data.subject.company}`;
  const what = data.kind === "seeker" ? "jobs" : "applicants";
  return (
    <div className="stack">
      <div className="grid-2">
        <Card
          title={`Result: top ${data.result.length} ${what}`}
          subtitle={data.kind === "seeker" ? `What ${subject} sees on My matches` : `What the company sees on the Applicants tab of ${subject}`}
        >
          <div className="stack-8">
            {data.result.length === 0 && <p className="t-small muted">Nothing to rank yet.</p>}
            {data.result.map((r, i) => (
              <div key={r.id} className="row-12" style={{ flexWrap: "nowrap" }}>
                <span className="rank-pill">{i + 1}</span>
                <button
                  className="link-btn truncate"
                  style={{ flex: 1, textAlign: "left", fontWeight: r.id === data.chosen?.id ? 700 : 500, color: r.id === data.chosen?.id ? "var(--text-brand)" : "var(--text-primary)" }}
                  title={`Show the skill gap and learning path for ${r.label}`}
                  disabled={busy}
                  onClick={() => onChoose(r.id)}
                >
                  {r.label}
                </button>
                <div style={{ width: 160 }}>
                  <ScoreBar score={r.score} />
                </div>
              </div>
            ))}
            {data.chosen && (
              <p className="t-caption muted" style={{ marginTop: 6 }}>
                The skill gap and learning path stages follow <b>{data.chosen.label}</b>. Click another row to switch.
              </p>
            )}
          </div>
        </Card>
        {data.comparison && <ComparisonCard c={data.comparison} />}
      </div>
      <Stages stages={data.stages} />
    </div>
  );
}

function ComparisonCard({ c }: { c: Comparison }) {
  const heap = (c.cost.heap.comparisons ?? 0) + (c.cost.heap.swaps ?? 0);
  const sort = (c.cost.merge_sort.comparisons ?? 0) + (c.cost.merge_sort.moves ?? 0);
  return (
    <Card title="Why this rank" subtitle="The same data ranked two other ways">
      <div className="stack">
        <div className="stack-8">
          <span className="t-overline">Without the skill gap feature</span>
          <p className="t-small secondary">{c.ablation_note}</p>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>{c.what === "jobs" ? "Job" : "Applicant"}</th>
                  <th className="right">With gap</th>
                  <th className="right">Without</th>
                  <th className="right">Change</th>
                </tr>
              </thead>
              <tbody>
                {c.ablation.slice(0, 8).map((r) => (
                  <tr key={r.label}>
                    <td className="t-small truncate" style={{ maxWidth: 220 }}>
                      {r.label}
                    </td>
                    <td className="right mono">{r.rank_with_gap}</td>
                    <td className="right mono">{r.rank_without_gap}</td>
                    <td className="right">
                      {r.change === 0 ? (
                        <span className="muted">same</span>
                      ) : (
                        <Badge tone={r.change > 0 ? "success" : "danger"}>{r.change > 0 ? `▼ ${r.change}` : `▲ ${-r.change}`}</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <span className="t-caption muted">▼ means the gap feature lifts it: without it, it would rank lower.</span>
        </div>
        <div className="stack-8">
          <span className="t-overline">Heap top k against a full merge sort</span>
          <div className="hbar">
            <span className="secondary">Heap top {c.k}</span>
            <div className="track">
              <span style={{ width: `${(heap / Math.max(heap, sort, 1)) * 100}%`, background: "var(--success-solid)" }} />
            </div>
            <span className="right strong">{heap}</span>
          </div>
          <div className="hbar">
            <span className="secondary">Merge sort</span>
            <div className="track">
              <span style={{ width: `${(sort / Math.max(heap, sort, 1)) * 100}%`, background: "var(--warning-solid)" }} />
            </div>
            <span className="right strong">{sort}</span>
          </div>
          <span className="t-caption muted">
            Operations (comparisons plus swaps or moves) to rank {c.cost.n} {c.what}.{" "}
            {heap < sort
              ? `The heap only keeps the best ${c.k}, so it does less work, and the gap grows as n gets larger than k.`
              : `Here k = ${c.k} is close to n = ${c.cost.n}, so the heap saves nothing. Its advantage appears when n is much larger than k, as the Benchmarks page shows.`}
          </span>
        </div>
      </div>
    </Card>
  );
}

// --------------------------------------------------------------- duplicates
function DuplicateMode() {
  const [params, setParams] = useSearchParams();
  const groups = useAsync(lab.duplicateGroups, []);
  const [selected, setSelected] = useState<string | null>(params.get("signature"));
  const [data, setData] = useState<DuplicateWalkthrough | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!selected && groups.data?.length) setSelected(groups.data[0].signature);
  }, [groups.data, selected]);

  const run = async (sig = selected) => {
    if (!sig) return;
    setBusy(true);
    setError(null);
    try {
      setData(await lab.duplicateWalkthrough(sig));
      setParams({ kind: "duplicates", signature: sig }, { replace: true });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (params.get("signature")) void run(params.get("signature"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="stack">
      <Card>
        <div className="row-12" style={{ alignItems: "flex-end" }}>
          <Field label="Group of similar CVs" className="spacer">
            <select className="select" value={selected ?? ""} onChange={(e) => setSelected(e.target.value)}>
              {groups.data?.map((g: DuplicateOption) => (
                <option key={g.signature} value={g.signature}>
                  {g.label} · {g.detail}
                </option>
              ))}
            </select>
          </Field>
          <Button variant="primary" icon="play" busy={busy} disabled={!selected} onClick={() => void run()}>
            Run walkthrough
          </Button>
        </div>
      </Card>
      {groups.data && groups.data.length === 0 && <Callout>No duplicate groups in the current data. Load the demo data, which plants a few copied CVs.</Callout>}
      <ErrorCallout error={error ?? groups.error} />
      {data && (
        <>
          <Callout tone="success" icon="copy">
            {data.subject.a} and {data.subject.b} have a Jaccard similarity of <b>{data.subject.similarity.toFixed(2)}</b>, above the threshold, so the duplicate check reports them.
          </Callout>
          <Stages stages={data.stages} />
        </>
      )}
    </div>
  );
}

// ------------------------------------------------------------------- stages
function Stages({ stages }: { stages: Stage[] }) {
  const [index, setIndex] = useState(0);
  useEffect(() => setIndex(0), [stages]);
  const stage = stages[Math.min(index, stages.length - 1)];
  if (!stage) return null;
  return (
    <div className="stack">
      <nav className="stage-nav" aria-label="Stages">
        {stages.map((s, i) => (
          <button key={s.id} className={i === index ? "on" : i < index ? "done" : ""} onClick={() => setIndex(i)}>
            <span className="num">{i + 1}</span>
            <span className="stack-8" style={{ gap: 2, alignItems: "flex-start" }}>
              <span className="strong">{s.title}</span>
              <span className="t-caption muted">{s.algorithms.map((a) => ALGO_NAME[a] ?? a).join(" · ")}</span>
            </span>
          </button>
        ))}
      </nav>
      <Card
        title={
          <div className="row">
            <h2>
              {index + 1}. {stage.title}
            </h2>
            {stage.algorithms.map((a) => (
              <Badge key={a} tone="brand">
                {ALGO_NAME[a] ?? a}
              </Badge>
            ))}
          </div>
        }
        actions={
          <div className="row">
            {stage.lab && (
              <ButtonLink to={`/admin/lab?algo=${stage.lab}`} size="sm" variant="ghost" icon="flask">
                Open in Lab
              </ButtonLink>
            )}
            <Button size="sm" icon="chevron-left" disabled={index === 0} onClick={() => setIndex(index - 1)}>
              Previous stage
            </Button>
            <Button size="sm" variant="primary" disabled={index >= stages.length - 1} onClick={() => setIndex(index + 1)}>
              Next stage
            </Button>
          </div>
        }
      >
        <div className="stack">
          <p className="secondary">{stage.summary}</p>
          {stage.facts.length > 0 && (
            <div className="facts">
              {stage.facts.map(([k, v]) => (
                <div key={k}>
                  <span className="t-caption muted">{k}</span>
                  <span className="strong">{v}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
      <StepPlayer key={stage.id + index} events={stage.events} pseudocode={stage.pseudocode} />
    </div>
  );
}
